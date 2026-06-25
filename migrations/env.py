"""
Configuração do ambiente Alembic para migrations do PostgreSQL.
Este arquivo é executado pelo Alembic para aplicar ou reverter migrations.
"""
import os
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from dotenv import load_dotenv

# Carrega variáveis de ambiente do .env
load_dotenv()

# Objeto de configuração do Alembic (lê alembic.ini)
config = context.config

# Substitui a URL do banco pela variável de ambiente
config.set_main_option("sqlalchemy.url", os.getenv("DATABASE_URL"))

# Configura logging do Alembic
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Importa os modelos SQLAlchemy para detecção automática de mudanças
from api.database import Base
import api.models  # noqa: F401 — importa todos os modelos registrados

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Executa migrations sem conexão ativa (gera SQL puro)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Executa migrations com conexão ativa ao banco."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
