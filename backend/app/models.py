
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    String, Integer, Float, Boolean, Text,
    ForeignKey, DateTime, JSON, Numeric,
    CheckConstraint, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


def new_id():
    return str(uuid4())


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), primary_key=True
    )
    city: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(Text, default="")
    diet: Mapped[str] = mapped_column(
        String(20), default="nonveg"
    )
    allergens: Mapped[list] = mapped_column(
        JSON, default=list
    )
    budget: Mapped[int] = mapped_column(
        Integer, default=500
    )
    lat: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    lng: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(
        String(100), index=True
    )
    cuisine: Mapped[str] = mapped_column(
        String(100), index=True
    )
    description: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    open_hours: Mapped[str] = mapped_column(String(50))
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    veg_type: Mapped[str] = mapped_column(
        String(20), index=True
    )
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list] = mapped_column(
        JSON, default=list
    )
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), unique=True
    )
    version: Mapped[int] = mapped_column(
        Integer, default=1
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id"),
        CheckConstraint("quantity > 0"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id"), index=True
    )
    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )
    quantity: Mapped[int] = mapped_column(
        Integer, default=1
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(30), default="PLACED"
    )
    total: Mapped[float] = mapped_column(Numeric(10, 2))
    address: Mapped[str] = mapped_column(Text)
    eta_minutes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id"), index=True
    )
    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )
    dish_name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True
    )
    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id")
    )
    cart_version: Mapped[int] = mapped_column(Integer)
    total: Mapped[float] = mapped_column(Numeric(10, 2))
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )
    used: Mapped[bool] = mapped_column(
        Boolean, default=False
    )


class ChatArchive(Base):
    __tablename__ = "chat_archives"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    messages: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
