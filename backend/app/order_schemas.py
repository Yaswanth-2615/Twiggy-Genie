
from pydantic import BaseModel, Field


class PlaceOrderRequest(BaseModel):

    confirmation_id: str = Field(
        min_length=1,
        max_length=36,
    )

    user_confirmed: bool = False

    high_value_order_confirmed: bool = False
