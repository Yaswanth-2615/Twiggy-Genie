
import math


# Default city-center coordinates used when
# the user's exact location is unavailable.
CITY_CENTER_COORDINATES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


EARTH_RADIUS_KM = 6371
ROAD_DISTANCE_MULTIPLIER = 1.3
AVERAGE_DELIVERY_SPEED_KMH = 20
MINUTES_PER_HOUR = 60


def get_user_coordinates(user_profile):
    """Return the user's location or city-center coordinates."""

    if (
        user_profile.lat is not None
        and user_profile.lng is not None
    ):
        return user_profile.lat, user_profile.lng

    return CITY_CENTER_COORDINATES[user_profile.city]


def calculate_distance_km(
    user_latitude,
    user_longitude,
    restaurant_latitude,
    restaurant_longitude,
):
    """Calculate geographical distance using Haversine."""

    user_latitude_radians = math.radians(user_latitude)

    restaurant_latitude_radians = math.radians(
        restaurant_latitude
    )

    latitude_difference_radians = (
        restaurant_latitude_radians
        - user_latitude_radians
    )

    longitude_difference_radians = math.radians(
        restaurant_longitude - user_longitude
    )

    haversine_value = (
        math.sin(latitude_difference_radians / 2) ** 2
        + math.cos(user_latitude_radians)
        * math.cos(restaurant_latitude_radians)
        * math.sin(longitude_difference_radians / 2) ** 2
    )

    # Prevent floating-point rounding errors.
    haversine_value = min(
        1.0,
        max(0.0, haversine_value),
    )

    central_angle_radians = 2 * math.atan2(
        math.sqrt(haversine_value),
        math.sqrt(1 - haversine_value),
    )

    distance_km = (
        EARTH_RADIUS_KM * central_angle_radians
    )

    return distance_km


def calculate_estimated_delivery_minutes(
    distance_km,
    preparation_minutes,
):
    """Estimate total food preparation and travel time."""

    estimated_road_distance_km = (
        distance_km * ROAD_DISTANCE_MULTIPLIER
    )

    estimated_travel_hours = (
        estimated_road_distance_km
        / AVERAGE_DELIVERY_SPEED_KMH
    )

    estimated_travel_minutes = (
        estimated_travel_hours * MINUTES_PER_HOUR
    )

    estimated_delivery_minutes = (
        preparation_minutes + estimated_travel_minutes
    )

    return math.ceil(estimated_delivery_minutes)


# Prototype service policy: 5 km straight-line radius when coordinates are known.
DELIVERY_RADIUS_KM = 5.0

def restaurant_serves_profile(restaurant, profile):
    if restaurant.city != profile.city:
        return False
    if profile.lat is None or profile.lng is None:
        return True  # City-only browsing; exact delivery coverage is not verified.
    return calculate_distance_km(profile.lat, profile.lng, restaurant.lat, restaurant.lng) <= DELIVERY_RADIUS_KM
