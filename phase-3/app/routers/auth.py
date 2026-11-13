from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, TokenOut
from app.security import TOKEN_MINUTES, create_access_token, verify_password


router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenOut)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    if not settings.secret_key:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    user = db.query(User).filter(func.lower(User.username) == data.username.lower()).first()
    if user is None or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return TokenOut(access_token=create_access_token(user), expires_in=TOKEN_MINUTES * 60)
