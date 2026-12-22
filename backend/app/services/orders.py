
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select

from backend.app.models import (
    Order,
    OrderItem,
)

from backend.app.services.cart import (
    build_cart_response,
    HIGH_VALUE_ORDER_THRESHOLD,
)


CONFIRMATION_VALIDITY_MINUTES = 5

ORDER_ACCEPTANCE_SECONDS = 30
ORDER_PREPARATION_SECONDS = 60
ORDER_DISPATCH_SECONDS = 120
ORDER_DELIVERY_SECONDS = 180

CANCELLABLE_ORDER_STATUSES = {
    "PLACED",
    "ACCEPTED",
}


def get_current_utc_time():
    """Return the current timezone-aware UTC time."""

    return datetime.now(timezone.utc)


def get_confirmation_expiry_time():
    """Calculate when an order confirmation expires."""

    return get_current_utc_time() + timedelta(
        minutes=CONFIRMATION_VALIDITY_MINUTES
    )


def validate_cart_for_checkout(
    database_session,
    user_id,
):
    """Check whether the current cart can be ordered."""

    cart_details = build_cart_response(
        database_session,
        user_id,
    )

    if not cart_details["items"]:
        raise HTTPException(
            status_code=400,
            detail="Your shopping cart is empty",
        )

    if not cart_details["is_checkout_allowed"]:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Cart validation failed",
                "validation_errors": (
                    cart_details["validation_errors"]
                ),
            },
        )

    return cart_details


def requires_high_value_confirmation(order_total):
    """Identify orders requiring additional approval."""

    return (
        Decimal(str(order_total))
        > HIGH_VALUE_ORDER_THRESHOLD
    )


def get_owned_order(
    database_session,
    user_id,
    order_id,
    lock_order=False,
):
    """Retrieve an order belonging to the current user."""

    order_query = select(Order).where(
        Order.id == order_id,
        Order.user_id == user_id,
    )

    if lock_order:
        order_query = order_query.with_for_update()

    customer_order = database_session.scalar(
        order_query
    )

    if customer_order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    return customer_order


def calculate_order_status(customer_order):
    """Calculate the simulated delivery status."""

    if customer_order.status in {
        "CANCELLED",
        "DELIVERED",
    }:
        return customer_order.status

    elapsed_seconds = (
        get_current_utc_time()
        - customer_order.created_at
    ).total_seconds()

    if elapsed_seconds >= ORDER_DELIVERY_SECONDS:
        return "DELIVERED"

    if elapsed_seconds >= ORDER_DISPATCH_SECONDS:
        return "OUT_FOR_DELIVERY"

    if elapsed_seconds >= ORDER_PREPARATION_SECONDS:
        return "PREPARING"

    if elapsed_seconds >= ORDER_ACCEPTANCE_SECONDS:
        return "ACCEPTED"

    return "PLACED"


def build_order_response(
    database_session,
    customer_order,
):
    """Return order details and purchased items."""

    order_items_query = select(OrderItem).where(
        OrderItem.order_id == customer_order.id
    )

    purchased_order_items = database_session.scalars(
        order_items_query
    ).all()

    order_item_details = []

    for purchased_item in purchased_order_items:

        item_total = (
            purchased_item.unit_price
            * purchased_item.quantity
        )

        order_item_details.append({
            "dish_id": purchased_item.dish_id,
            "dish_name": purchased_item.dish_name,
            "quantity": purchased_item.quantity,
            "unit_price": float(
                purchased_item.unit_price
            ),
            "item_total": float(item_total),
        })

    current_order_status = calculate_order_status(
        customer_order
    )

    return {
        "order_id": customer_order.id,
        "status": current_order_status,
        "items": order_item_details,
        "total": float(customer_order.total),
        "currency": "INR",
        "delivery_address": customer_order.address,
        "estimated_delivery_minutes": (
            customer_order.eta_minutes
        ),
        "created_at": (
            customer_order.created_at.isoformat()
        ),
        "can_cancel": (
            current_order_status
            in CANCELLABLE_ORDER_STATUSES
        ),
    }
