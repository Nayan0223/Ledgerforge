from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import settings


bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    employee_id: str
    role: str


def get_current_principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Principal:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    employee_id = claims.get("sub")
    role = claims.get("role")
    if (
        not isinstance(employee_id, str)
        or not employee_id
        or not isinstance(role, str)
        or not role
        or not isinstance(claims.get("exp"), int)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token is missing employee or role claims",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Principal(employee_id=employee_id, role=role)


def require_payslip_access(employee_id: str, principal: Principal) -> None:
    if principal.employee_id != employee_id and principal.role.casefold() not in {"hr", "human_resources"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You may only access your own payslip")
