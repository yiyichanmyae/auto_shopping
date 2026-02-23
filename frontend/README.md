# Frontend System README

React storefront for Auto Shopping. This client surfaces discovery, personalization, and checkout workflows on top of backend APIs.

![Frontend Flow](../docs/diagrams/frontend-flow.svg)

Related docs:
- Root overview: `../README.md`
- Docs hub: `../docs/README.md`
- Backend guide: `../backend/README.md`
- Frontend workflow deep dive: `WORKFLOW_IMPLEMENTATION.md`

## 1. Purpose

Frontend is the user interaction layer that:
- renders a high-polish clothing catalog UI
- provides semantic search + category filtering
- captures user behavior signals (likes/clicks)
- visualizes personalized recommendations
- executes checkout and order status actions
- presents feedback banners from system events

## 2. Tech Stack

- React
- Vite
- Plain CSS (custom visual system in `src/styles/app.css`)

## 3. Key Files

```text
frontend/
├── README.md
├── index.html
├── package.json
├── vite.config.js
└── src/
    ├── components/
    │   ├── Header.jsx
    │   └── ItemCard.jsx
    ├── pages/
    │   └── App.jsx
    ├── styles/
    │   └── app.css
    └── main.jsx
```

- `src/pages/App.jsx`: primary orchestration for data load, interactions, cart, order actions
- `src/components/Header.jsx`: hero, search, and category control
- `src/components/ItemCard.jsx`: reusable item display card
- `src/styles/app.css`: visual language and responsive layout
- `index.html`: web entry and typography imports

## 4. Runtime Data Flow

1. On load, frontend requests categories and item catalog.
2. Search input triggers LLM-assisted backend search endpoint.
3. Like/add-to-cart actions post interaction records.
4. Recommendation panel can refresh from backend personalization service.
5. Checkout creates order, confirms payment method, and resets cart.
6. Tracking updates are sent to backend and reflected in UI banners.

## 5. API Endpoints Consumed

- `GET /api/categories`
- `GET /api/items`
- `GET /api/search`
- `POST /api/interactions`
- `POST /api/recommendations/{user_id}/refresh`
- `POST /api/orders`
- `POST /api/orders/{order_id}/pay`
- `PATCH /api/orders/{order_id}/status`
- `POST /api/notifications/flush`

## 6. Configuration

`frontend/.env`:
- `VITE_API_BASE=http://localhost:8000/api`

If unset, the app falls back to `http://localhost:8000/api` in code.

## 7. Setup and Run

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## 8. UX and System Intent

The UI is intentionally structured around continuous learning:
- search improves discovery relevance
- interaction logging feeds recommendation quality
- recommendation refresh exposes evolving personalization
- checkout + tracking closes the loop and triggers notifications

The frontend is not only a display layer; it is the primary source of behavioral events that power recommendation training.

## 9. Production Notes

- Replace hardcoded demo user assumptions with authenticated user session state.
- Add client-side error boundaries + request retry strategy.
- Introduce route-based architecture when scaling beyond single-page MVP flow.

## 10. Workflow Document

- Detailed frontend session implementation: `WORKFLOW_IMPLEMENTATION.md`
