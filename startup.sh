#!/usr/bin/env bash
# Azure App Service (Linux) - comando de arranque
# Crea carpeta de datos persistente, asegura el lexicon de VADER y arranca gunicorn.
mkdir -p "${DATA_DIR:-/home/data}"
python -m nltk.downloader vader_lexicon || true
exec gunicorn -k uvicorn.workers.UvicornWorker -w 2 --bind=0.0.0.0:${PORT:-8000} --timeout 600 backend.api:app
