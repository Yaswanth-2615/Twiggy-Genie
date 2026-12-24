from backend.app.location import restaurant_serves_profile

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select

from backend.app.models import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Profile,
)

from backend.app.services.catalog import (
    is_dish_compatible_with_profile,
    build_dish_response,
)


MAXIMUM_DISH_QUANTITY = 50
HIGH_VALUE_ORDER_THRESHOLD = Decimal("2000.00")


def get_user_cart(
    database_session,
    user_id,
    lock_cart=False,
):
    """Retrieve the authenticated user's shopping cart."""

    cart_query = select(Cart).where(
        Cart.user_id == user_id
    )

    if lock_cart:
        cart_query = cart_query.with_for_update()

    user_cart = database_session.scalar(cart_query)

    if user_cart is None:
        raise HTTPException(
            status_code=404,
            detail="Shopping cart not found",
        )

    return user_cart


def get_user_profile(database_session, user_id):
    """Retrieve the authenticated user's food preferences."""

    user_profile = database_session.get(
        Profile,
        user_id,
    )

    if user_profile is None:
        raise HTTPException(
            status_code=404,
            detail="User profile not found",
        )

    return user_profile


def validate_dish_for_cart(
    database_session,
    dish_id,
    user_profile,
):
    """Validate dish availability and dietary safety."""

    selected_dish = database_session.get(
        Dish,
        dish_id,
    )

    if selected_dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found",
        )

    restaurant = database_session.get(
        Restaurant,
        selected_dish.restaurant_id,
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    if not restaurant_serves_profile(restaurant, user_profile):
        raise HTTPException(
            status_code=400,
            detail="Restaurant is outside your delivery area",
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed",
        )

    if not is_dish_compatible_with_profile(
        selected_dish,
        user_profile,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Dish conflicts with your dietary "
                "preferences or food allergies"
            ),
        )

    return selected_dish, restaurant


def get_cart_item(
    database_session,
    cart_id,
    dish_id,
):
    """Find a dish inside a specific shopping cart."""

    cart_item_query = select(CartItem).where(
        CartItem.cart_id == cart_id,
        CartItem.dish_id == dish_id,
    )

    return database_session.scalar(cart_item_query)


def build_cart_response(database_session, user_id):
    """Calculate cart totals and identify safety issues."""

    user_cart = get_user_cart(
        database_session,
        user_id,
    )

    user_profile = get_user_profile(
        database_session,
        user_id,
    )

    cart_items_query = (
        select(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(
            Restaurant,
            Dish.restaurant_id == Restaurant.id,
        )
        .where(CartItem.cart_id == user_cart.id)
    )

    cart_records = database_session.execute(
        cart_items_query
    ).all()

    cart_item_details = []
    cart_validation_errors = []

    cart_subtotal = Decimal("0.00")
    total_item_quantity = 0
    estimated_delivery_minutes = 0

    for cart_item, dish, restaurant in cart_records:

        dish_details = build_dish_response(
            dish,
            restaurant,
            user_profile,
        )

        unit_price = Decimal(str(dish.price))

        item_total = unit_price * cart_item.quantity

        cart_subtotal += item_total

        total_item_quantity += cart_item.quantity

        estimated_delivery_minutes = max(
            estimated_delivery_minutes,
            dish_details["eta_minutes"],
        )

        if not restaurant.is_open:
            cart_validation_errors.append(
                f"{restaurant.name} is currently closed"
            )

        if not restaurant_serves_profile(restaurant, user_profile):
            cart_validation_errors.append(
                f"{dish.name} is outside your delivery area"
            )

        if not is_dish_compatible_with_profile(
            dish,
            user_profile,
        ):
            cart_validation_errors.append(
                f"{dish.name} conflicts with your "
                "dietary preferences or allergies"
            )

        cart_item_details.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "quantity": cart_item.quantity,
            "unit_price": float(unit_price),
            "item_total": float(item_total),
            "dietary_type": dish.veg_type,
            "allergens": dish.allergens,
            "estimated_delivery_minutes": (
                dish_details["eta_minutes"]
            ),
        })

    # No additional charges are simulated yet.
    delivery_fee = Decimal("0.00")
    platform_fee = Decimal("0.00")

    cart_total = (
        cart_subtotal
        + delivery_fee
        + platform_fee
    )

    return {
        "cart_id": user_cart.id,
        "cart_version": user_cart.version,
        "items": cart_item_details,
        "total_item_quantity": total_item_quantity,
        "subtotal": float(cart_subtotal),
        "delivery_fee": float(delivery_fee),
        "platform_fee": float(platform_fee),
        "total": float(cart_total),
        "currency": "INR",
        "default_budget": user_profile.budget,
        "exceeds_default_budget": (
            cart_total > user_profile.budget
        ),
        "requires_extra_confirmation": (
            cart_total > HIGH_VALUE_ORDER_THRESHOLD
        ),
        "estimated_delivery_minutes": (
            estimated_delivery_minutes
        ),
        "is_checkout_allowed": (
            bool(cart_item_details)
            and not cart_validation_errors
        ),
        "validation_errors": cart_validation_errors,
    }
