# Backend Workflow Implementation

This document explains why and how backend workflows are implemented, session by session, including runtime decision paths and operational controls.

![System Context](../docs/diagrams/system-overview.svg)

![Backend Session Flow](../docs/diagrams/backend-flow.svg)

![Backend Runtime Sequence](../docs/diagrams/backend-sequence.svg)

Related docs:
- Backend guide: `README.md`
- Frontend workflow: `../frontend/WORKFLOW_IMPLEMENTATION.md`
- Docs hub: `../docs/README.md`

## 1. Backend Design Objectives

- Preserve complete business state in a normalized database.
- Keep recommendation quality improving from user behavior.
- Guarantee order lifecycle traceability from creation to delivery updates.
- Decouple communication side effects (emails) from core transactions.
- Support automated operations through scheduler and MCP tools.

## 2. Architectural Layers

1. API layer (`app/api/routes.py`): request validation + endpoint contracts.
2. Service layer (`app/services/*`): business logic and integration orchestration.
3. Persistence layer (`app/models/entities.py`, SQLAlchemy session): canonical data storage.
4. Automation layer (`app/services/jobs_service.py`): scheduled operational refresh.
5. Agent interface layer (`mcp/server.py`): tool-centric control surface for external agents.

## 3. Session Workflows

## Session A: Catalog + Identity Bootstrap

Why:
- Every downstream process requires trusted item and user records.

How:
- Seed categories and items with rich metadata: sizes, lengths, material, model details, images.
- Register users by unique email identity.
- Expose baseline read APIs for categories and items.

Primary files:
- `seed.py`
- `app/models/entities.py`
- `app/api/routes.py`

## Session B: Search Session (Structured + Semantic)

Why:
- Fashion queries are often intent-based and not purely keyword-based.

How:
- Query candidate items from structured SQL matching across item/category fields.
- Re-rank candidates through `llm_service.judge_match`.
- Fallback to deterministic heuristic matching if external LLM is unavailable.

Primary files:
- `app/services/search_service.py`
- `app/services/llm_service.py`

API:
- `GET /api/search`

## Session C: Interaction Session (Learning Signal Ingestion)

Why:
- Recommendation quality depends on high-signal behavior logs.

How:
- Persist interactions as atomic records with event type, duration, metadata, and timestamp.
- Supported events: `view`, `click`, `like`, `purchase`, `search`.
- Use weighted event scoring in recommendation/model pipelines.

Primary files:
- `app/models/entities.py` (`user_interactions`)
- `app/api/routes.py`

API:
- `POST /api/interactions`

## Session D: Recommendation Session (Hybrid Ranking)

Why:
- Single-strategy recommenders are brittle for sparse or changing behavior.

How:
- Build collaborative scores from interaction history.
- Pull NCF probabilities when trained model is available.
- Blend optional LLM semantic score for text affinity.
- Persist results with score explanations for observability.

Blend logic:
- with NCF: `0.45 * collaborative + 0.25 * llm + 0.30 * ncf`
- without NCF: `0.70 * collaborative + 0.30 * llm`

Primary files:
- `app/services/recommendation_service.py`
- `app/services/ncf_service.py`

APIs:
- `POST /api/recommendations/{user_id}/refresh`
- `GET /api/recommendations/{user_id}`

## Session E: Model Session (NCF Training + Serving)

Why:
- Learned embeddings improve personalization beyond heuristic popularity.

How:
- Convert interactions into implicit feedback dataset.
- Apply negative sampling from unseen items.
- Train PyTorch NCF model and checkpoint to `artifacts/`.
- Load checkpoint lazily during recommendation inference.

Primary files:
- `app/services/ncf_service.py`

APIs:
- `POST /api/admin/ncf/train`
- `GET /api/admin/ncf/info`

## Session F: Commerce Session (Order + Payment + Tracking)

Why:
- Transactional correctness and tracking history are essential for shopping systems.

How:
- Create order and order lines with computed total.
- Confirm payment via `visa`, `mastercard`, or `qr`.
- Persist tracking transitions in append-only event table.
- Return full order detail for timeline rendering.

Primary files:
- `app/services/order_service.py`
- `app/models/entities.py`

APIs:
- `POST /api/orders`
- `POST /api/orders/{order_id}/pay`
- `PATCH /api/orders/{order_id}/status`
- `GET /api/orders/{order_id}`

## Session G: Notification Session (Queue + Dispatch)

Why:
- Communication reliability requires asynchronous and auditable delivery.

How:
- Decide whether to notify using policy logic (`llm_service.should_send_email`).
- Queue notifications in DB, not inline SMTP sends during order path.
- Flush queue via SMTP provider or mock mode.

Primary files:
- `app/services/email_service.py`

API:
- `POST /api/notifications/flush`

## Session H: Automation Session (Scheduler)

Why:
- Recommendation systems require periodic refresh and maintenance.

How:
- Start APScheduler during app lifespan if enabled.
- Schedule recurrent jobs:
  - `train_ncf`
  - `refresh_recommendations`
  - `flush_notifications`
- Expose status and run-now endpoints for operational control.

Primary files:
- `app/services/jobs_service.py`
- `app/main.py`

APIs:
- `GET /api/admin/scheduler`
- `POST /api/admin/scheduler/run`

## Session I: Agent Session (MCP Tooling)

Why:
- External AI agents need stable and typed capability boundaries.

How:
- Expose backend operations as MCP tools over stdio transport.
- Keep backend APIs as source-of-truth execution path.
- Use MCP tools for search, rec refresh, order ops, NCF/scheduler administration.

Primary files:
- `mcp/server.py`
- `mcp/shopping_mcp_server.py`

## 4. Reliability and Failure Strategy

- LLM fallback: heuristic scoring/policy when LLM API unavailable.
- NCF fallback: recommendation continues without model checkpoint.
- Notification queue: prevents email failures from breaking orders.
- Scheduler control APIs: allow manual intervention for stalled jobs.
- Smoke test script: verifies full operational chain.
- Makefile automation: improves consistency across sessions.

## 5. Operational Playbook

1. `make install`
2. `make env`
3. `make seed`
4. `make run`
5. Separate terminal: `make smoke-fast`
6. Optional MCP runtime (Python >= 3.10): `make install-mcp && make mcp-run`

## 6. Constraints and Next Production Steps

Constraints:
- MCP SDK requires Python 3.10+.
- Default SQLite limits horizontal scaling.
- Payment confirmation is simulated and not gateway-webhook based.

Production steps:
- Migrate DB to PostgreSQL.
- Move scheduler to dedicated worker process.
- Add message queue for notification and model training pipelines.
- Replace payment simulation with provider webhooks and reconciliation logic.
