"""
Schemas Pydantic para validação dos payloads de entrada da API de ingestão.
Cada schema valida e documenta o formato esperado por cada endpoint.
"""
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# ------------------------------------------------------------------
# Schema: Cypress / Playwright
# ------------------------------------------------------------------
class CypressTestResult(BaseModel):
    """Resultado de um teste individual dentro da suite."""
    title: str
    status: str  # passed, failed, pending, skipped
    duration: Optional[float] = None
    error_message: Optional[str] = None


class CypressReportPayload(BaseModel):
    """
    Payload de relatório no formato padrão Cypress/Playwright.

    Cypress: gerado por `cypress run --reporter json`
    Playwright: gerado por `playwright test --reporter=json`
    """
    suite_name: str = Field(..., description="Nome da suite de testes")
    tool: str = Field(..., description="Ferramenta: cypress ou playwright")
    total_tests: int = Field(0, ge=0)
    passed_tests: int = Field(0, ge=0)
    failed_tests: int = Field(0, ge=0)
    skipped_tests: int = Field(0, ge=0)
    duration_seconds: Optional[float] = Field(None, ge=0)
    environment: Optional[str] = Field(None, description="Ambiente: staging, production etc.")
    branch: Optional[str] = None
    commit_sha: Optional[str] = Field(None, max_length=40)
    executed_at: Optional[datetime] = None
    tests: Optional[list[CypressTestResult]] = Field(
        None, description="Resultados individuais (opcional)"
    )
    raw_report: Optional[dict[str, Any]] = Field(
        None, description="Relatório original completo para auditoria"
    )


# ------------------------------------------------------------------
# Schema: GitLab CI Webhook
# ------------------------------------------------------------------
class GitLabObjectAttributes(BaseModel):
    """Atributos do objeto pipeline no webhook do GitLab."""
    id: int
    status: str
    duration: Optional[int] = None
    finished_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class GitLabProject(BaseModel):
    """Dados do projeto GitLab."""
    name: str
    path_with_namespace: Optional[str] = None


class GitLabCommit(BaseModel):
    """Dados do commit associado ao pipeline."""
    id: Optional[str] = None
    message: Optional[str] = None
    author: Optional[dict] = None


class GitLabWebhookPayload(BaseModel):
    """
    Payload do webhook de Pipeline Events do GitLab CI.

    Documentação: https://docs.gitlab.com/ee/user/project/integrations/webhook_events.html#pipeline-events
    """
    object_kind: str = Field(..., description="Tipo do evento (deve ser 'pipeline')")
    object_attributes: GitLabObjectAttributes
    project: GitLabProject
    commit: Optional[GitLabCommit] = None
    user: Optional[dict] = None
    builds: Optional[list[dict]] = Field(
        None, description="Lista de jobs do pipeline"
    )


# ------------------------------------------------------------------
# Schema: Métricas Customizadas
# ------------------------------------------------------------------
class CustomMetricPayload(BaseModel):
    """
    Payload genérico para métricas de qualquer ferramenta.
    Use para k6, pytest, relatórios customizados etc.
    """
    suite_name: str = Field(..., description="Identificador da suite ou métrica")
    tool: str = Field(..., description="Nome da ferramenta (ex: k6, pytest, custom)")
    result: str = Field(..., description="Resultado: passed, failed, flaky, skipped")
    total_tests: Optional[int] = Field(None, ge=0)
    passed_tests: Optional[int] = Field(None, ge=0)
    failed_tests: Optional[int] = Field(None, ge=0)
    skipped_tests: Optional[int] = Field(None, ge=0)
    duration_seconds: Optional[float] = Field(None, ge=0)
    environment: Optional[str] = None
    branch: Optional[str] = None
    executed_at: Optional[datetime] = None
    extra_data: Optional[dict[str, Any]] = Field(
        None, description="Campos extras específicos da ferramenta"
    )


# ------------------------------------------------------------------
# Schema: Resposta padrão de ingestão
# ------------------------------------------------------------------
class IngestionResponse(BaseModel):
    """Resposta padrão retornada por todos os endpoints de ingestão."""
    success: bool
    message: str
    record_id: Optional[int] = Field(None, description="ID do registro criado no banco")
    ingested_at: datetime
