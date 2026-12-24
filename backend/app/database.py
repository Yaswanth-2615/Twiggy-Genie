
import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[2]

config = {
    **dotenv_values(ROOT_DIR / ".env"),
    **os.environ,
}

cloud_database_url = config.get("DATABASE_URL")

if cloud_database_url:
    DATABASE_URL = make_url(cloud_database_url).set(
        drivername="postgresql+psycopg"
    )
else:
    DATABASE_URL = URL.create(
        drivername="postgresql+psycopg",
        username=config["DB_USER"],
        password=config["DB_PASSWORD"],
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        database=config["DB_NAME"],
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as session:
        yield session
