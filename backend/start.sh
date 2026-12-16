#!/bin/sh
set -eu

PORT="${PORT:-8000}"
WORKERS="${WEB_CONCURRENCY:-1}"

case "${RUN_MIGRATIONS:-true}" in
  true|1|yes)
    echo "Aplicando migraciones de base de datos..."
    alembic upgrade head
    ;;
esac

echo "Iniciando API en el puerto ${PORT} con ${WORKERS} worker(s)..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --workers "${WORKERS}"
