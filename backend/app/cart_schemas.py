
from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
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
    quantity: int = Field(
        ge=1,
        le=50,
    )
