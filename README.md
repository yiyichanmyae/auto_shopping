# Auto Shopping Agent System

End-to-end AI-enabled clothing commerce platform with:
- Beautiful React storefront for categories such as skirts, blouses, dresses, lingerie, and jackets
- FastAPI backend with standardized relational schema for products, users, interactions, orders, tracking, and notifications
- LLM-assisted semantic search and policy-based email decisioning
- Hybrid recommendations: collaborative behavior + NCF model + optional LLM scoring
- Automated background jobs for model refresh, recommendation refresh, and notification dispatch
- MCP server interface for tool-driven operation from external agent clients

![System Overview](docs/diagrams/system-overview.svg)

## Repository Layout
- `backend/`: API, data model, recommendation/search/order services, scheduler, MCP server
- `frontend/`: customer-facing UI and interaction workflows
- `docs/diagrams/`: system and flow diagrams used by the documentation

```text
auto_shopping/
├── Makefile
├── README.md
├── backend/
│   ├── Makefile
│   ├── README.md
│   ├── WORKFLOW_IMPLEMENTATION.md
│   ├── app/
│   ├── mcp/
│   ├── scripts/
│   ├── requirements.txt
│   ├── requirements-mcp.txt
│   └── seed.py
├── frontend/
│   ├── README.md
│   ├── src/
│   ├── package.json
│   └── vite.config.js
└── docs/
    ├── README.md
    └── diagrams/
```

## Quick Start (Root)

1. Install all dependencies:
```bash
make install-all
```

2. Prepare backend environment and seed data:
```bash
make env
make seed
```

3. Run services in two terminals:
```bash
make run-backend
```
```bash
make run-frontend
```

4. Open:
- Frontend: `http://localhost:5173`
- API docs: `http://127.0.0.1:8000/docs`

## Operational Commands

From repository root:
- `make smoke`: full backend smoke test
- `make smoke-fast`: smoke test without dependency reinstall
- `make train-ncf`: trigger NCF training via admin endpoint
- `make ncf-info`: show trained model metadata
- `make scheduler-info`: inspect scheduled jobs
- `make scheduler-run-train`
- `make scheduler-run-refresh`
- `make scheduler-run-flush`
- `make mcp-install`: install MCP SDK requirements (Python >= 3.10)
- `make mcp-run`: run MCP server

## Documentation by Subsystem

- Docs hub: `docs/README.md`
- Backend system guide: `backend/README.md`
- Frontend system guide: `frontend/README.md`
- Backend workflow implementation detail: `backend/WORKFLOW_IMPLEMENTATION.md`
- Frontend workflow implementation detail: `frontend/WORKFLOW_IMPLEMENTATION.md`

## Runtime Requirements

- Python 3.9+ for backend API and core services
- Python 3.10+ for MCP SDK runtime
- Node 18+ for frontend

## Notes

- Default DB is SQLite (`backend/auto_shopping.db`), suitable for local development.
- For production, migrate to PostgreSQL and split scheduler/worker processes from API runtime.
