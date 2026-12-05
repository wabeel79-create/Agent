#!/usr/bin/env bash
# Kapsi-Q en MODE TEST (Linux / macOS) : base séparée data/kapsi_test.db avec les entreprises de démonstration.
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
mkdir -p data
export KAPSI_DB="$PWD/data/kapsi_test.db" KAPSI_CABINET="BIMCOT (TEST)"
[ -f "$KAPSI_DB" ] || .venv/bin/python -m app.demo
echo "Kapsi-Q MODE TEST : http://localhost:8001"
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
