
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User, Profile, Cart
from backend.app.schemas import (
    SignupRequest,
    LoginRequest,
    ProfileInput,
    ProfileResponse,
    EvalTokenRequest,
    TokenResponse,
)
from backend.app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


router = APIRouter(prefix="/api", tags=["Authentication"])

bearer = HTTPBearer(auto_error=False)

ROOT_DIR = Path(__file__).resolve().parents[3]

config = {
    **dotenv_values(ROOT_DIR / ".env"),
    **os.environ,
}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = decode_access_token(credentials.credentials)
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found",
        )

    return user


def create_user(
    db: Session,
    name: str,
    email: str,
    password: str,
    profile: ProfileInput,
):
    user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
    )

    db.add(user)

    try:
        db.flush()

        db.add(Profile(
            user_id=user.id,
            **profile.model_dump(),
        ))

        db.add(Cart(user_id=user.id))

        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Account could not be created",
        )

    return user


@router.post(
    "/auth/signup",
    status_code=201,
)
def signup(
    request: SignupRequest,
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(User).where(User.email == request.email)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    profile = ProfileInput.model_validate(
        request.model_dump()
    )

    create_user(
        db,
        request.name,
        request.email,
        request.password,
        profile,
    )

    return {"message": "Account created successfully. Please log in."}


@router.post(
    "/auth/login",
    response_model=TokenResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(User.email == request.email.strip().lower()).with_for_update()
    )
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        remaining = max(1, int((user.locked_until - now).total_seconds() + 0.999))
        raise HTTPException(status_code=423, detail=f"Your account is blocked because you failed 3 login attempts. Try again after {((remaining + 59) // 60) // 60}h {((remaining + 59) // 60) % 60}m.")
    if user.locked_until:
        user.locked_until = None
        user.failed_login_attempts = 0
    if not verify_password(request.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 3:
            user.locked_until = now + timedelta(hours=5)
            db.commit()
            raise HTTPException(status_code=423, detail="Your account is blocked. You failed 3 login attempts. Please log in after 5 hours.")
        remaining = 3 - user.failed_login_attempts
        db.commit()
        raise HTTPException(status_code=401, detail=f"Invalid email or password. {remaining} attempt(s) remaining.")
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    return TokenResponse(token=create_access_token(user.id))


@router.get(
    "/profile",
    response_model=ProfileResponse,
)
def get_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(Profile, user.id)

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Profile not found",
        )

    return ProfileResponse.model_validate(
        profile,
        from_attributes=True,
    )


@router.put(
    "/profile",
    response_model=ProfileResponse,
)
def update_profile(
    request: ProfileInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(Profile, user.id)

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Profile not found",
        )

    for key, value in request.model_dump().items():
        setattr(profile, key, value)

    cart = db.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .with_for_update()
    )

    if cart:
        cart.version += 1

    db.commit()

    return ProfileResponse.model_validate(
        profile,
        from_attributes=True,
    )


@router.post(
    "/eval/token",
    response_model=TokenResponse,
)
def evaluation_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    if config.get("EVAL_MODE", "false").lower() != "true":
        raise HTTPException(
            status_code=404,
            detail="Evaluation mode disabled",
        )

    unique_id = uuid4().hex

    user = create_user(
        db=db,
        name="Evaluation User",
        email=f"eval-{unique_id}@example.invalid",
        password=uuid4().hex,
        profile=request.profile,
    )

    return TokenResponse(
        token=create_access_token(user.id)
    )
