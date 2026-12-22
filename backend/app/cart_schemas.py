from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
    expected_cart_version: int | None = Field(default=None, ge=1)

    dish_id: str = Field(
        min_length=1,
        max_length=20,
        examples=["D0001"],
    )

    quantity: int = Field(
        default=1,
        ge=1,
        le=50,
    )


class UpdateCartItemRequest(BaseModel):
    expected_cart_version: int | None = Field(default=None, ge=1)

    quantity: int = Field(
        ge=1,
        le=50,
    )
