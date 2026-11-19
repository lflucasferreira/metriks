"""
Persistência de resultados de predições de ML no PostgreSQL.
"""
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.qa_models import MLPrediction, Release, TestExecution


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get_execution(db: Session, execution_id: int) -> TestExecution:
    execution = db.get(TestExecution, execution_id)
    if execution is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execução {execution_id} não encontrada.",
        )
    return execution


def registrar_predicao(
    db: Session,
    *,
    prediction_type: str,
    model_name: str,
    model_version: str,
    input_payload: dict[str, Any],
    result_payload: dict[str, Any],
    execution_id: Optional[int] = None,
    release_id: Optional[int] = None,
) -> MLPrediction:
    registro = MLPrediction(
        prediction_type=prediction_type,
        execution_id=execution_id,
        release_id=release_id,
        input_payload=input_payload,
        result_payload=result_payload,
        model_name=model_name,
        model_version=model_version,
        created_at=_now(),
    )
    db.add(registro)
    db.flush()
    return registro


def persistir_anomalia(
    db: Session,
    *,
    execution_id: Optional[int],
    anomalia: bool,
    anomalia_score: float,
    interpretacao: str,
    input_payload: dict[str, Any],
    model_version: str,
) -> MLPrediction:
    release_id = None
    if execution_id is not None:
        execution = _get_execution(db, execution_id)
        execution.anomalia = anomalia
        execution.anomalia_score = anomalia_score

    result_payload = {
        "anomalia": anomalia,
        "anomalia_score": anomalia_score,
        "interpretacao": interpretacao,
    }
    registro = registrar_predicao(
        db,
        prediction_type="anomaly",
        model_name="anomaly_detector",
        model_version=model_version,
        input_payload=input_payload,
        result_payload=result_payload,
        execution_id=execution_id,
        release_id=release_id,
    )
    db.commit()
    db.refresh(registro)
    return registro


def persistir_falha(
    db: Session,
    *,
    execution_id: Optional[int],
    prob_falha: float,
    risco: str,
    interpretacao: str,
    input_payload: dict[str, Any],
    model_version: str,
) -> MLPrediction:
    if execution_id is not None:
        execution = _get_execution(db, execution_id)
        execution.prob_falha = prob_falha
        execution.risco_falha = risco

    result_payload = {
        "prob_falha": prob_falha,
        "risco": risco,
        "interpretacao": interpretacao,
    }
    registro = registrar_predicao(
        db,
        prediction_type="failure",
        model_name="failure_predictor",
        model_version=model_version,
        input_payload=input_payload,
        result_payload=result_payload,
        execution_id=execution_id,
    )
    db.commit()
    db.refresh(registro)
    return registro


def persistir_risco(
    db: Session,
    *,
    version: Optional[str],
    project_name: Optional[str],
    risk_score: float,
    risk_label: str,
    interpretacao: str,
    input_payload: dict[str, Any],
    model_version: str,
) -> MLPrediction:
    release_id = None
    if version and project_name:
        release = db.execute(
            select(Release).where(
                Release.version == version,
                Release.project_name == project_name,
            )
        ).scalar_one_or_none()

        if release is None:
            release = Release(
                version=version,
                project_name=project_name,
                created_at=_now(),
            )
            db.add(release)
            db.flush()

        release.risk_score = risk_score
        release.risk_label = risk_label
        release.test_pass_rate = input_payload.get("test_pass_rate")
        release.coverage_percent = input_payload.get("coverage_percent")
        release.open_bugs_count = input_payload.get("open_bugs_count")
        release.critical_bugs_count = input_payload.get("critical_bugs_count")
        release.ai_model_version = model_version
        release_id = release.id

    result_payload = {
        "risk_score": risk_score,
        "risk_label": risk_label,
        "interpretacao": interpretacao,
    }
    registro = registrar_predicao(
        db,
        prediction_type="risk",
        model_name="risk_scorer",
        model_version=model_version,
        input_payload=input_payload,
        result_payload=result_payload,
        release_id=release_id,
    )
    db.commit()
    db.refresh(registro)
    return registro
