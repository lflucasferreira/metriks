# qa-metrics-intelligence

Sistema de coleta e análise de métricas de qualidade com Inteligência Artificial.

## Stack

- **API**: Python 3.11 + FastAPI + Pydantic
- **Banco**: PostgreSQL 15 + SQLAlchemy + Alembic
- **IA**: scikit-learn (Isolation Forest, Random Forest, Regressão Logística) + Prophet
- **Infra**: Docker Compose
- **Notebooks**: Jupyter Lab

## Estrutura do projeto

```
metriks/
├── api/            # Camada HTTP — routers, schemas, dependências FastAPI
├── ingestion/      # Parsers para Cypress, Playwright, GitLab CI
├── models/         # Modelos de ML: anomalia, predição de falhas, risk score
├── migrations/     # Migrations Alembic do PostgreSQL
├── notebooks/      # Exploração e validação dos modelos
├── docker/         # Dockerfiles por serviço
└── tests/          # Testes automatizados com pytest
```

## Próximos passos

Execute as skills na ordem abaixo para completar o projeto:

1. **`/create-db-schema`** — Schema PostgreSQL + models SQLAlchemy + migration Alembic
2. **`/create-ingestion-api`** — API FastAPI com endpoints Cypress, GitLab e métricas customizadas
3. **`/create-ml-models`** — Isolation Forest, Random Forest e Regressão Logística completos
4. **`/create-docker-setup`** — docker-compose.yml e Dockerfiles completos

## Início rápido (após completar todas as skills)

```bash
# 1. Configure as variáveis de ambiente
cp .env.example .env
# Edite .env com suas senhas

# 2. Suba o ambiente Docker
docker compose up -d --build

# 3. Aplique as migrations
docker compose exec api alembic upgrade head

# 4. Acesse
# API:     http://localhost:8000
# Docs:    http://localhost:8000/docs
# Jupyter: http://localhost:8888
```

## Fontes de dados suportadas

| Ferramenta | Endpoint | Formato |
|------------|----------|---------|
| Cypress | `POST /ingest/cypress` | JSON report |
| Playwright | `POST /ingest/cypress` | JSON report |
| GitLab CI | `POST /ingest/gitlab` | Webhook |
| k6 / Customizado | `POST /ingest/metrics` | JSON livre |
