"""
Router FastAPI para predições e análises dos modelos de ML.

Endpoints disponíveis:
- GET  /predictions/status        — status dos modelos disponíveis
- POST /predictions/anomaly       — detectar anomalia em métricas de execução
- POST /predictions/failure       — predizer probabilidade de falha
- POST /predictions/risk          — calcular risk score de uma release
- POST /predictions/reload        — recarregar modelos do disco (após re-treinamento)

Todas as predições são persistidas em ml_predictions. Opcionalmente atualizam
test_executions (execution_id) ou releases (version + project_name).
"""
from fastapi import APIRouter, Depends, HTTPException, status
import pandas as pd
from sqlalchemy.orm import Session

from api.database import get_db
from api.ml_registry import (
    get_anomaly_detector,
    get_failure_predictor,
    get_risk_scorer,
    invalidar_cache,
    status_modelos,
)
from api.prediction_store import persistir_anomalia, persistir_falha, persistir_risco
from api.schemas.analytics_schemas import (
    AnomalyDetectionRequest,
    AnomalyDetectionResponse,
    FailurePredictionRequest,
    FailurePredictionResponse,
    RiskScoreRequest,
    RiskScoreResponse,
)
from models.anomaly_detector import AnomalyDetector
from models.failure_predictor import FailurePredictor
from models.risk_scorer import RiskScorer

router = APIRouter(prefix="/predictions", tags=["predictions"])


# ------------------------------------------------------------------
# Status dos modelos
# ------------------------------------------------------------------

@router.get(
    "/status",
    summary="Status dos modelos de ML",
    description="Verifica quais modelos estão disponíveis para uso.",
)
def modelos_status() -> dict:
    """
    Retorna o status de cada modelo: se o arquivo .joblib existe em disco
    e se o modelo já está carregado em memória (cache).
    """
    return status_modelos()


@router.post(
    "/reload",
    summary="Recarregar modelos do disco",
    description="Invalida o cache em memória para forçar o recarregamento após re-treinamento.",
)
def recarregar_modelos() -> dict:
    """
    Força o recarregamento dos modelos na próxima requisição de predição.
    Use este endpoint após re-treinar e salvar um modelo atualizado.
    """
    invalidar_cache()
    return {"message": "Cache de modelos invalidado. Modelos serão recarregados na próxima predição."}


# ------------------------------------------------------------------
# Detecção de anomalias
# ------------------------------------------------------------------

@router.post(
    "/anomaly",
    response_model=AnomalyDetectionResponse,
    summary="Detectar anomalia em execução de testes",
    description=(
        "Usa o modelo Isolation Forest para detectar se as métricas de uma execução "
        "são estatisticamente anômalas em relação ao histórico. "
        "Requer que o modelo tenha sido treinado e salvo previamente. "
        "O resultado é persistido em ml_predictions."
    ),
)
def detectar_anomalia(
    payload: AnomalyDetectionRequest,
    db: Session = Depends(get_db),
) -> AnomalyDetectionResponse:
    """
    Detecta se uma execução de testes possui métricas anômalas.

    O modelo analisa a combinação de total_tests, failed_tests e duration_seconds
    para identificar padrões fora do normal — como duração muito alta ou taxa de falha incomum.
    """
    try:
        detector = get_anomaly_detector()
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    df = pd.DataFrame([payload.model_dump(exclude={"execution_id"})])
    resultado = detector.detectar(df).iloc[0]

    eh_anomalia = bool(resultado["anomalia"])
    score = float(resultado["anomalia_score"])

    if eh_anomalia:
        interpretacao = (
            f"Execução anômala detectada (score: {score:.3f}). "
            "As métricas desta execução estão fora do padrão histórico — "
            "verifique a taxa de falha e a duração."
        )
    else:
        interpretacao = (
            f"Execução dentro do padrão normal (score: {score:.3f}). "
            "As métricas estão consistentes com o histórico de execuções."
        )

    registro = persistir_anomalia(
        db,
        execution_id=payload.execution_id,
        anomalia=eh_anomalia,
        anomalia_score=score,
        interpretacao=interpretacao,
        input_payload=payload.model_dump(mode="json"),
        model_version=AnomalyDetector.MODEL_VERSION,
    )

    return AnomalyDetectionResponse(
        anomalia=eh_anomalia,
        anomalia_score=score,
        interpretacao=interpretacao,
        prediction_id=registro.id,
        execution_id=payload.execution_id,
    )


