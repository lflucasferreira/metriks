"""
Ponto de entrada da aplicação FastAPI.
Configura a aplicação, registra os routers e define eventos de ciclo de vida.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from api.routers.ingestion import router as ingestion_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicialização: conectar ao banco, carregar modelos etc.
    yield
    # Encerramento: fechar conexões, liberar recursos etc.


app = FastAPI(
    title="QA Metrics Intelligence API",
    description="API de ingestão e análise de métricas de qualidade",
    version="0.1.0",
    lifespan=lifespan,
)

# Registra o router de ingestão com prefixo /ingest
app.include_router(ingestion_router)


@app.get("/health", tags=["status"])
async def health_check():
    """Verifica se a API está no ar."""
    return {"status": "ok", "version": "0.1.0"}
