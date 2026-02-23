SHELL := /bin/bash

BACKEND_DIR := backend
FRONTEND_DIR := frontend

HOST ?= 127.0.0.1
PORT ?= 8000
API_BASE ?= http://$(HOST):$(PORT)

.PHONY: help backend-help frontend-help install-backend install-frontend install-all env seed run-backend run-backend-no-scheduler run-frontend smoke smoke-fast train-ncf ncf-info scheduler-info scheduler-run-train scheduler-run-refresh scheduler-run-flush flush-notifications mcp-install mcp-run dev clean-backend-db clean-backend-artifacts

help:
	@echo "Root targets:"
	@echo "  make install-all            - install backend + frontend dependencies"
	@echo "  make env                    - prepare backend .env"
	@echo "  make seed                   - seed backend database"
	@echo "  make run-backend            - run backend API"
	@echo "  make run-frontend           - run frontend dev server"
	@echo "  make dev                    - show command pair for running both services"
	@echo "  make smoke                  - full backend smoke test"
	@echo "  make smoke-fast             - backend smoke test without dependency install"
	@echo "  make train-ncf              - trigger NCF training"
	@echo "  make ncf-info               - show NCF model info"
	@echo "  make scheduler-info         - show scheduler status"
	@echo "  make scheduler-run-train    - run train_ncf scheduler job now"
	@echo "  make scheduler-run-refresh  - run refresh_recommendations scheduler job now"
	@echo "  make scheduler-run-flush    - run flush_notifications scheduler job now"
	@echo "  make flush-notifications    - flush queued notifications"
	@echo "  make mcp-install            - install MCP SDK deps (Python >=3.10)"
	@echo "  make mcp-run                - run MCP server"
	@echo "  make clean-backend-db       - remove backend SQLite DB"
	@echo "  make clean-backend-artifacts - remove backend artifacts"
	@echo ""
	@echo "Variables:"
	@echo "  HOST=$(HOST) PORT=$(PORT) API_BASE=$(API_BASE)"

backend-help:
	@$(MAKE) -C $(BACKEND_DIR) help

frontend-help:
	@echo "Frontend targets:"
	@echo "  make install-frontend"
	@echo "  make run-frontend"

install-backend:
	@$(MAKE) -C $(BACKEND_DIR) install

env:
	@$(MAKE) -C $(BACKEND_DIR) env

seed:
	@$(MAKE) -C $(BACKEND_DIR) seed

run-backend:
	@$(MAKE) -C $(BACKEND_DIR) run HOST=$(HOST) PORT=$(PORT)

run-backend-no-scheduler:
	@$(MAKE) -C $(BACKEND_DIR) run-no-scheduler HOST=$(HOST) PORT=$(PORT)

install-frontend:
	@cd $(FRONTEND_DIR) && npm install

run-frontend:
	@cd $(FRONTEND_DIR) && npm run dev

install-all: install-backend install-frontend

smoke:
	@$(MAKE) -C $(BACKEND_DIR) smoke

smoke-fast:
	@$(MAKE) -C $(BACKEND_DIR) smoke-fast

train-ncf:
	@$(MAKE) -C $(BACKEND_DIR) train-ncf API_BASE=$(API_BASE)

ncf-info:
	@$(MAKE) -C $(BACKEND_DIR) ncf-info API_BASE=$(API_BASE)

scheduler-info:
	@$(MAKE) -C $(BACKEND_DIR) scheduler-info API_BASE=$(API_BASE)

scheduler-run-train:
	@$(MAKE) -C $(BACKEND_DIR) scheduler-run-train API_BASE=$(API_BASE)

scheduler-run-refresh:
	@$(MAKE) -C $(BACKEND_DIR) scheduler-run-refresh API_BASE=$(API_BASE)

scheduler-run-flush:
	@$(MAKE) -C $(BACKEND_DIR) scheduler-run-flush API_BASE=$(API_BASE)

flush-notifications:
	@$(MAKE) -C $(BACKEND_DIR) flush-notifications API_BASE=$(API_BASE)

mcp-install:
	@$(MAKE) -C $(BACKEND_DIR) install-mcp

mcp-run:
	@$(MAKE) -C $(BACKEND_DIR) mcp-run API_BASE=$(API_BASE)

dev:
	@echo "Run in terminal 1: make run-backend"
	@echo "Run in terminal 2: make run-frontend"

clean-backend-db:
	@$(MAKE) -C $(BACKEND_DIR) clean-db

clean-backend-artifacts:
	@$(MAKE) -C $(BACKEND_DIR) clean-artifacts
