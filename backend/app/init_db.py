
from backend.app.database import Base, engine
from backend.app import models


def initialize_database():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully.")

    for table in sorted(Base.metadata.tables):
        print(f"  - {table}")


if __name__ == "__main__":
    initialize_database()
