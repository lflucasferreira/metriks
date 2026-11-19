#!/bin/bash
# Garante que o volume compartilhado de modelos seja gravável pelo usuário jovyan.
set -e

mkdir -p /home/jovyan/models/saved

if [ "$(id -u)" = "0" ]; then
    # Arquivos criados pela API (root) ou nbconvert precisam ser reatribuídos ao jovyan
    chown -R "${NB_UID}:${NB_GID}" /home/jovyan/models
    exec runuser -u jovyan -- "$@"
fi

exec "$@"
