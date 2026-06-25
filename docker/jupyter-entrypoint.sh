#!/bin/bash
# Garante que o volume compartilhado de modelos seja gravável pelo usuário jovyan.
set -e

mkdir -p /home/jovyan/models/saved

if [ "$(id -u)" = "0" ]; then
    fix-permissions /home/jovyan/models
    exec runuser -u jovyan -- "$@"
fi

exec "$@"
