
from backend.app.location import (
    get_user_coordinates,
    calculate_distance_km,
    calculate_estimated_delivery_minutes,
)


ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "eggs": "egg",
}


def normalize_allergen(allergen_name):
    """Convert alternative allergen names into standard names."""

    cleaned_allergen_name = allergen_name.strip().lower()

    return ALLERGEN_ALIASES.get(
        cleaned_allergen_name,
        cleaned_allergen_name,
    )


def is_dish_compatible_with_profile(dish, user_profile):
    """Check dietary preferences and food allergies."""

    user_dietary_preference = user_profile.diet.lower()

    dish_dietary_type = dish.veg_type.lower()

    # Vegetarian restriction.
    if user_dietary_preference == "veg":
        if dish_dietary_type != "veg":
            return False

    # Jain dietary restriction.
    if user_dietary_preference == "jain":
        if dish_dietary_type != "veg":
            return False

        if not dish.jain_friendly:
            return False

    # Eggetarian dietary restriction.
    if user_dietary_preference == "eggetarian":
        allowed_dietary_types = {
            "veg",
            "egg",
            "eggetarian",
        }

        if dish_dietary_type not in allowed_dietary_types:
            return False

    # Normalize the user's allergens.
    user_restricted_allergens = {
        normalize_allergen(allergen_name)
        for allergen_name in user_profile.allergens
    }

    # Normalize allergens present in the dish.
    dish_contained_allergens = {
        normalize_allergen(allergen_name)
        for allergen_name in dish.allergens
    }

    # Identify allergens that could affect the user.
    conflicting_allergens = (
        user_restricted_allergens.intersection(
            dish_contained_allergens
        )
    )

    if conflicting_allergens:
        return False

    return True


def build_dish_response(dish, restaurant, user_profile):
    """Build dish details including distance and delivery ETA."""

    user_latitude, user_longitude = get_user_coordinates(
        user_profile
    )

    restaurant_distance_km = calculate_distance_km(
        user_latitude=user_latitude,
        user_longitude=user_longitude,
        restaurant_latitude=restaurant.lat,
        restaurant_longitude=restaurant.lng,
    )

    estimated_delivery_minutes = (
        calculate_estimated_delivery_minutes(
            distance_km=restaurant_distance_km,
            preparation_minutes=dish.prep_minutes,
        )
    )

    return {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "name": dish.name,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": dish.allergens,
        "price": float(dish.price),
        "rating": dish.rating,
        "prep_minutes": dish.prep_minutes,
        "distance_km": round(restaurant_distance_km, 2),
        "eta_minutes": estimated_delivery_minutes,
    }
