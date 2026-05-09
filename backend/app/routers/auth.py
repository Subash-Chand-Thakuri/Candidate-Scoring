from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import create_access_token, hash_password, verify_password
from app.database import get_db
from app.repository import create_user, get_user_by_email
from app.schemas import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, table=Depends(get_db)):
    if get_user_by_email(table, payload.email):
        raise HTTPException(status_code=400, detail="Email already registered")

    # Role is intentionally hardcoded to reviewer per assignment requirement.
    user = create_user(
        table,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="reviewer",
    )
    token = create_access_token(subject=user.email, role=user.role)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, table=Depends(get_db)):
    user = get_user_by_email(table, payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(subject=user.email, role=user.role)
    return TokenResponse(access_token=token)
