from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.entities import Category, Item
from app.services.llm_service import llm_service


async def search_items(db: Session, query: str, category: Optional[str] = None, limit: int = 24):
    stmt = select(Item, Category).join(Category, Item.category_id == Category.id)
    if category:
        stmt = stmt.where(Category.name.ilike(f"%{category}%"))

    like = f"%{query}%"
    # SQL filter narrows to likely candidates before LLM scoring to control latency/cost.
    stmt = stmt.where(
        or_(
            Item.name.ilike(like),
            Item.description.ilike(like),
            Item.sizes_csv.ilike(like),
            Item.lengths_csv.ilike(like),
            Item.material.ilike(like),
            Item.color.ilike(like),
            Category.name.ilike(like),
        )
    ).limit(limit * 3)

    rows = db.execute(stmt).all()
    scored = []
    for item, cat in rows:
        blob = f"{item.name} {item.description} {item.sizes_csv} {item.lengths_csv} {item.material} {item.color} {cat.name}"
        score = await llm_service.judge_match(query, blob)
        scored.append((score, item, cat.name))

    # Return only top-k after semantic ranking.
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "sizes": item.sizes_csv.split(",") if item.sizes_csv else [],
            "lengths": item.lengths_csv.split(",") if item.lengths_csv else [],
            "price": item.price,
            "color": item.color,
            "material": item.material,
            "category": cat_name,
            "picture_url": item.picture_url,
            "model": {
                "name": item.model_name,
                "height_cm": item.model_height_cm,
                "size_worn": item.model_size_worn,
            },
            "match_score": score,
        }
        for score, item, cat_name in scored[:limit]
    ]
