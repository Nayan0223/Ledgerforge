from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import Callable
from uuid import uuid4

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
import bcrypt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User


bearer = HTTPBearer(auto_error=False)
TOKEN_MINUTES = 30
VALID_ROLES = {"admin", "hr", "employee"}


@dataclass(frozen=True)
class Principal:
    user_id: str
    employee_id: str | None
    role: str


def hash_password(password: str) -> str:
    # SHA-256 prehashing keeps bcrypt's 72-byte input limit from silently
    # truncating user passwords while retaining bcrypt's adaptive work factor.
    prehash = hashlib.sha256(password.encode("utf-8")).digest()
    return bcrypt.hashpw(prehash, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        prehash = hashlib.sha256(password.encode("utf-8")).digest()
        return hmac.compare_digest(bcrypt.hashpw(prehash, password_hash.encode("ascii")).decode("ascii"), password_hash)
    except (ValueError, TypeError):
        return False


def create_access_token(user: User) -> str:
    if not settings.secret_key:
        raise RuntimeError("SECRET_KEY must be set in the environment")
    now = datetime.now(timezone.utc)
    claims = {
        "sub": user.user_id,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=TOKEN_MINUTES),
        "jti": str(uuid4()),
    }
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def _unauthorized(detail: str = "Invalid or expired bearer token") -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Principal:
    if credentials is None:
        raise _unauthorized("A valid bearer token is required")
    if not settings.secret_key:
        raise HTTPException(status_code=500, detail="Authentication is not configured")
    try:
        claims = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
    except JWTError as exc:
        raise _unauthorized() from exc
    user_id = claims.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise _unauthorized()
    # Read active state and role from the database on every request. This makes
    # deactivation and role changes effective immediately despite an unexpired JWT.
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.role not in VALID_ROLES:
        raise _unauthorized("User is inactive or no longer exists")
    return Principal(user_id=user.user_id, employee_id=user.employee_id, role=user.role)


def require_roles(*roles: str) -> Callable:
    allowed = {role.casefold() for role in roles}

    def dependency(principal: Principal = Depends(get_current_principal)) -> Principal:
        if principal.role.casefold() not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return principal

    return dependency


def require_authenticated(principal: Principal = Depends(get_current_principal)) -> Principal:
    return principal


def require_employee_or_staff(employee_id: str, principal: Principal) -> None:
    if principal.role == "employee" and principal.employee_id != employee_id:
        raise HTTPException(status_code=403, detail="You may only access your own employee data")


def require_payslip_access(employee_id: str, principal: Principal) -> None:
    require_employee_or_staff(employee_id, principal)
