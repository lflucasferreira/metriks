"""
Adiciona persistência de predições de ML.

- Colunas em test_executions: anomalia, anomalia_score, prob_falha, risco_falha
- Tabela ml_predictions: histórico de todas as predições

Revision ID: 002
Revises: 001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "test_executions",
        sa.Column("anomalia", sa.Boolean(), nullable=True,
                  comment="Resultado da detecção de anomalia (Isolation Forest)"),
    )
    op.add_column(
        "test_executions",
        sa.Column("anomalia_score", sa.Float(), nullable=True,
                  comment="Score de anomalia: quanto mais negativo, mais anômalo"),
    )
    op.add_column(
        "test_executions",
        sa.Column("prob_falha", sa.Float(), nullable=True,
                  comment="Probabilidade de falha predita (Random Forest)"),
    )
    op.add_column(
        "test_executions",
        sa.Column("risco_falha", sa.String(20), nullable=True,
                  comment="Categoria de risco de falha: baixo, médio, alto, crítico"),
    )

    op.create_table(
        "ml_predictions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("prediction_type", sa.String(20), nullable=False,
                  comment="Tipo: anomaly, failure, risk"),
        sa.Column("execution_id", sa.Integer,
                  sa.ForeignKey("test_executions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("release_id", sa.Integer,
                  sa.ForeignKey("releases.id", ondelete="SET NULL"), nullable=True),
        sa.Column("input_payload", JSONB, nullable=False,
                  comment="Payload recebido na requisição"),
        sa.Column("result_payload", JSONB, nullable=False,
                  comment="Resultado retornado pela predição"),
        sa.Column("model_name", sa.String(50), nullable=False),
        sa.Column("model_version", sa.String(20), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True),
                  server_default=sa.text("NOW()"), nullable=False),
    )
    op.create_index("idx_ml_predictions_type", "ml_predictions", ["prediction_type"])
    op.create_index("idx_ml_predictions_execution", "ml_predictions", ["execution_id"])
    op.create_index("idx_ml_predictions_release", "ml_predictions", ["release_id"])
    op.create_index("idx_ml_predictions_created_at", "ml_predictions", ["created_at"])


def downgrade() -> None:
    op.drop_table("ml_predictions")
    op.drop_column("test_executions", "risco_falha")
    op.drop_column("test_executions", "prob_falha")
    op.drop_column("test_executions", "anomalia_score")
    op.drop_column("test_executions", "anomalia")
