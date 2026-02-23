# Backend System README

Backend service for Auto Shopping: API, learning system, order pipeline, notifications, scheduler, and MCP integration points.

![Backend Flow](../docs/diagrams/backend-flow.svg)

Related docs:
- Root overview: `../README.md`
- Docs hub: `../docs/README.md`
- Frontend guide: `../frontend/README.md`
- Backend workflow deep dive: `WORKFLOW_IMPLEMENTATION.md`

## 1. Purpose

The backend is the system-of-record and decision engine. It is responsible for:
- product and user persistence
- semantic search scoring
- interaction capture and recommendation generation
- checkout, payment confirmation, and tracking updates
- notification queueing and delivery
- scheduled model/ops maintenance
- MCP-accessible tool operations

## 2. Tech Stack

- FastAPI
- SQLAlchemy ORM
- SQLite (default; PostgreSQL-ready via `DATABASE_URL`)
- APScheduler
- PyTorch (NCF model)
- Optional LLM API integration
- Optional SMTP provider integration

## 3. Directory Structure

```text
backend/
├── Makefile
├── README.md
├── WORKFLOW_IMPLEMENTATION.md
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── services/
│   └── main.py
├── mcp/
│   ├── server.py
│   └── shopping_mcp_server.py
├── scripts/
│   └── smoke_test.sh
├── requirements.txt
├── requirements-mcp.txt
└── seed.py
```

- `app/main.py`: API app + lifecycle hooks
- `app/api/routes.py`: REST endpoints
- `app/models/entities.py`: DB schema
- `app/services/search_service.py`: candidate search + LLM scoring
- `app/services/recommendation_service.py`: hybrid recommendation serving
- `app/services/ncf_service.py`: NCF training/inference/checkpoint handling
- `app/services/order_service.py`: order/payment/tracking logic
- `app/services/email_service.py`: notification queue + flush sender
- `app/services/jobs_service.py`: scheduler jobs and controls
- `mcp/server.py`: MCP stdio server exposing backend tools
- `scripts/smoke_test.sh`: full backend operational validation

## 4. Data Model Summary

Core tables:
- `users`
- `categories`
- `items`
- `user_interactions`
- `recommendations`
- `orders`
- `order_lines`
- `payments`
- `order_tracking_events`
- `email_notifications`

Data is normalized so recommendation, order audit, and notification histories are queryable and replayable.

## 5. API Domains

Identity + catalog:
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/categories`
- `GET /api/items`
- `GET /api/search`

Learning + recommendations:
- `POST /api/interactions`
- `POST /api/recommendations/{user_id}/refresh`
- `GET /api/recommendations/{user_id}`

Commerce:
- `POST /api/orders`
- `POST /api/orders/{order_id}/pay`
- `PATCH /api/orders/{order_id}/status`
- `GET /api/orders/{order_id}`

Notifications:
- `POST /api/notifications/flush`

Admin operations:
- `POST /api/admin/ncf/train`
- `GET /api/admin/ncf/info`
- `GET /api/admin/scheduler`
- `POST /api/admin/scheduler/run`

## 6. Recommendation Design

Hybrid scoring path:
1. Build collaborative preference scores from weighted interactions.
2. If NCF checkpoint exists, infer user-item match probabilities.
3. Optionally include LLM judge score over profile/item text.
4. Persist top results to `recommendations` table with reason text.

Fallback behavior:
- If model is missing/unavailable, recommendation still works (collaborative + LLM/heuristic).
- If LLM API not configured, deterministic heuristic scoring is used.

## 7. Scheduler Design

Scheduler starts in app lifespan when `SCHEDULER_ENABLED=true`.

Jobs:
- `train_ncf`: periodic model retraining
- `refresh_recommendations`: periodic all-user recommendation refresh
- `flush_notifications`: periodic email queue dispatch

Manual run-now via API ensures deterministic operational control.

## 8. Setup and Run

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python3 seed.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: `http://127.0.0.1:8000/docs`

## 9. Make Targets (backend)

- `make help`
- `make install`
- `make env`
- `make seed`
- `make run`
- `make run-no-scheduler`
- `make smoke`
- `make smoke-fast`
- `make train-ncf`
- `make ncf-info`
- `make scheduler-info`
- `make scheduler-run-train`
- `make scheduler-run-refresh`
- `make scheduler-run-flush`
- `make flush-notifications`
- `make install-mcp` (Python 3.10+)
- `make mcp-run`

## 10. MCP Runtime

MCP SDK requires Python 3.10+.

Install and run:
```bash
cd backend
make install-mcp
make mcp-run
```

Claude/Cursor MCP clients can call exposed tools for search, recommendations, orders, scheduler operations, and NCF admin actions.

## 11. Validation

Recommended first validation:
```bash
cd backend
./scripts/smoke_test.sh
```

This validates API startup, interactions, model training, recommendations, checkout, notifications, and scheduler controls.

## 12. Workflow Document

- Detailed backend workflow and diagrams: `WORKFLOW_IMPLEMENTATION.md`
