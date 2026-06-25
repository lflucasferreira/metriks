"""
Parser para webhooks de Pipeline Events do GitLab CI.
Transforma o payload do webhook em um objeto CIBuild para o banco.
"""
from datetime import datetime
from api.models.qa_models import CIBuild
from api.schemas.ingestion_schemas import GitLabWebhookPayload


def parse_gitlab_webhook(payload: GitLabWebhookPayload) -> CIBuild:
    """
    Converte um GitLabWebhookPayload em um CIBuild pronto para persistir.

    Args:
        payload: Dados validados do webhook GitLab CI

    Returns:
        CIBuild: Objeto mapeado para a tabela ci_builds
    """
    pipeline = payload.object_attributes
    project = payload.project

    # Extrai jobs que falharam para análise posterior
    failed_jobs = None
    if payload.builds:
        falhas = [
            {"name": job.get("name"), "stage": job.get("stage"), "status": job.get("status")}
            for job in payload.builds
            if job.get("status") in ("failed", "canceled")
        ]
        failed_jobs = falhas if falhas else None

    # Extrai informações do usuário que disparou o pipeline
    triggered_by = None
    if payload.user:
        triggered_by = payload.user.get("username") or payload.user.get("name")

    return CIBuild(
        pipeline_id=str(pipeline.id),
        project_name=project.path_with_namespace or project.name,
        branch=None,  # GitLab não envia branch diretamente no pipeline event
        commit_sha=payload.commit.id if payload.commit else None,
        status=pipeline.status,
        coverage_percent=None,  # Extraído de outro endpoint se necessário
        duration_seconds=pipeline.duration,
        stages_count=None,
        failed_jobs=failed_jobs,
        triggered_by=triggered_by,
        started_at=pipeline.created_at,
        finished_at=pipeline.finished_at,
        created_at=datetime.utcnow(),
    )
