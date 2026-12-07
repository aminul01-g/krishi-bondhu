import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Body, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db import get_db
from app.models.db_models import User
from app.core.security import (
    create_access_token,
    get_password_hash,
    verify_password
)
from app.core.dependencies import get_current_user
from app.core.rate_limit import limiter
from pydantic import BaseModel, Field

VALID_INTENTS = {"farmer", "builder", "organization"}


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=1000)
    intent: str | None = None  # farmer|builder|organization (optional at register)

router = APIRouter()

@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(request: Request, user: UserRegister = Body(...), db: AsyncSession = Depends(get_db)):
    """
    Registers a new user.
    Accepts credentials in the JSON request body, not query parameters.
    Rate-limited to curb automated account-creation abuse.
    """
    # Check if user already exists
    result = await db.execute(select(User).where(User.username == user.username))
    if result.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )

    # Create new user with hashed password and a unique external_id
    # We do NOT log the raw password here.
    if user.intent is not None and user.intent not in VALID_INTENTS:
        raise HTTPException(status_code=400, detail=f"Invalid intent. Supported: {', '.join(sorted(VALID_INTENTS))}")

    hashed_pw = get_password_hash(user.password)
    new_user = User(
        username=user.username,
        hashed_password=hashed_pw,
        external_id=str(uuid.uuid4()),
        intent=user.intent,
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return {"msg": "User created successfully", "username": new_user.username}

@router.post("/token")
@limiter.limit("10/minute")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    # Validate username
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalars().first()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create JWT token
    access_token = create_access_token(data={"sub": user.username})

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

@router.get("/me")
async def read_users_me(current_user: User = Depends(get_current_user)):
    return {
        "username": current_user.username,
        "external_id": current_user.external_id,
        "intent": getattr(current_user, "intent", None),
    }


class IntentUpdate(BaseModel):
    intent: str


@router.patch("/me/intent")
async def set_user_intent(body: IntentUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Set the onboarding intent (farmer|builder|organization)."""
    if body.intent not in VALID_INTENTS:
        raise HTTPException(status_code=400, detail=f"Invalid intent. Supported: {', '.join(sorted(VALID_INTENTS))}")
    user = (await db.execute(select(User).where(User.id == current_user.id))).scalars().first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.intent = body.intent
    await db.commit()
    await db.refresh(user)
    return {"username": user.username, "external_id": user.external_id, "intent": user.intent}
