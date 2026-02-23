from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.entities import (
    Category,
    InteractionType,
    Item,
    Order,
    OrderStatus,
    PaymentMethod,
    Recommendation,
    User,
    UserInteraction,
)
from app.services.email_service import flush_email_queue, queue_email_if_needed
from app.services.jobs_service import run_job_now, scheduler_status
from app.services.ncf_service import NCFUnavailableError, ncf_model_info, train_ncf_model
from app.services.order_service import confirm_payment, create_order, update_order_status
from app.services.recommendation_service import generate_recommendations
from app.services.search_service import search_items

router = APIRouter()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class InteractionRequest(BaseModel):
    user_id: int
    item_id: Optional[int] = None
    interaction_type: InteractionType
    duration_seconds: int = 0
    metadata_json: str = "{}"


class OrderLineIn(BaseModel):
    item_id: int
    quantity: int = 1
    unit_price: float


class CreateOrderRequest(BaseModel):
    user_id: int
    shipping_address: str
    lines: list[OrderLineIn]


class PaymentRequest(BaseModel):
    payment_method: PaymentMethod


class UpdateStatusRequest(BaseModel):
    status: OrderStatus
    note: str = ""


class RunJobRequest(BaseModel):
    job_name: Literal["train_ncf", "refresh_recommendations", "flush_notifications"]


class TrainNCFRequest(BaseModel):
    epochs: Optional[int] = None
    batch_size: Optional[int] = None
    negative_ratio: Optional[int] = None


@router.post("/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(User.email == req.email))
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")
    user = User(email=req.email, password_hash=hash_password(req.password), full_name=req.full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email}


@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == req.email))
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(str(user.id))
    return {"access_token": token, "token_type": "bearer", "user_id": user.id}


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    cats = db.scalars(select(Category).order_by(Category.name.asc())).all()
    return [{"id": c.id, "name": c.name, "description": c.description} for c in cats]


@router.get("/items")
def list_items(category: Optional[str] = None, limit: int = 24, db: Session = Depends(get_db)):
    stmt = select(Item, Category).join(Category, Category.id == Item.category_id)
    if category:
        stmt = stmt.where(Category.name.ilike(f"%{category}%"))
    rows = db.execute(stmt.limit(limit)).all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "sizes": item.sizes_csv.split(",") if item.sizes_csv else [],
            "lengths": item.lengths_csv.split(",") if item.lengths_csv else [],
            "price": item.price,
            "category": cat.name,
            "picture_url": item.picture_url,
            "model": {
                "name": item.model_name,
                "height_cm": item.model_height_cm,
                "size_worn": item.model_size_worn,
            },
        }
        for item, cat in rows
    ]


@router.get("/search")
async def search(query: str, category: Optional[str] = None, limit: int = 24, db: Session = Depends(get_db)):
    return await search_items(db, query=query, category=category, limit=limit)


@router.post("/interactions")
def track_interaction(req: InteractionRequest, db: Session = Depends(get_db)):
    interaction = UserInteraction(
        user_id=req.user_id,
        item_id=req.item_id,
        interaction_type=req.interaction_type,
        duration_seconds=req.duration_seconds,
        metadata_json=req.metadata_json,
        happened_at=datetime.utcnow(),
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return {"id": interaction.id}


@router.post("/recommendations/{user_id}/refresh")
async def refresh_recommendations(user_id: int, db: Session = Depends(get_db)):
    recs = await generate_recommendations(db, user_id=user_id)
    await queue_email_if_needed(
        db,
        user_id=user_id,
        subject="Your personalized style recommendations",
        body="We generated new picks for you in skirts, blouses, dresses, lingerie, and jackets.",
        trigger_context="weekly_recommendation",
    )
    return recs


@router.get("/recommendations/{user_id}")
def list_recommendations(user_id: int, db: Session = Depends(get_db)):
    rows = db.execute(
        select(Recommendation, Item)
        .join(Item, Recommendation.item_id == Item.id)
        .where(Recommendation.user_id == user_id)
        .order_by(desc(Recommendation.score))
    ).all()
    return [
        {
            "item_id": item.id,
            "item_name": item.name,
            "picture_url": item.picture_url,
            "score": rec.score,
            "reason": rec.reason,
            "price": item.price,
        }
        for rec, item in rows
    ]


@router.post("/orders")
async def create_order_endpoint(req: CreateOrderRequest, db: Session = Depends(get_db)):
    order = create_order(db, req.user_id, req.shipping_address, [line.model_dump() for line in req.lines])
    await queue_email_if_needed(
        db,
        user_id=req.user_id,
        subject=f"Order #{order.id} created",
        body=f"Your order was created with total ${order.total_amount:.2f}.",
        trigger_context="order_created",
    )
    return {"order_id": order.id, "status": order.order_status, "total_amount": order.total_amount}


@router.post("/orders/{order_id}/pay")
async def pay_order(order_id: int, req: PaymentRequest, db: Session = Depends(get_db)):
    order = confirm_payment(db, order_id=order_id, method=req.payment_method)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    await queue_email_if_needed(
        db,
        user_id=order.user_id,
        subject=f"Payment confirmed for Order #{order.id}",
        body=f"Payment received. Status is now {order.order_status.value}.",
        trigger_context="order_status_changed",
    )
    return {"order_id": order.id, "status": order.order_status}


@router.patch("/orders/{order_id}/status")
async def patch_status(order_id: int, req: UpdateStatusRequest, db: Session = Depends(get_db)):
    order = update_order_status(db, order_id=order_id, status=req.status, note=req.note)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    await queue_email_if_needed(
        db,
        user_id=order.user_id,
        subject=f"Order #{order.id} update: {order.order_status.value}",
        body=f"Tracking update: {req.note or order.order_status.value}",
        trigger_context="order_status_changed",
    )
    return {"order_id": order.id, "status": order.order_status}


@router.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return {
        "id": order.id,
        "user_id": order.user_id,
        "status": order.order_status,
        "shipping_address": order.shipping_address,
        "total_amount": order.total_amount,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "tracking_events": [
            {"status": e.status, "note": e.note, "created_at": e.created_at}
            for e in order.tracking_events
        ],
        "lines": [
            {
                "item_id": l.item_id,
                "quantity": l.quantity,
                "unit_price": l.unit_price,
            }
            for l in order.lines
        ],
    }


@router.post("/notifications/flush")
def flush_notifications(db: Session = Depends(get_db)):
    return flush_email_queue(db)


@router.post("/admin/ncf/train")
def train_ncf(req: TrainNCFRequest, db: Session = Depends(get_db)):
    try:
        return train_ncf_model(
            db,
            epochs=req.epochs,
            batch_size=req.batch_size,
            negative_ratio=req.negative_ratio,
        )
    except NCFUnavailableError as exc:
        # Explicit service-unavailable response helps operators diagnose missing ML runtime.
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/admin/ncf/info")
def get_ncf_info():
    return ncf_model_info()


@router.get("/admin/scheduler")
def get_scheduler_status():
    return scheduler_status()


@router.post("/admin/scheduler/run")
async def run_scheduler_job(req: RunJobRequest):
    # Manual trigger endpoint is useful for operational recovery and smoke testing.
    return await run_job_now(req.job_name)
