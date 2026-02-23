import json

import httpx

from app.core.config import settings


class LLMService:
    async def judge_match(self, query: str, item_blob: str) -> float:
        # Keep search functional even without external LLM connectivity.
        if not settings.llm_api_url:
            return self._heuristic_match(query, item_blob)

        payload = {
            "model": settings.llm_model,
            "input": [
                {
                    "role": "system",
                    "content": "Return ONLY a JSON with key score from 0 to 1.",
                },
                {
                    "role": "user",
                    "content": f"Query: {query}\\nItem: {item_blob}",
                },
            ],
        }

        headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(settings.llm_api_url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        text = json.dumps(data)
        return self._parse_score(text)

    async def should_send_email(self, event_context: str, user_profile: str) -> bool:
        # Conservative default policy when no LLM policy endpoint is configured.
        if not settings.llm_api_url:
            return event_context in {"order_created", "order_status_changed", "weekly_recommendation"}
        payload = {
            "model": settings.llm_model,
            "input": [
                {"role": "system", "content": "Return YES or NO only."},
                {"role": "user", "content": f"Event: {event_context}. User: {user_profile}"},
            ],
        }
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(settings.llm_api_url, json=payload, headers=headers)
            resp.raise_for_status()
            txt = json.dumps(resp.json()).lower()
        return "yes" in txt

    def _heuristic_match(self, query: str, item_blob: str) -> float:
        q_tokens = set(query.lower().split())
        i_tokens = set(item_blob.lower().split())
        if not q_tokens:
            return 0.0
        overlap = len(q_tokens.intersection(i_tokens))
        return min(1.0, overlap / max(1, len(q_tokens)))

    def _parse_score(self, text: str) -> float:
        # LLM providers can vary response shape; extract the first valid 0..1 float.
        for token in text.replace("{", " ").replace("}", " ").replace('"', " ").split():
            try:
                val = float(token)
                if 0 <= val <= 1:
                    return val
            except ValueError:
                continue
        return 0.0


llm_service = LLMService()