# ------------------------------------------------------------------
# Predição de falha
# ------------------------------------------------------------------

@router.post(
    "/failure",
    response_model=FailurePredictionResponse,
    summary="Predizer probabilidade de falha de uma execução",
    description=(
        "Usa o modelo Random Forest para estimar a probabilidade de uma execução "
        "de testes resultar em falha, com base na ferramenta, ambiente, tamanho da suite "
        "e histórico recente de falhas. O resultado é persistido em ml_predictions."
    ),
)
def predizer_falha(
    payload: FailurePredictionRequest,
    db: Session = Depends(get_db),
) -> FailurePredictionResponse:
    """
    Prediz a probabilidade de uma execução de testes falhar.

    Fatores considerados: ferramenta, ambiente, número de testes, duração,
    hora do dia, dia da semana e histórico recente de falhas da suite.
    """
    try:
        preditor = get_failure_predictor()
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    df = pd.DataFrame([payload.model_dump(exclude={"execution_id"})])
    resultado = preditor.prever_probabilidade(df).iloc[0]

    prob = float(resultado["prob_falha"])
    risco = str(resultado["risco"])

    explicacoes = {
        "baixo": f"Baixo risco de falha ({prob:.1%}). A execução tem boa chance de passar.",
        "médio": f"Risco moderado ({prob:.1%}). Monitore o resultado com atenção.",
        "alto": f"Alto risco de falha ({prob:.1%}). Considere investigar instabilidades antes de executar.",
        "crítico": f"Risco crítico ({prob:.1%}). Alta probabilidade de falha — revise a suite e o ambiente.",
    }
    interpretacao = explicacoes.get(risco, f"Probabilidade de falha: {prob:.1%}")

    registro = persistir_falha(
        db,
        execution_id=payload.execution_id,
        prob_falha=round(prob, 4),
        risco=risco,
        interpretacao=interpretacao,
        input_payload=payload.model_dump(mode="json"),
        model_version=FailurePredictor.MODEL_VERSION,
    )

    return FailurePredictionResponse(
        prob_falha=round(prob, 4),
        risco=risco,
        interpretacao=interpretacao,
        prediction_id=registro.id,
        execution_id=payload.execution_id,
    )


# ------------------------------------------------------------------
# Risk score de release
# ------------------------------------------------------------------

@router.post(
    "/risk",
    response_model=RiskScoreResponse,
    summary="Calcular risk score de uma release",
    description=(
        "Usa Regressão Logística para calcular a probabilidade de uma release "
        "causar incidentes em produção. Persiste em ml_predictions e, se version "
        "e project_name forem informados, faz upsert em releases."
    ),
)
def calcular_risk_score(
    payload: RiskScoreRequest,
    db: Session = Depends(get_db),
) -> RiskScoreResponse:
    """
    Calcula o risk score de uma release antes do deploy em produção.

    Analisa taxa de aprovação dos testes, cobertura de código, bugs abertos,
    estabilidade dos builds e histórico de incidentes para produzir um score
    de 0.0 (baixo risco) a 1.0 (alto risco).
    """
    try:
        scorer = get_risk_scorer()
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    df = pd.DataFrame([payload.model_dump(exclude={"version", "project_name"})])
    resultado = scorer.calcular_score(df).iloc[0]

    score = float(resultado["risk_score"])
    label = str(resultado["risk_label"])

    explicacoes = {
        "low": f"Risco baixo ({score:.1%}). Release com boas métricas de qualidade — deploy seguro.",
        "medium": f"Risco moderado ({score:.1%}). Avalie os pontos de atenção antes do deploy.",
        "high": f"Risco alto ({score:.1%}). Recomenda-se corrigir os problemas identificados antes de prosseguir.",
        "critical": f"Risco crítico ({score:.1%}). Não recomendado fazer deploy neste estado — risco elevado de incidente.",
    }
    interpretacao = explicacoes.get(label, f"Risk score: {score:.1%}")

    registro = persistir_risco(
        db,
        version=payload.version,
        project_name=payload.project_name,
        risk_score=round(score, 4),
        risk_label=label,
        interpretacao=interpretacao,
        input_payload=payload.model_dump(mode="json"),
        model_version=RiskScorer.MODEL_VERSION,
    )

    return RiskScoreResponse(
        risk_score=round(score, 4),
        risk_label=label,
        interpretacao=interpretacao,
        prediction_id=registro.id,
        release_id=registro.release_id,
    )
