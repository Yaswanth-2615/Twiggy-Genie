from decimal import Decimal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from backend.app.database import get_db

from backend.app.models import (
    User,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
)

from backend.app.routers.auth import get_current_user

from backend.app.order_schemas import PlaceOrderRequest

from backend.app.services.cart import (
    get_user_cart,
    get_user_profile,
)

from backend.app.services.orders import (
    get_current_utc_time,
    get_confirmation_expiry_time,
    validate_cart_for_checkout,
    requires_high_value_confirmation,
    get_owned_order,
    calculate_order_status,
    build_order_response,
    CANCELLABLE_ORDER_STATUSES,
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Order Management"],
)


@router.post("/preview")
def preview_order(
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Validate the cart and generate a confirmation ID."""

    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    user_profile = get_user_profile(
        database_session,
        authenticated_user.id,
    )

    cart_details = validate_cart_for_checkout(
        database_session,
        authenticated_user.id,
    )

    order_total = Decimal(
        str(cart_details["total"])
    )

    order_confirmation = OrderConfirmation(
        user_id=authenticated_user.id,
        cart_id=user_cart.id,
        cart_version=user_cart.version,
        total=order_total,
        expires_at=get_confirmation_expiry_time(),
        used=False,
    )

    database_session.add(order_confirmation)

    database_session.commit()

    return {
        "confirmation_id": order_confirmation.id,
        "expires_at": (
            order_confirmation.expires_at.isoformat()
        ),
        "cart": cart_details,
        "delivery_address": user_profile.address or user_profile.city,
        "requires_user_confirmation": True,
        "requires_high_value_confirmation": (
            requires_high_value_confirmation(
                order_total
            )
        ),
        "message": (
            "Review your order and explicitly "
            "confirm before placing it."
        ),
    }


@router.post("/place", status_code=201)
def place_order(
    order_request: PlaceOrderRequest,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Place an order only after valid confirmation."""

    if not order_request.user_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Explicit user confirmation is required",
        )

    # Lock the cart before checking the confirmation.
    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    confirmation_query = (
        select(OrderConfirmation)
        .where(
            OrderConfirmation.id
            == order_request.confirmation_id,

            OrderConfirmation.user_id
            == authenticated_user.id,
        )
        .with_for_update()
    )

    order_confirmation = database_session.scalar(
        confirmation_query
    )

    if order_confirmation is None:
        raise HTTPException(
            status_code=404,
            detail="Order confirmation not found",
        )

    if order_confirmation.used:
        raise HTTPException(
            status_code=409,
            detail="Confirmation has already been used",
        )

    if (
        order_confirmation.expires_at
        <= get_current_utc_time()
    ):
        raise HTTPException(
            status_code=400,
            detail="Confirmation expired. Preview again.",
        )

    if order_confirmation.cart_id != user_cart.id:
        raise HTTPException(
            status_code=400,
            detail="Confirmation does not match your cart",
        )

    if order_confirmation.cart_version != user_cart.version:
        raise HTTPException(
            status_code=409,
            detail="Cart has changed. Preview again.",
        )

    # Revalidate dietary safety and restaurant availability.
    cart_details = validate_cart_for_checkout(
        database_session,
        authenticated_user.id,
    )

    current_order_total = Decimal(
        str(cart_details["total"])
    )

    if current_order_total != order_confirmation.total:
        raise HTTPException(
            status_code=409,
            detail="Order price changed. Preview again.",
        )

    # Orders above Rs. 2000 require additional approval.
    if requires_high_value_confirmation(
        current_order_total
    ):
        if not order_request.high_value_order_confirmed:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Orders above Rs. 2000 require "
                    "additional confirmation"
                ),
            )

    user_profile = get_user_profile(
        database_session,
        authenticated_user.id,
    )

    customer_order = Order(
        user_id=authenticated_user.id,
        status="PLACED",
        total=current_order_total,
        address=(
            user_profile.address
            or user_profile.city
        ),
        eta_minutes=(
            cart_details["estimated_delivery_minutes"]
        ),
    )

    database_session.add(customer_order)

    database_session.flush()

    # Preserve purchased dish names and prices.
    for cart_item_details in cart_details["items"]:

        purchased_order_item = OrderItem(
            order_id=customer_order.id,
            dish_id=cart_item_details["dish_id"],
            dish_name=cart_item_details["dish_name"],
            quantity=cart_item_details["quantity"],
            unit_price=Decimal(
                str(cart_item_details["unit_price"])
            ),
        )

        database_session.add(purchased_order_item)

    # Consume the confirmation so it cannot be reused.
    order_confirmation.used = True

    # Clear the cart only after creating the order.
    database_session.execute(
        delete(CartItem).where(
            CartItem.cart_id == user_cart.id
        )
    )

    user_cart.version += 1

    # Save the entire order as one database transaction.
    database_session.commit()

    return build_order_response(
        database_session,
        customer_order,
    )


@router.get("")
def get_order_history(
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Return orders belonging to the current user."""

    order_history_query = (
        select(Order)
        .where(
            Order.user_id == authenticated_user.id
        )
        .order_by(Order.created_at.desc())
    )

    customer_orders = database_session.scalars(
        order_history_query
    ).all()

    order_history = []

    for customer_order in customer_orders:

        order_history.append(
            build_order_response(
                database_session,
                customer_order,
            )
        )

    return {
        "total_orders": len(order_history),
        "orders": order_history,
    }


@router.get("/{order_id}")
def track_order(
    order_id: str,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Track an order using its current simulated status."""

    customer_order = get_owned_order(
        database_session,
        authenticated_user.id,
        order_id,
    )

    return build_order_response(
        database_session,
        customer_order,
    )


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Cancel an order before food preparation begins."""

    customer_order = get_owned_order(
        database_session,
        authenticated_user.id,
        order_id,
        lock_order=True,
    )

    current_order_status = calculate_order_status(
        customer_order
    )

    if current_order_status == "CANCELLED":
        raise HTTPException(
            status_code=409,
            detail="Order is already cancelled",
        )

    if current_order_status not in CANCELLABLE_ORDER_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=(
                "Order cannot be cancelled after "
                "food preparation begins"
            ),
        )

    customer_order.status = "CANCELLED"

    database_session.commit()

    return build_order_response(
        database_session,
        customer_order,
    )
