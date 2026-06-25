"""
Registro central dos modelos de ML.

Carrega e armazena em memória os modelos treinados para reutilização
entre requests. Os modelos são carregados sob demanda (lazy loading)
e ficam em cache até o processo ser reiniciado.

Uso:
    from api.ml_registry import get_anomaly_detector, get_failure_predictor, get_risk_scorer
"""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Caminhos padrão dos modelos salvos em disco
_ANOMALY_MODEL_PATH = os.getenv("ANOMALY_MODEL_PATH", "models/saved/anomaly_detector.joblib")
_FAILURE_MODEL_PATH = os.getenv("FAILURE_MODEL_PATH", "models/saved/failure_predictor.joblib")
_RISK_MODEL_PATH = os.getenv("RISK_MODEL_PATH", "models/saved/risk_scorer.joblib")

# Cache dos modelos carregados (None = ainda não carregado)
_anomaly_detector = None
_failure_predictor = None
_risk_scorer = None


def get_anomaly_detector():
    """
    Retorna o AnomalyDetector carregado do disco.

    Raises:
        RuntimeError: Se o modelo não foi treinado e salvo ainda.
    """
    global _anomaly_detector

    if _anomaly_detector is None:
        if not os.path.exists(_ANOMALY_MODEL_PATH):
            raise RuntimeError(
                f"Modelo de anomalias não encontrado em '{_ANOMALY_MODEL_PATH}'. "
                "Treine o modelo com AnomalyDetector.treinar() e salve com .salvar() antes de usar este endpoint."
            )
        from models.anomaly_detector import AnomalyDetector
        _anomaly_detector = AnomalyDetector.carregar(_ANOMALY_MODEL_PATH)
        logger.info("AnomalyDetector carregado do disco.")

    return _anomaly_detector


def get_failure_predictor():
    """
    Retorna o FailurePredictor carregado do disco.

    Raises:
        RuntimeError: Se o modelo não foi treinado e salvo ainda.
    """
    global _failure_predictor

    if _failure_predictor is None:
        if not os.path.exists(_FAILURE_MODEL_PATH):
            raise RuntimeError(
                f"Modelo de predição de falhas não encontrado em '{_FAILURE_MODEL_PATH}'. "
                "Treine o modelo com FailurePredictor.treinar() e salve com .salvar() antes de usar este endpoint."
            )
        from models.failure_predictor import FailurePredictor
        _failure_predictor = FailurePredictor.carregar(_FAILURE_MODEL_PATH)
        logger.info("FailurePredictor carregado do disco.")

    return _failure_predictor


def get_risk_scorer():
    """
    Retorna o RiskScorer carregado do disco.

    Raises:
        RuntimeError: Se o modelo não foi treinado e salvo ainda.
    """
    global _risk_scorer

    if _risk_scorer is None:
        if not os.path.exists(_RISK_MODEL_PATH):
            raise RuntimeError(
                f"Modelo de risk scoring não encontrado em '{_RISK_MODEL_PATH}'. "
                "Treine o modelo com RiskScorer.treinar() e salve com .salvar() antes de usar este endpoint."
            )
        from models.risk_scorer import RiskScorer
        _risk_scorer = RiskScorer.carregar(_RISK_MODEL_PATH)
        logger.info("RiskScorer carregado do disco.")

    return _risk_scorer


def invalidar_cache():
    """
    Invalida o cache dos modelos em memória.
    Útil após re-treinamento para forçar o recarregamento do disco.
    """
    global _anomaly_detector, _failure_predictor, _risk_scorer
    _anomaly_detector = None
    _failure_predictor = None
    _risk_scorer = None
    logger.info("Cache de modelos ML invalidado.")


def status_modelos() -> dict:
    """
    Retorna o status de disponibilidade de cada modelo no disco.
    Não carrega os modelos — apenas verifica se os arquivos existem.
    """
    return {
        "anomaly_detector": {
            "disponivel": os.path.exists(_ANOMALY_MODEL_PATH),
            "caminho": _ANOMALY_MODEL_PATH,
            "em_cache": _anomaly_detector is not None,
        },
        "failure_predictor": {
            "disponivel": os.path.exists(_FAILURE_MODEL_PATH),
            "caminho": _FAILURE_MODEL_PATH,
            "em_cache": _failure_predictor is not None,
        },
        "risk_scorer": {
            "disponivel": os.path.exists(_RISK_MODEL_PATH),
            "caminho": _RISK_MODEL_PATH,
            "em_cache": _risk_scorer is not None,
        },
    }
