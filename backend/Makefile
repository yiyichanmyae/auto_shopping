SHELL := /bin/bash

PYTHON ?= python3
VENV := .venv
PIP := $(VENV)/bin/pip
PY := $(VENV)/bin/python
UVICORN := $(VENV)/bin/uvicorn

HOST ?= 127.0.0.1
PORT ?= 8000
API_BASE ?= http://$(HOST):$(PORT)

.PHONY: help check-python venv install install-mcp env seed run run-dev run-no-scheduler clean-db clean-artifacts train-ncf ncf-info scheduler-info scheduler-run-train scheduler-run-refresh scheduler-run-flush flush-notifications smoke smoke-fast mcp-run

help:
	@echo "Targets:"
	@echo "  make venv                 - create Python virtual environment"
	@echo "  make install              - install backend deps"
	@echo "  make install-mcp          - install MCP deps (requires Python >=3.10)"
	@echo "  make env                  - create .env from .env.example if missing"
	@echo "  make seed                 - initialize/seed database"
	@echo "  make run                  - run API server"
	@echo "  make run-no-scheduler     - run API with scheduler disabled"
	@echo "  make train-ncf            - trigger NCF training via admin endpoint"
	@echo "  make ncf-info             - fetch NCF model metadata"
	@echo "  make scheduler-info       - fetch scheduler status"
	@echo "  make scheduler-run-train  - trigger scheduler train_ncf job"
	@echo "  make scheduler-run-refresh - trigger scheduler refresh_recommendations job"
	@echo "  make scheduler-run-flush  - trigger scheduler flush_notifications job"
	@echo "  make flush-notifications  - flush email queue"
	@echo "  make smoke                - full backend smoke test"
	@echo "  make smoke-fast           - smoke test without reinstalling deps"
	@echo "  make mcp-run              - run real MCP server (Python >=3.10 + mcp installed)"
	@echo ""
	@echo "Variables:"
	@echo "  PYTHON=$(PYTHON) HOST=$(HOST) PORT=$(PORT) API_BASE=$(API_BASE)"

check-python:
	@$(PYTHON) -c 'import sys; \
assert sys.version_info >= (3, 9), f"Python >= 3.9 required, found {sys.version.split()[0]}"; \
print(f"Python OK: {sys.version.split()[0]}")'

venv: check-python
	@test -d $(VENV) || $(PYTHON) -m venv $(VENV)
	@echo "Venv ready at $(VENV)"

install: venv
	@$(PIP) install -r requirements.txt

install-mcp: venv
	@$(PY) -c 'import sys; \
assert sys.version_info >= (3, 10), "MCP SDK requires Python >= 3.10"; \
print("Python version supports MCP")'
	@$(PIP) install -r requirements-mcp.txt

env:
	@test -f .env || cp .env.example .env
	@echo ".env ready"

seed: env install
	@$(PY) seed.py

run: env install
	@$(UVICORN) app.main:app --host $(HOST) --port $(PORT)

run-dev: run

run-no-scheduler: env install
	@SCHEDULER_ENABLED=false $(UVICORN) app.main:app --host $(HOST) --port $(PORT)

clean-db:
	@rm -f auto_shopping.db
	@echo "Database removed"

clean-artifacts:
	@rm -rf artifacts
	@echo "Artifacts removed"

train-ncf:
	@curl -fsS -X POST $(API_BASE)/api/admin/ncf/train \
		-H 'Content-Type: application/json' \
		-d '{"epochs":8,"batch_size":256,"negative_ratio":2}'
	@echo

ncf-info:
	@curl -fsS $(API_BASE)/api/admin/ncf/info
	@echo

scheduler-info:
	@curl -fsS $(API_BASE)/api/admin/scheduler
	@echo

scheduler-run-train:
	@curl -fsS -X POST $(API_BASE)/api/admin/scheduler/run \
		-H 'Content-Type: application/json' \
		-d '{"job_name":"train_ncf"}'
	@echo

scheduler-run-refresh:
	@curl -fsS -X POST $(API_BASE)/api/admin/scheduler/run \
		-H 'Content-Type: application/json' \
		-d '{"job_name":"refresh_recommendations"}'
	@echo

scheduler-run-flush:
	@curl -fsS -X POST $(API_BASE)/api/admin/scheduler/run \
		-H 'Content-Type: application/json' \
		-d '{"job_name":"flush_notifications"}'
	@echo

flush-notifications:
	@curl -fsS -X POST $(API_BASE)/api/notifications/flush
	@echo

smoke:
	@./scripts/smoke_test.sh

smoke-fast:
	@INSTALL_DEPS=0 ./scripts/smoke_test.sh

mcp-run: env install install-mcp
	@cd mcp && SHOPPING_API_BASE=$(API_BASE) ../$(PY) server.py
