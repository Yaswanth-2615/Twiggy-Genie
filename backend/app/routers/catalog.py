import re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.location import restaurant_serves_profile
from backend.app.services.search_intelligence import normalize_search_query

from backend.app.models import (
    User,
    Profile,
    Restaurant,
    Dish,
    Order, OrderItem,
)

from backend.app.routers.auth import get_current_user

from backend.app.services.catalog import (
    is_dish_compatible_with_profile,
    build_dish_response,
)


router = APIRouter(
    prefix="/api",
    tags=["Restaurants and Menus"],
)


@router.get("/restaurants")
def search_restaurants(
    search_query: str | None = None,
    cuisine: str | None = None,

    minimum_restaurant_rating: float = Query(
        default=0,
        ge=0,
        le=5,
    ),

    maximum_dish_price: float | None = Query(
        default=None,
        gt=0,
    ),

    maximum_delivery_minutes: int | None = Query(
        default=None,
        gt=0,
    ),

    minimum_spice_level: int | None = Query(
        default=None,
        ge=0,
        le=5,
    ),

    maximum_results: int = Query(
        default=20,
        ge=1,
        le=100,
    ),

    vegetarian_only: bool = False,
    dish_name_only: bool = False,
    include_all_dishes: bool = False,
    authenticated_user: User = Depends(get_current_user),

    database_session: Session = Depends(get_db),
):
    """Search restaurants based on user preferences and filters."""

    user_profile = database_session.get(
        Profile,
        authenticated_user.id,
    )

    if user_profile is None:
        raise HTTPException(
            status_code=404,
            detail="User profile not found",
        )

    search_query, minimum_spice_level = normalize_search_query(
        search_query, minimum_spice_level
    )

    # Accept legacy/manual filter labels as structured filters too.
    if search_query in {"vegetarian", "vegeterian", "vegetarian meals", "vegeterian meals", "veg meals", "veg"}:
        vegetarian_only = True
        search_query = None
    price_match = re.fullmatch(r"(?:food\s+)?under\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)", search_query or "")
    if price_match:
        # Under is exclusive; explicit API maximum remains inclusive.
        under_price = float(price_match.group(1))
        search_query = None
    else:
        under_price = None

    # Search open restaurants in the user's city.
    restaurant_query = select(Restaurant).where(
        Restaurant.city == user_profile.city,
        Restaurant.is_open.is_(True),
        Restaurant.rating >= minimum_restaurant_rating,
    )

    # Apply the cuisine filter when provided.
    if cuisine:
        restaurant_query = restaurant_query.where(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    available_restaurants = database_session.scalars(
        restaurant_query
    ).all()

    matching_restaurants = []
    excluded_by_distance = 0
    eligible_restaurants = 0

    for restaurant in available_restaurants:
        if not restaurant_serves_profile(restaurant, user_profile):
            excluded_by_distance += 1
            continue
        eligible_restaurants += 1

        restaurant_dishes = database_session.scalars(
            select(Dish).where(
                Dish.restaurant_id == restaurant.id
            )
        ).all()

        matching_dishes = []

        for dish in restaurant_dishes:

            # Enforce dietary and allergy restrictions.
            if not is_dish_compatible_with_profile(
                dish,
                user_profile,
            ):
                continue

            if vegetarian_only and dish.veg_type.lower() != "veg":
                continue

            # Match the user's search keywords.
            if search_query:
                searchable_text = (
                    f"{restaurant.name} "
                    f"{restaurant.cuisine} "
                    f"{dish.name}"
                ).lower()

                if dish_name_only:
                    searchable_text = dish.name.casefold()
                if search_query.casefold() not in searchable_text:
                    continue

            dish_details = build_dish_response(
                dish,
                restaurant,
                user_profile,
            )

            if under_price is not None and dish_details["price"] >= under_price:
                continue

            # Apply maximum price filter.
            if maximum_dish_price is not None:
                if dish_details["price"] > maximum_dish_price:
                    continue

            # Apply maximum delivery time filter.
            if maximum_delivery_minutes is not None:
                if (
                    dish_details["eta_minutes"]
                    > maximum_delivery_minutes
                ):
                    continue

            # Apply minimum spice level filter.
            if minimum_spice_level is not None:
                if (
                    dish_details["spice_level"]
                    < minimum_spice_level
                ):
                    continue

            matching_dishes.append(dish_details)

        # Skip restaurants without compatible dishes.
        if not matching_dishes:
            continue

        # Prioritize faster delivery and higher dish ratings.
        matching_dishes.sort(
            key=lambda dish_details: (
                dish_details["eta_minutes"],
                -dish_details["rating"],
            )
        )

        fastest_delivery_minutes = min(
            dish_details["eta_minutes"]
            for dish_details in matching_dishes
        )

        restaurant_details = {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": restaurant.description,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,

            "distance_km": matching_dishes[0]["distance_km"],

            "eta_minutes": fastest_delivery_minutes,

            "matching_dish_count": len(matching_dishes),

            "matching_dishes": matching_dishes if include_all_dishes else matching_dishes[:5],
        }

        matching_restaurants.append(restaurant_details)

    # Prioritize highly rated restaurants and faster delivery.
    matching_restaurants.sort(
        key=lambda restaurant_details: (
            -restaurant_details["rating"],
            restaurant_details["eta_minutes"],
        )
    )

    return {
        "city": user_profile.city,
        "diet": user_profile.diet,
        "allergens": user_profile.allergens,
        "total": len(matching_restaurants),
        "eligible_restaurants": eligible_restaurants,
        "excluded_by_distance": excluded_by_distance,
        "delivery_radius_km": None,
        "delivery_mode": "city_wide_simulated",
        "restaurants": matching_restaurants[:maximum_results],
    }


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    """Retrieve a restaurant menu compatible with the user."""

    user_profile = database_session.get(
        Profile,
        authenticated_user.id,
    )

    if user_profile is None:
        raise HTTPException(
            status_code=404,
            detail="User profile not found",
        )

    restaurant = database_session.get(
        Restaurant,
        restaurant_id,
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    if not restaurant_serves_profile(restaurant, user_profile):
        raise HTTPException(
            status_code=404,
            detail="Restaurant not available at your selected location",
        )

    restaurant_dishes = database_session.scalars(
        select(Dish).where(
            Dish.restaurant_id == restaurant_id
        )
    ).all()

    compatible_menu_items = []

    for dish in restaurant_dishes:

        if is_dish_compatible_with_profile(
            dish,
            user_profile,
        ):
            dish_details = build_dish_response(
                dish,
                restaurant,
                user_profile,
            )

            compatible_menu_items.append(dish_details)

    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "cuisine": restaurant.cuisine,
        "is_open": restaurant.is_open,
        "rating": restaurant.rating,
        "total_dishes": len(compatible_menu_items),
        "menu": compatible_menu_items,
    }


def recommendation_family(name: str) -> str:
    normalized = re.sub(r"[^a-z0-9 ]", " ", name.casefold())
    for family in ("biryani", "dosa", "fried rice", "noodles", "paratha", "thali", "roll"):
        if family in normalized:
            return family
    return " ".join(re.sub(r"\b(?:special|classic|regular|large|small|signature|premium|[0-9]+)\b", "", normalized).split())


@router.get("/recommendations/after-order/{order_id}")
def after_order_recommendations(
    order_id: str,
    authenticated_user: User = Depends(get_current_user),
    database_session: Session = Depends(get_db),
):
    order = database_session.get(Order, order_id)
    if order is None or order.user_id != authenticated_user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    profile = database_session.get(Profile, authenticated_user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    items = database_session.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    excluded = {recommendation_family(item.dish_name) for item in items}
    excluded_ids = {item.dish_id for item in items}
    rows = database_session.execute(select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.city == profile.city, Restaurant.is_open.is_(True), Dish.price <= profile.budget).order_by(Dish.rating.desc(), Dish.id)).all()
    restaurants = []
    seen = set(excluded)
    for dish, restaurant in rows:
        family = recommendation_family(dish.name)
        if dish.id in excluded_ids or family in seen or not restaurant_serves_profile(restaurant, profile) or not is_dish_compatible_with_profile(dish, profile):
            continue
        seen.add(family)
        restaurants.append({"name": restaurant.name, "is_open": True, "matching_dishes": [build_dish_response(dish, restaurant, profile)]})
        if len(restaurants) >= 8:
            break
    return {"restaurants": restaurants}
