"""
Migration inicial: cria as 4 tabelas do sistema de métricas de QA.

Tabelas criadas:
- test_executions: execuções de suites de testes automatizados
- ci_builds: builds e pipelines do GitLab CI/CD
- bugs_incidents: bugs e incidentes registrados
- releases: releases com risk score calculado pela IA

Revision ID: 001
Revises: (nenhuma — primeira migration)
Create Date: gerado automaticamente pelo Alembic
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# Identificadores únicos desta migration para o Alembic
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Cria todas as tabelas do schema de métricas."""

    # ------------------------------------------------------------------
    # Tabela: test_executions
    # Armazena cada execução de suite de testes (Cypress, Playwright, k6)
    # ------------------------------------------------------------------
    op.create_table(
        "test_executions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("suite_name", sa.String(255), nullable=False,
                  comment="Nome da suite de testes (ex: 'checkout-flow')"),
        sa.Column("tool", sa.String(50), nullable=False,
                  comment="Ferramenta usada: cypress, playwright, k6"),
        sa.Column("result", sa.String(20), nullable=False,
                  comment="Resultado: passed, failed, flaky, skipped"),
        sa.Column("total_tests", sa.Integer, nullable=False, default=0),
        sa.Column("passed_tests", sa.Integer, nullable=False, default=0),
        sa.Column("failed_tests", sa.Integer, nullable=False, default=0),
        sa.Column("skipped_tests", sa.Integer, nullable=False, default=0),
        sa.Column("duration_seconds", sa.Float, nullable=True,
                  comment="Duração total da execução em segundos"),
        sa.Column("environment", sa.String(50), nullable=True,
                  comment="Ambiente: development, staging, production"),
        sa.Column("branch", sa.String(255), nullable=True,
                  comment="Branch do repositório onde os testes rodaram"),
        sa.Column("commit_sha", sa.String(40), nullable=True),
        sa.Column("metadata", JSONB, nullable=True,
                  comment="Dados extras do relatório original em JSON"),
        sa.Column("executed_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
    )
    # Índices para consultas frequentes por ferramenta, resultado e data
    op.create_index("idx_test_executions_tool", "test_executions", ["tool"])
    op.create_index("idx_test_executions_result", "test_executions", ["result"])
    op.create_index("idx_test_executions_executed_at", "test_executions", ["executed_at"])
    op.create_index("idx_test_executions_branch", "test_executions", ["branch"])

    # ------------------------------------------------------------------
    # Tabela: ci_builds
    # Armazena builds e pipelines do GitLab CI/CD
    # ------------------------------------------------------------------
    op.create_table(
        "ci_builds",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("pipeline_id", sa.String(100), nullable=False,
                  comment="ID do pipeline no GitLab"),
        sa.Column("project_name", sa.String(255), nullable=False),
        sa.Column("branch", sa.String(255), nullable=True),
        sa.Column("commit_sha", sa.String(40), nullable=True),
        sa.Column("status", sa.String(30), nullable=False,
                  comment="Status: success, failed, canceled, running"),
        sa.Column("coverage_percent", sa.Float, nullable=True,
                  comment="Cobertura de código em percentual (0-100)"),
        sa.Column("duration_seconds", sa.Integer, nullable=True,
                  comment="Duração total do pipeline em segundos"),
        sa.Column("stages_count", sa.Integer, nullable=True),
        sa.Column("failed_jobs", JSONB, nullable=True,
                  comment="Lista de jobs que falharam com detalhes"),
        sa.Column("triggered_by", sa.String(100), nullable=True,
                  comment="Usuário ou sistema que disparou o pipeline"),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("finished_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
    )
    op.create_index("idx_ci_builds_status", "ci_builds", ["status"])
    op.create_index("idx_ci_builds_project", "ci_builds", ["project_name"])
    op.create_index("idx_ci_builds_branch", "ci_builds", ["branch"])
    op.create_index("idx_ci_builds_started_at", "ci_builds", ["started_at"])

    # ------------------------------------------------------------------
    # Tabela: bugs_incidents
    # Armazena bugs e incidentes para análise de tendências e risk scoring
    # ------------------------------------------------------------------
    op.create_table(
        "bugs_incidents",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("external_id", sa.String(100), nullable=True,
                  comment="ID no sistema de rastreamento (Jira, GitLab Issues etc.)"),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False,
                  comment="Severidade: critical, high, medium, low"),
        sa.Column("component", sa.String(255), nullable=True,
                  comment="Componente ou módulo afetado"),
        sa.Column("environment", sa.String(50), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, default="open",
                  comment="Status: open, in_progress, resolved, closed"),
        sa.Column("found_in_version", sa.String(50), nullable=True),
        sa.Column("fixed_in_version", sa.String(50), nullable=True),
        sa.Column("time_to_resolve_hours", sa.Float, nullable=True,
                  comment="Tempo total de resolução em horas"),
        sa.Column("metadata", JSONB, nullable=True),
        sa.Column("opened_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("closed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
    )
    op.create_index("idx_bugs_severity", "bugs_incidents", ["severity"])
    op.create_index("idx_bugs_component", "bugs_incidents", ["component"])
    op.create_index("idx_bugs_status", "bugs_incidents", ["status"])
    op.create_index("idx_bugs_opened_at", "bugs_incidents", ["opened_at"])

    # ------------------------------------------------------------------
    # Tabela: releases
    # Armazena releases com risk score calculado pelos modelos de IA
    # ------------------------------------------------------------------
    op.create_table(
        "releases",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("version", sa.String(50), nullable=False, unique=True,
                  comment="Versão da release (ex: '1.4.2', 'v2024.12')"),
        sa.Column("project_name", sa.String(255), nullable=False),
        sa.Column("risk_score", sa.Float, nullable=True,
                  comment="Score de risco calculado pela IA (0.0 = baixo risco, 1.0 = alto risco)"),
        sa.Column("risk_label", sa.String(20), nullable=True,
                  comment="Rótulo calculado: low, medium, high, critical"),
        sa.Column("test_pass_rate", sa.Float, nullable=True,
                  comment="Taxa de aprovação dos testes antes do release (0-100)"),
        sa.Column("coverage_percent", sa.Float, nullable=True),
        sa.Column("open_bugs_count", sa.Integer, nullable=True,
                  comment="Quantidade de bugs abertos no momento do release"),
        sa.Column("critical_bugs_count", sa.Integer, nullable=True),
        sa.Column("ai_model_version", sa.String(50), nullable=True,
                  comment="Versão do modelo de IA que calculou o risk score"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("released_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
    )
    op.create_index("idx_releases_version", "releases", ["version"])
    op.create_index("idx_releases_risk_label", "releases", ["risk_label"])
    op.create_index("idx_releases_released_at", "releases", ["released_at"])


def downgrade() -> None:
    """Remove todas as tabelas criadas nesta migration (rollback)."""
    op.drop_table("releases")
    op.drop_table("bugs_incidents")
    op.drop_table("ci_builds")
    op.drop_table("test_executions")
