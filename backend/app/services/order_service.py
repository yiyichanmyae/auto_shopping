from datetime import datetime
import uuid

from sqlalchemy.orm import Session

from app.models.entities import (
    Order,
    OrderLine,
    OrderStatus,
    OrderTrackingEvent,
    Payment,
    PaymentMethod,
    PaymentStatus,
)


def create_order(db: Session, user_id: int, shipping_address: str, lines: list[dict]):
    # Total is server-calculated to avoid trusting client-side cart math.
    total = sum(float(line["unit_price"]) * int(line["quantity"]) for line in lines)
    order = Order(user_id=user_id, shipping_address=shipping_address, total_amount=total)
    db.add(order)
    db.flush()

    for line in lines:
        db.add(
            OrderLine(
                order_id=order.id,
                item_id=line["item_id"],
                quantity=line["quantity"],
                unit_price=line["unit_price"],
            )
        )

    # Tracking log is append-only and acts as order status audit history.
    db.add(OrderTrackingEvent(order_id=order.id, status=OrderStatus.CREATED, note="Order created"))
    db.commit()
    db.refresh(order)
    return order


def confirm_payment(db: Session, order_id: int, method: PaymentMethod):
    order = db.get(Order, order_id)
    if not order:
        return None

    payment = Payment(
        order_id=order_id,
        payment_method=method,
        payment_status=PaymentStatus.CONFIRMED,
        amount=order.total_amount,
        transaction_ref=f"txn_{uuid.uuid4().hex[:12]}",
        paid_at=datetime.utcnow(),
    )
    db.add(payment)
    # Payment confirmation is what advances order status in this MVP.
    order.order_status = OrderStatus.CONFIRMED
    db.add(OrderTrackingEvent(order_id=order.id, status=OrderStatus.CONFIRMED, note=f"Payment via {method.value}"))
    db.commit()
    db.refresh(order)
    return order


def update_order_status(db: Session, order_id: int, status: OrderStatus, note: str):
    order = db.get(Order, order_id)
    if not order:
        return None

    order.order_status = status
    # Every status mutation is written as a new tracking event for timeline rendering.
    db.add(OrderTrackingEvent(order_id=order.id, status=status, note=note))
    db.commit()
    db.refresh(order)
    return order
