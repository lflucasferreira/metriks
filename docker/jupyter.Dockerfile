# jupyter.Dockerfile
# Imagem Jupyter Lab com todas as dependências de IA do projeto

FROM jupyter/base-notebook:python-3.11

# Usuário root temporariamente para instalar dependências do sistema
USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY docker/jupyter-entrypoint.sh /usr/local/bin/jupyter-entrypoint.sh
RUN chmod +x /usr/local/bin/jupyter-entrypoint.sh

# Volta para o usuário padrão do Jupyter (jovyan)
USER $NB_UID

# Instala dependências Python necessárias nos notebooks
RUN pip install --no-cache-dir \
    scikit-learn==1.5.0 \
    pandas==2.2.2 \
    numpy==1.26.4 \
    prophet==1.1.5 \
    sqlalchemy==2.0.31 \
    psycopg2-binary==2.9.9 \
    matplotlib==3.9.0 \
    seaborn==0.13.2 \
    plotly==5.22.0 \
    joblib==1.4.2 \
    python-dotenv==1.0.1 \
    ipywidgets==8.1.3

# Define o diretório de trabalho do Jupyter
WORKDIR /home/jovyan

# Porta padrão do Jupyter Lab
EXPOSE 8888

# Entrypoint roda como root para ajustar permissões do volume de modelos
USER root
ENTRYPOINT ["/usr/local/bin/jupyter-entrypoint.sh"]
