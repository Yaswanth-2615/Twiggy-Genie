
import json
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

from backend.app.database import SessionLocal
from backend.app.models import Restaurant, Dish


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"


def load_json(filename):
    path = DATA_DIR / filename

    with path.open(encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    if not isinstance(restaurants, list):
        raise ValueError("Expected a restaurant list")

    if not isinstance(dishes, list):
        raise ValueError("Expected a dish list")

    with SessionLocal.begin() as session:

        for restaurant in restaurants:
            statement = insert(Restaurant).values(
                **restaurant
            )
            session.execute(
                statement.on_conflict_do_nothing(
                    index_elements=["id"]
                )
            )

        for dish in dishes:
            statement = insert(Dish).values(**dish)
            session.execute(
                statement.on_conflict_do_nothing(
                    index_elements=["id"]
                )
            )

    with SessionLocal() as session:
        restaurant_count = session.scalar(
            select(func.count()).select_from(Restaurant)
        )

        dish_count = session.scalar(
            select(func.count()).select_from(Dish)
        )

        print("Dataset imported successfully.")
        print(f"Restaurants: {restaurant_count}")
        print(f"Dishes: {dish_count}")


if __name__ == "__main__":
    seed_database()
