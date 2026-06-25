"""
Parser para relatórios JSON do Cypress e Playwright.
Transforma o payload validado pelo Pydantic em um objeto TestExecution para o banco.
"""
from datetime import datetime
from api.models.qa_models import TestExecution
from api.schemas.ingestion_schemas import CypressReportPayload


def parse_cypress_report(payload: CypressReportPayload) -> TestExecution:
    """
    Converte um CypressReportPayload em um TestExecution pronto para persistir.

    Args:
        payload: Dados validados do relatório Cypress ou Playwright

    Returns:
        TestExecution: Objeto mapeado para a tabela test_executions
    """
    # Determina o resultado baseado na contagem de falhas
    result = payload.result if payload.result else (
        "failed" if payload.failed_tests > 0
        else "passed" if payload.passed_tests > 0
        else "skipped"
    )

    # Prepara o metadata com os resultados individuais (se fornecidos)
    metadata = payload.raw_report or {}
    if payload.tests:
        metadata["individual_tests"] = [t.model_dump() for t in payload.tests]

    return TestExecution(
        suite_name=payload.suite_name,
        tool=payload.tool,
        result=result,
        total_tests=payload.total_tests,
        passed_tests=payload.passed_tests,
        failed_tests=payload.failed_tests,
        skipped_tests=payload.skipped_tests,
        duration_seconds=payload.duration_seconds,
        environment=payload.environment,
        branch=payload.branch,
        commit_sha=payload.commit_sha,
        extra_metadata=metadata if metadata else None,
        executed_at=payload.executed_at or datetime.utcnow(),
        created_at=datetime.utcnow(),
    )
