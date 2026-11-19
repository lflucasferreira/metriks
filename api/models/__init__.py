"""
Importa todos os modelos SQLAlchemy para garantir que o Alembic
os detecte ao gerar automigrações.
"""
from .qa_models import TestExecution, CIBuild, BugIncident, Release, MLPrediction

__all__ = ["TestExecution", "CIBuild", "BugIncident", "Release", "MLPrediction"]
