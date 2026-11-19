"""
Schemas Pydantic para os endpoints de analytics e predictions.
"""
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# ------------------------------------------------------------------
# Schemas de resposta: Analytics de execuções
# ------------------------------------------------------------------

class TestExecutionOut(BaseModel):
    """Representa uma execução de testes retornada pela API."""
    id: int
    suite_name: str
    tool: str
    result: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    duration_seconds: Optional[float]
    environment: Optional[str]
    branch: Optional[str]
    executed_at: datetime
    created_at: datetime
    anomalia: Optional[bool] = None
    anomalia_score: Optional[float] = None
    prob_falha: Optional[float] = None
    risco_falha: Optional[str] = None

    model_config = {"from_attributes": True}


class ExecutionSummary(BaseModel):
    """Resumo agregado das execuções no período."""
    total_executions: int
    passed: int
    failed: int
    flaky: int
    avg_pass_rate: float = Field(description="Taxa média de aprovação (0-100)")
    avg_duration_seconds: Optional[float]
    most_used_tool: Optional[str]
    period_start: Optional[datetime]
    period_end: Optional[datetime]


# ------------------------------------------------------------------
# Schemas de resposta: Analytics de builds CI
# ------------------------------------------------------------------

class CIBuildOut(BaseModel):
    """Representa um build CI retornado pela API."""
    id: int
    pipeline_id: str
    project_name: str
    branch: Optional[str]
    status: str
    coverage_percent: Optional[float]
    duration_seconds: Optional[int]
    triggered_by: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class BuildSummary(BaseModel):
    """Resumo agregado dos builds no período."""
    total_builds: int
    success: int
    failed: int
    canceled: int
    success_rate: float = Field(description="Taxa de sucesso (0-100)")
    avg_duration_seconds: Optional[float]
    avg_coverage_percent: Optional[float]


class ReleaseOut(BaseModel):
    """Representa uma release com risk score calculado pela IA."""
    id: int
    version: str
    project_name: str
    risk_score: Optional[float]
    risk_label: Optional[str]
    test_pass_rate: Optional[float]
    coverage_percent: Optional[float]
    open_bugs_count: Optional[int]
    critical_bugs_count: Optional[int]
    ai_model_version: Optional[str]
    released_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class MLPredictionOut(BaseModel):
    """Registro de predição persistido no histórico."""
    id: int
    prediction_type: str
    execution_id: Optional[int]
    release_id: Optional[int]
    model_name: str
    model_version: Optional[str]
    input_payload: dict = Field(description="Dados enviados na requisição")
    result_payload: dict = Field(description="Resultado completo da predição")
    created_at: datetime

    model_config = {"from_attributes": True}


# ------------------------------------------------------------------
# Schemas de entrada e saída: Predictions
# ------------------------------------------------------------------

class AnomalyDetectionRequest(BaseModel):
    """Payload para detecção de anomalias em uma execução."""
    total_tests: int = Field(..., ge=0)
    failed_tests: int = Field(..., ge=0)
    duration_seconds: float = Field(..., ge=0)
    execution_id: Optional[int] = Field(
        None, description="ID da execução em test_executions para atualizar o registro"
    )


class AnomalyDetectionResponse(BaseModel):
    """Resultado da detecção de anomalias."""
    anomalia: bool = Field(description="True se a execução é anômala")
    anomalia_score: float = Field(
        description="Score de anomalia: quanto mais negativo, mais anômalo"
    )
    interpretacao: str = Field(description="Texto explicativo do resultado")
    prediction_id: int = Field(description="ID do registro em ml_predictions")
    execution_id: Optional[int] = Field(None, description="Execução atualizada, se informada")


class FailurePredictionRequest(BaseModel):
    """Payload para predição de falha de uma execução de testes."""
    tool: str = Field(..., description="Ferramenta: cypress, playwright, k6")
    environment: str = Field(..., description="Ambiente: staging, production")
    total_tests: int = Field(..., ge=0)
    duration_seconds: float = Field(..., ge=0)
    executed_at: Optional[datetime] = None
    falhas_ultimas_5: float = Field(
        0.0, ge=0, description="Média de falhas nas últimas 5 execuções"
    )
    execution_id: Optional[int] = Field(
        None, description="ID da execução em test_executions para atualizar o registro"
    )


class FailurePredictionResponse(BaseModel):
    """Resultado da predição de falha."""
    prob_falha: float = Field(description="Probabilidade de falha (0.0 a 1.0)")
    risco: str = Field(description="Categoria: baixo, médio, alto, crítico")
    interpretacao: str = Field(description="Texto explicativo do resultado")
    prediction_id: int = Field(description="ID do registro em ml_predictions")
    execution_id: Optional[int] = Field(None, description="Execução atualizada, se informada")


class RiskScoreRequest(BaseModel):
    """Payload para cálculo do risk score de uma release."""
    test_pass_rate: float = Field(100.0, ge=0, le=100, description="Taxa de aprovação dos testes (0-100)")
    coverage_percent: float = Field(0.0, ge=0, le=100, description="Cobertura de código (0-100)")
    open_bugs_count: int = Field(0, ge=0)
    critical_bugs_count: int = Field(0, ge=0)
    failed_builds_last_7d: int = Field(0, ge=0)
    avg_build_duration_delta: float = Field(0.0, description="Variação na duração do build")
    dias_desde_ultimo_incidente: int = Field(30, ge=0)
    version: Optional[str] = Field(None, description="Versão da release (ex: 1.4.2)")
    project_name: Optional[str] = Field(None, description="Nome do projeto para upsert em releases")


class RiskScoreResponse(BaseModel):
    """Resultado do cálculo de risk score de uma release."""
    risk_score: float = Field(description="Probabilidade de incidente (0.0 a 1.0)")
    risk_label: str = Field(description="Classificação: low, medium, high, critical")
    interpretacao: str = Field(description="Texto explicativo do resultado")
    prediction_id: int = Field(description="ID do registro em ml_predictions")
    release_id: Optional[int] = Field(None, description="Release criada/atualizada, se version e project_name informados")
