# api.Dockerfile
# Imagem para a API FastAPI com hot-reload em desenvolvimento
# e produção enxuta quando necessário

FROM python:3.11-slim

# Define o diretório de trabalho dentro do container
WORKDIR /app

# Instala dependências do sistema necessárias para psycopg2 e compilação
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copia apenas o requirements.txt primeiro para aproveitar o cache do Docker
# (esta camada só é reconstruída quando requirements.txt mudar)
COPY requirements.txt .

# Instala dependências Python
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copia o restante do código do projeto
COPY . .

# Cria o diretório para armazenar os modelos treinados
RUN mkdir -p models/saved

# Porta exposta pela API
EXPOSE 8000

# Healthcheck para verificar se a API está respondendo
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Comando padrão (sobrescrito pelo docker-compose para hot-reload)
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
