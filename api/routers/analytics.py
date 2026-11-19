"""
Router FastAPI para consulta e análise das métricas coletadas.

Endpoints disponíveis:
- GET /analytics/executions         — lista execuções de testes com filtros
- GET /analytics/executions/summary — resumo agregado das execuções
- GET /analytics/builds             — lista builds de CI com filtros
- GET /analytics/builds/summary     — resumo agregado dos builds
- GET /analytics/releases           — lista releases com risk score
- GET /analytics/predictions        — histórico de predições ML
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models.qa_models import TestExecution, CIBuild, Release, MLPrediction
from api.schemas.analytics_schemas import (
    TestExecutionOut,
    ExecutionSummary,
    CIBuildOut,
    BuildSummary,
    ReleaseOut,
    MLPredictionOut,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ------------------------------------------------------------------
# Endpoints: Execuções de testes
# ------------------------------------------------------------------

@router.get(
    "/executions",
    response_model=list[TestExecutionOut],
    summary="Listar execuções de testes",
    description="Retorna o histórico de execuções com filtros opcionais.",
)
def list_executions(
    tool: Optional[str] = Query(None, description="Filtrar por ferramenta: cypress, playwright, k6"),
    environment: Optional[str] = Query(None, description="Filtrar por ambiente: staging, production"),
    result: Optional[str] = Query(None, description="Filtrar por resultado: passed, failed, flaky"),
    branch: Optional[str] = Query(None, description="Filtrar por branch do repositório"),
    desde: Optional[datetime] = Query(None, description="Data de início do período (ISO 8601)"),
    ate: Optional[datetime] = Query(None, description="Data de fim do período (ISO 8601)"),
    limite: int = Query(50, ge=1, le=500, description="Número máximo de registros"),
    db: Session = Depends(get_db),
) -> list[TestExecutionOut]:
    """
    Lista execuções de testes com filtros opcionais.
    Resultados ordenados da mais recente para a mais antiga.
    """
    query = select(TestExecution)

    if tool:
        query = query.where(TestExecution.tool == tool)
    if environment:
        query = query.where(TestExecution.environment == environment)
    if result:
        query = query.where(TestExecution.result == result)
    if branch:
        query = query.where(TestExecution.branch == branch)
    if desde:
        query = query.where(TestExecution.executed_at >= desde)
    if ate:
        query = query.where(TestExecution.executed_at <= ate)

    query = query.order_by(TestExecution.executed_at.desc()).limit(limite)

    return db.execute(query).scalars().all()


@router.get(
    "/executions/summary",
    response_model=ExecutionSummary,
    summary="Resumo das execuções",
    description="Retorna estatísticas agregadas das execuções no período.",
)
def executions_summary(
    tool: Optional[str] = Query(None),
    environment: Optional[str] = Query(None),
    desde: Optional[datetime] = Query(None, description="Data de início do período"),
    ate: Optional[datetime] = Query(None, description="Data de fim do período"),
    db: Session = Depends(get_db),
) -> ExecutionSummary:
    """
    Calcula estatísticas agregadas das execuções: total, taxa de aprovação,
    duração média e ferramenta mais utilizada.
    """
    query = select(TestExecution)

    if tool:
        query = query.where(TestExecution.tool == tool)
    if environment:
        query = query.where(TestExecution.environment == environment)
    if desde:
        query = query.where(TestExecution.executed_at >= desde)
    if ate:
        query = query.where(TestExecution.executed_at <= ate)

    execucoes = db.execute(query).scalars().all()

    if not execucoes:
        return ExecutionSummary(
            total_executions=0,
            passed=0,
            failed=0,
            flaky=0,
            avg_pass_rate=0.0,
            avg_duration_seconds=None,
            most_used_tool=None,
            period_start=desde,
            period_end=ate,
        )

    total = len(execucoes)
    passed = sum(1 for e in execucoes if e.result == "passed")
    failed = sum(1 for e in execucoes if e.result == "failed")
    flaky = sum(1 for e in execucoes if e.result == "flaky")

    # Taxa média de aprovação: média do percentual de testes que passaram
    pass_rates = [
        (e.passed_tests / e.total_tests * 100)
        for e in execucoes
        if e.total_tests > 0
    ]
    avg_pass_rate = sum(pass_rates) / len(pass_rates) if pass_rates else 0.0

    # Duração média (ignora execuções sem duração registrada)
    durations = [e.duration_seconds for e in execucoes if e.duration_seconds is not None]
    avg_duration = sum(durations) / len(durations) if durations else None

    # Ferramenta mais usada
    tool_counts: dict[str, int] = {}
    for e in execucoes:
        tool_counts[e.tool] = tool_counts.get(e.tool, 0) + 1
    most_used = max(tool_counts, key=tool_counts.get) if tool_counts else None

    timestamps = [e.executed_at for e in execucoes if e.executed_at]

    return ExecutionSummary(
        total_executions=total,
        passed=passed,
        failed=failed,
        flaky=flaky,
        avg_pass_rate=round(avg_pass_rate, 2),
        avg_duration_seconds=round(avg_duration, 2) if avg_duration else None,
        most_used_tool=most_used,
        period_start=min(timestamps) if timestamps else None,
        period_end=max(timestamps) if timestamps else None,
    )


# ------------------------------------------------------------------
# Endpoints: Builds de CI
# ------------------------------------------------------------------

@router.get(
    "/builds",
    response_model=list[CIBuildOut],
    summary="Listar builds de CI",
    description="Retorna o histórico de builds com filtros opcionais.",
)
def list_builds(
    project_name: Optional[str] = Query(None, description="Filtrar por nome do projeto"),
    branch: Optional[str] = Query(None, description="Filtrar por branch"),
    status: Optional[str] = Query(None, description="Filtrar por status: success, failed, canceled"),
    desde: Optional[datetime] = Query(None, description="Data de início do período"),
    ate: Optional[datetime] = Query(None, description="Data de fim do período"),
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[CIBuildOut]:
    """Lista builds de CI com filtros opcionais, do mais recente ao mais antigo."""
    query = select(CIBuild)

    if project_name:
        query = query.where(CIBuild.project_name == project_name)
    if branch:
        query = query.where(CIBuild.branch == branch)
    if status:
        query = query.where(CIBuild.status == status)
    if desde:
        query = query.where(CIBuild.started_at >= desde)
    if ate:
        query = query.where(CIBuild.started_at <= ate)

    query = query.order_by(CIBuild.started_at.desc()).limit(limite)

    return db.execute(query).scalars().all()


@router.get(
    "/builds/summary",
    response_model=BuildSummary,
    summary="Resumo dos builds de CI",
    description="Retorna estatísticas agregadas dos builds no período.",
)
def builds_summary(
    project_name: Optional[str] = Query(None),
    branch: Optional[str] = Query(None),
    desde: Optional[datetime] = Query(None),
    ate: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
) -> BuildSummary:
    """Calcula estatísticas agregadas dos builds: taxa de sucesso, duração e cobertura médias."""
    query = select(CIBuild)

    if project_name:
        query = query.where(CIBuild.project_name == project_name)
    if branch:
        query = query.where(CIBuild.branch == branch)
    if desde:
        query = query.where(CIBuild.started_at >= desde)
    if ate:
        query = query.where(CIBuild.started_at <= ate)

    builds = db.execute(query).scalars().all()

    if not builds:
        return BuildSummary(
            total_builds=0,
            success=0,
            failed=0,
            canceled=0,
            success_rate=0.0,
            avg_duration_seconds=None,
            avg_coverage_percent=None,
        )

    total = len(builds)
    success = sum(1 for b in builds if b.status == "success")
    failed = sum(1 for b in builds if b.status == "failed")
    canceled = sum(1 for b in builds if b.status == "canceled")

    durations = [b.duration_seconds for b in builds if b.duration_seconds is not None]
    avg_duration = sum(durations) / len(durations) if durations else None

    coverages = [b.coverage_percent for b in builds if b.coverage_percent is not None]
    avg_coverage = sum(coverages) / len(coverages) if coverages else None

    return BuildSummary(
        total_builds=total,
        success=success,
        failed=failed,
        canceled=canceled,
        success_rate=round(success / total * 100, 2),
        avg_duration_seconds=round(avg_duration, 2) if avg_duration else None,
        avg_coverage_percent=round(avg_coverage, 2) if avg_coverage else None,
    )


# ------------------------------------------------------------------
# Endpoints: Releases e histórico de predições
# ------------------------------------------------------------------

@router.get(
    "/releases",
    response_model=list[ReleaseOut],
    summary="Listar releases com risk score",
    description="Retorna releases persistidas, incluindo scores calculados pela IA.",
)
def list_releases(
    project_name: Optional[str] = Query(None, description="Filtrar por nome do projeto"),
    risk_label: Optional[str] = Query(None, description="Filtrar por rótulo: low, medium, high, critical"),
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[ReleaseOut]:
    """Lista releases do mais recente ao mais antigo."""
    query = select(Release)

    if project_name:
        query = query.where(Release.project_name == project_name)
    if risk_label:
        query = query.where(Release.risk_label == risk_label)

    query = query.order_by(Release.created_at.desc()).limit(limite)
    return db.execute(query).scalars().all()


@router.get(
    "/predictions",
    response_model=list[MLPredictionOut],
    summary="Histórico de predições de ML",
    description="Lista predições persistidas em ml_predictions.",
)
def list_predictions(
    prediction_type: Optional[str] = Query(None, description="Filtrar por tipo: anomaly, failure, risk"),
    execution_id: Optional[int] = Query(None, description="Filtrar por execução vinculada"),
    release_id: Optional[int] = Query(None, description="Filtrar por release vinculada"),
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[MLPredictionOut]:
    """Lista o histórico de predições da mais recente para a mais antiga."""
    query = select(MLPrediction)

    if prediction_type:
        query = query.where(MLPrediction.prediction_type == prediction_type)
    if execution_id:
        query = query.where(MLPrediction.execution_id == execution_id)
    if release_id:
        query = query.where(MLPrediction.release_id == release_id)

    query = query.order_by(MLPrediction.created_at.desc()).limit(limite)
    return db.execute(query).scalars().all()
