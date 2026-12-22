from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User, CartItem, Dish

from backend.app.routers.auth import get_current_user

from backend.app.cart_schemas import (
    AddCartItemRequest,
    UpdateCartItemRequest,
)

from backend.app.services.cart import (
    MAXIMUM_DISH_QUANTITY,
    get_user_cart,
    get_user_profile,
    get_cart_item,
    validate_dish_for_cart,
    build_cart_response,
)


router = APIRouter(
    prefix="/api/cart",
    tags=["Shopping Cart"],
)


@router.get("")
def view_cart(
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """View the authenticated user's shopping cart."""

    return build_cart_response(
        database_session,
        authenticated_user.id,
    )


@router.post("/items", status_code=201)
def add_item_to_cart(
    cart_item_request: AddCartItemRequest,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Add a safe and available dish to the shopping cart."""

    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    if (
        cart_item_request.expected_cart_version is not None
        and user_cart.version != cart_item_request.expected_cart_version
    ):
        raise HTTPException(
            status_code=409,
            detail="Cart changed since validation. Refresh and validate again.",
        )


    user_profile = get_user_profile(
        database_session,
        authenticated_user.id,
    )

    selected_dish, restaurant = validate_dish_for_cart(
        database_session,
        cart_item_request.dish_id,
        user_profile,
    )

    # Keep one restaurant per shopping cart.
    existing_restaurant_ids = database_session.scalars(
        select(Dish.restaurant_id)
        .join(
            CartItem,
            CartItem.dish_id == Dish.id,
        )
        .where(CartItem.cart_id == user_cart.id)
        .distinct()
    ).all()

    if any(
        restaurant_id != restaurant.id
        for restaurant_id in existing_restaurant_ids
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Your cart contains dishes from another "
                "restaurant. Clear the cart before switching."
            ),
        )

    existing_cart_item = get_cart_item(
        database_session,
        user_cart.id,
        selected_dish.id,
    )

    if existing_cart_item is not None:

        updated_quantity = (
            existing_cart_item.quantity
            + cart_item_request.quantity
        )

        if updated_quantity > MAXIMUM_DISH_QUANTITY:
            raise HTTPException(
                status_code=400,
                detail="Maximum dish quantity exceeded",
            )

        existing_cart_item.quantity = updated_quantity

    else:
        new_cart_item = CartItem(
            cart_id=user_cart.id,
            dish_id=selected_dish.id,
            quantity=cart_item_request.quantity,
        )

        database_session.add(new_cart_item)

    # Invalidate previous order confirmations.
    user_cart.version += 1

    database_session.commit()

    return build_cart_response(
        database_session,
        authenticated_user.id,
    )


@router.put("/items/{dish_id}")
def update_cart_item_quantity(
    dish_id: str,
    cart_item_request: UpdateCartItemRequest,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Update the quantity of an existing cart item."""

    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    if (
        cart_item_request.expected_cart_version is not None
        and user_cart.version != cart_item_request.expected_cart_version
    ):
        raise HTTPException(
            status_code=409,
            detail="Cart changed since validation. Refresh and validate again.",
        )


    existing_cart_item = get_cart_item(
        database_session,
        user_cart.id,
        dish_id,
    )

    if existing_cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart",
        )

    # Allow users to reduce an incompatible item's quantity.
    # Increasing quantity requires another safety check.
    if cart_item_request.quantity > existing_cart_item.quantity:

        user_profile = get_user_profile(
            database_session,
            authenticated_user.id,
        )

        validate_dish_for_cart(
            database_session,
            dish_id,
            user_profile,
        )

    existing_cart_item.quantity = cart_item_request.quantity

    user_cart.version += 1

    database_session.commit()

    return build_cart_response(
        database_session,
        authenticated_user.id,
    )


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Remove a dish from the user's shopping cart."""

    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    existing_cart_item = get_cart_item(
        database_session,
        user_cart.id,
        dish_id,
    )

    if existing_cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart",
        )

    database_session.delete(existing_cart_item)

    user_cart.version += 1

    database_session.commit()

    return build_cart_response(
        database_session,
        authenticated_user.id,
    )


@router.delete("")
def clear_cart(
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Remove every item from the user's shopping cart."""

    user_cart = get_user_cart(
        database_session,
        authenticated_user.id,
        lock_cart=True,
    )

    delete_cart_items_query = delete(CartItem).where(
        CartItem.cart_id == user_cart.id
    )

    database_session.execute(delete_cart_items_query)

    user_cart.version += 1

    database_session.commit()

    return build_cart_response(
        database_session,
        authenticated_user.id,
    )
