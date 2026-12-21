#!/bin/sh
set -eu
alembic upgrade head
python seed_db.py
python reindex.py --startup
# Access logs include query strings (WS tickets and AI search text).
exec uvicorn main:app --host 0.0.0.0 --port 8000 --no-access-log --log-level warning --root-path "${UVICORN_ROOT_PATH:-}"
