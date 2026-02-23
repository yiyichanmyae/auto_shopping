from collections import defaultdict

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.entities import InteractionType, Item, Recommendation, User, UserInteraction
from app.services.email_service import queue_email_if_needed
from app.services.llm_service import llm_service
from app.services.ncf_service import NCFUnavailableError, ncf_runtime

INTERACTION_WEIGHTS = {
    InteractionType.VIEW: 1.0,
    InteractionType.CLICK: 2.0,
    InteractionType.LIKE: 4.0,
    InteractionType.PURCHASE: 7.0,
}


async def generate_recommendations(db: Session, user_id: int, top_k: int = 10):
    interactions = db.scalars(select(UserInteraction)).all()

    user_item_scores = defaultdict(lambda: defaultdict(float))
    item_popularity = defaultdict(float)

    for it in interactions:
        if not it.item_id:
            continue
        weight = INTERACTION_WEIGHTS.get(it.interaction_type, 0.5)
        weight += min(2.0, it.duration_seconds / 120)
        user_item_scores[it.user_id][it.item_id] += weight
        item_popularity[it.item_id] += weight

    target = user_item_scores.get(user_id, {})
    candidates = db.scalars(select(Item)).all()
    max_pop = max(item_popularity.values()) if item_popularity else 1.0

    candidate_ids = [item.id for item in candidates if item.id not in target]
    try:
        ncf_scores = ncf_runtime.predict_for_user(user_id, candidate_ids)
    except NCFUnavailableError:
        ncf_scores = {}
    has_ncf = bool(ncf_scores)

    scored = []
    for item in candidates:
        if item.id in target:
            continue

        collaborative_score = item_popularity[item.id] / max_pop if max_pop else 0.0
        profile_text = " ".join(str(k) for k in target.keys())
        item_text = f"{item.name} {item.description} {item.color} {item.material}"
        llm_score = await llm_service.judge_match(profile_text, item_text)
        ncf_score = ncf_scores.get(item.id, 0.0)

        # Prefer NCF when available, but keep collaborative and LLM components for robustness.
        if has_ncf:
            total = 0.45 * collaborative_score + 0.25 * llm_score + 0.30 * ncf_score
            reason = f"Hybrid score (collab={collaborative_score:.2f}, llm={llm_score:.2f}, ncf={ncf_score:.2f})"
        else:
            total = 0.70 * collaborative_score + 0.30 * llm_score
            reason = f"Hybrid score (collab={collaborative_score:.2f}, llm={llm_score:.2f})"

        scored.append((total, item.id, reason))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    db.query(Recommendation).filter(Recommendation.user_id == user_id).delete()
    for score, item_id, reason in top:
        db.add(Recommendation(user_id=user_id, item_id=item_id, score=score, reason=reason))
    db.commit()

    recs = db.execute(
        select(Recommendation, Item)
        .join(Item, Item.id == Recommendation.item_id)
        .where(Recommendation.user_id == user_id)
        .order_by(desc(Recommendation.score))
    ).all()

    return [
        {
            "item_id": item.id,
            "item_name": item.name,
            "picture_url": item.picture_url,
            "price": item.price,
            "score": rec.score,
            "reason": rec.reason,
        }
        for rec, item in recs
    ]


async def refresh_recommendations_for_all_users(db: Session, top_k: int = 10, queue_email: bool = True):
    users = db.scalars(select(User).where(User.is_active == True)).all()  # noqa: E712
    summary = []

    for user in users:
        recs = await generate_recommendations(db, user_id=user.id, top_k=top_k)
        summary.append({"user_id": user.id, "recommendations": len(recs)})

        if queue_email:
            await queue_email_if_needed(
                db,
                user_id=user.id,
                subject="New personalized recommendations are ready",
                body="Your style feed has just been refreshed based on your latest interactions.",
                trigger_context="scheduled_recommendation",
            )

    return summary
