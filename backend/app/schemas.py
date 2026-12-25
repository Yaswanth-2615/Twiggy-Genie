
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

CITIES = {
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
}


class AccountInput(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
        examples=["Test User"],
    )

    email: str = Field(
        min_length=5,
        max_length=255,
        examples=["test@twiggy.local"],
    )

    password: str = Field(
        min_length=8,
        max_length=128,
        examples=["LocalTest123!"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().lower()

        if value.count("@") != 1:
            raise ValueError("Invalid email address")

        local, domain = value.split("@")

        if not local or "." not in domain or " " in value:
            raise ValueError("Invalid email address")

        return value


class ProfileInput(BaseModel):
    city: str = Field(examples=["Hyderabad"])

    address: str = Field(
        default="",
        max_length=1000,
        examples=["Madhapur, Hyderabad"],
    )

    diet: Diet = "nonveg"

    allergens: list[str] = Field(
        default_factory=list,
        examples=[["peanut"]],
    )

    budget: int = Field(default=500, gt=0)

    lat: float | None = Field(
        default=None,
        ge=-90,
        le=90,
        examples=[17.4483],
    )

    lng: float | None = Field(
        default=None,
        ge=-180,
        le=180,
        examples=[78.3915],
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):
        for city in CITIES:
            if city.casefold() == value.strip().casefold():
                return city

        raise ValueError("Unsupported city")

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):
        return sorted({
            value.strip().lower()
            for value in values
            if value.strip()
        })


class SignupRequest(ProfileInput, AccountInput):
    pass


class LoginRequest(BaseModel):
    email: str = Field(
        max_length=255,
        examples=["test@twiggy.local"],
    )

    password: str = Field(
        min_length=1,
        max_length=128,
        examples=["LocalTest123!"],
    )


class EvalTokenRequest(BaseModel):
    profile: ProfileInput

    @model_validator(mode="before")
    @classmethod
    def accept_direct_profile(cls, data):
        if isinstance(data, dict) and "profile" not in data:
            return {"profile": data}
        return data


class TokenResponse(BaseModel):
    token: str


class ProfileResponse(ProfileInput):
    user_id: str
