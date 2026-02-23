#!/usr/bin/env bash
set -euo pipefail

python3 -m pip install -r requirements.txt
python3 seed.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
