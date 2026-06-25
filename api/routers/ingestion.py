"""
Router FastAPI para ingestão de métricas de qualidade.

Endpoints disponíveis:
- POST /ingest/cypress  — recebe relatório JSON do Cypress ou Playwright
- POST /ingest/gitlab   — recebe webhook de pipeline do GitLab CI
- POST /ingest/metrics  — endpoint genérico para métricas customizadas
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from api.database import get_db
from api.models.qa_models import TestExecution, CIBuild
from api.schemas.ingestion_schemas import (
    CypressReportPayload,
    GitLabWebhookPayload,
    CustomMetricPayload,
    IngestionResponse,
)
from ingestion.cypress_parser import parse_cypress_report
from ingestion.gitlab_parser import parse_gitlab_webhook

router = APIRouter(prefix="/ingest", tags=["ingestão"])


@router.post(
    "/cypress",
    response_model=IngestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingerir relatório Cypress/Playwright",
    description="Recebe um relatório JSON no formato padrão do Cypress ou Playwright e persiste no banco.",
)
async def ingest_cypress_report(
    payload: CypressReportPayload,
    db: Session = Depends(get_db),
) -> IngestionResponse:
    """
    Processa e persiste um relatório de execução do Cypress ou Playwright.

    O payload deve seguir o formato de saída padrão do Cypress (cypress run --reporter json)
    ou do Playwright (playwright test --reporter=json).
    """
    try:
        # Converte o payload para o modelo de banco de dados
        execution = parse_cypress_report(payload)
        db.add(execution)
        db.commit()
        db.refresh(execution)

        return IngestionResponse(
            success=True,
            message=f"Execução '{execution.suite_name}' persistida com sucesso",
            record_id=execution.id,
            ingested_at=execution.created_at,
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Erro ao processar relatório: {str(e)}",
        )


@router.post(
    "/gitlab",
    response_model=IngestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingerir webhook do GitLab CI",
    description="Recebe um evento de pipeline do GitLab CI via webhook e persiste os dados do build.",
)
async def ingest_gitlab_webhook(
    payload: GitLabWebhookPayload,
    db: Session = Depends(get_db),
) -> IngestionResponse:
    """
    Processa e persiste um evento de pipeline enviado pelo GitLab CI via webhook.

    Configure o webhook no GitLab em:
    Settings > Webhooks > Pipeline events > URL: http://sua-api/ingest/gitlab
    """
    try:
        # Verifica se é um evento de pipeline (ignora outros tipos)
        if payload.object_kind != "pipeline":
            return IngestionResponse(
                success=True,
                message=f"Evento '{payload.object_kind}' ignorado (apenas 'pipeline' é processado)",
                record_id=None,
                ingested_at=datetime.utcnow(),
            )

        build = parse_gitlab_webhook(payload)
        db.add(build)
        db.commit()
        db.refresh(build)

        return IngestionResponse(
            success=True,
            message=f"Pipeline {build.pipeline_id} do projeto '{build.project_name}' persistido",
            record_id=build.id,
            ingested_at=build.created_at,
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Erro ao processar webhook: {str(e)}",
        )


@router.post(
    "/metrics",
    response_model=IngestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingerir métricas customizadas",
    description="Endpoint genérico para enviar qualquer métrica de qualidade em formato JSON livre.",
)
async def ingest_custom_metrics(
    payload: CustomMetricPayload,
    db: Session = Depends(get_db),
) -> IngestionResponse:
    """
    Endpoint genérico para ingestão de métricas customizadas.

    Útil para:
    - Relatórios de k6 (performance/carga)
    - Métricas de cobertura independentes
    - Dados de qualquer ferramenta não suportada nativamente
    """
    try:
        # Persiste como TestExecution com ferramenta customizada
        execution = TestExecution(
            suite_name=payload.suite_name,
            tool=payload.tool,
            result=payload.result,
            total_tests=payload.total_tests or 0,
            passed_tests=payload.passed_tests or 0,
            failed_tests=payload.failed_tests or 0,
            skipped_tests=payload.skipped_tests or 0,
            duration_seconds=payload.duration_seconds,
            environment=payload.environment,
            branch=payload.branch,
            extra_metadata=payload.extra_data,
            executed_at=payload.executed_at or datetime.utcnow(),
            created_at=datetime.utcnow(),
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)

        return IngestionResponse(
            success=True,
            message=f"Métrica customizada '{payload.suite_name}' persistida",
            record_id=execution.id,
            ingested_at=execution.created_at,
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Erro ao processar métrica customizada: {str(e)}",
        )
