# Frontend Workflow Implementation

This document explains why and how frontend user sessions are implemented, including UI state transitions and backend API interaction strategy.

![System Context](../docs/diagrams/system-overview.svg)

![Frontend Journey Flow](../docs/diagrams/frontend-flow.svg)

![Frontend State Diagram](../docs/diagrams/frontend-state.svg)

Related docs:
- Frontend guide: `README.md`
- Backend workflow: `../backend/WORKFLOW_IMPLEMENTATION.md`
- Docs hub: `../docs/README.md`

## 1. Frontend Design Objectives

- Deliver a visually rich catalog experience for fashion shopping.
- Capture user intent quickly through semantic search + category filters.
- Convert user actions into explicit feedback signals for recommendation quality.
- Keep checkout and tracking interactions direct and understandable.
- Maintain a closed learning loop between UI behavior and backend personalization.

## 2. Component Architecture

- `src/pages/App.jsx`: orchestration root (data fetch, state, API actions).
- `src/components/Header.jsx`: hero section, query input, category selector.
- `src/components/ItemCard.jsx`: product display + action controls.
- `src/styles/app.css`: visual system, layout behavior, responsive rules.

State domains in `App.jsx`:
- catalog state: `categories`, `items`
- personalization state: `recs`
- query state: `query`, `category`
- commerce state: `cart`, `order`
- UX feedback state: `message`

## 3. Session Workflows

## Session A: Boot and Catalog Session

Why:
- Users need immediate inventory context when landing.

How:
- On mount, call:
  - `GET /api/categories`
  - `GET /api/items`
  - `POST /api/recommendations/{user_id}/refresh`
- Render collection and recommendation rail.

Files:
- `src/pages/App.jsx`

## Session B: Search Session

Why:
- Fashion intent queries are often descriptive (fabric/mood/occasion).

How:
- Use controlled input + category dropdown.
- Trigger `GET /api/search` with query/category parameters.
- Replace visible item grid with ranked results.

Files:
- `src/components/Header.jsx`
- `src/pages/App.jsx`

## Session C: Interaction Session

Why:
- Behavioral events feed model training and recommendation updates.

How:
- `Like` action posts `interaction_type=like` and immediately refreshes recs.
- `Add to cart` posts `interaction_type=click` with metadata source.
- Events include duration/metadata to strengthen signal quality.

Files:
- `src/components/ItemCard.jsx`
- `src/pages/App.jsx`

## Session D: Recommendation Feedback Session

Why:
- Users need visible evidence that personalization is adapting.

How:
- Recommendation panel pulls refreshed items from backend.
- UI surfaces score summaries to indicate rank confidence.
- Message banner confirms rec updates after likes.

Files:
- `src/pages/App.jsx`

## Session E: Checkout Session

Why:
- Purchase actions should be short-path and transparent.

How:
- Build order payload from cart contents.
- Call `POST /api/orders`.
- Confirm payment with selected method via `POST /api/orders/{id}/pay`.
- Clear cart and show confirmation banner.

Files:
- `src/pages/App.jsx`

## Session F: Post-Purchase Tracking Session

Why:
- Users expect immediate status visibility after payment.

How:
- Trigger status updates (for demo flow) with `PATCH /api/orders/{id}/status`.
- Fetch/reflect latest order data and tracking states.
- Flush notifications endpoint to complete communication cycle.

Files:
- `src/pages/App.jsx`

## 4. API Coupling Strategy

- Frontend is intentionally thin in business rules.
- Backend remains source of truth for scoring, recommendations, order state, and notifications.
- Frontend submits intent and renders backend-confirmed state.

## 5. UX Reliability Strategy

- Controlled component state avoids ambiguous UI transitions.
- Banner messaging gives immediate feedback for user actions.
- Cart/order flow keeps explicit method buttons for clarity (`visa`, `mastercard`, `qr`).
- Endpoint-centered functions isolate side effects for easier evolution.

## 6. Current Constraints

- Demo user ID is fixed in UI; production should derive user ID from auth session/JWT.
- Single-page orchestration is suitable for MVP; larger systems should split into route modules.
- Error handling can be expanded with retry policies and boundary-level fallbacks.

## 7. Recommended Next Iteration

1. Add auth-aware session context and token lifecycle handling.
2. Introduce route-level architecture (catalog, product detail, cart, orders).
3. Add request hooks with typed API client and standardized error states.
4. Add analytics view to inspect interaction events from UI.
