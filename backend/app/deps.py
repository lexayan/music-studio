from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from psycopg import sql

from .db import Conn, fetch_one, get_db
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

DB = Annotated[Conn, Depends(get_db)]


def get_auth_user(db: DB, token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось проверить учётные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise unauthorized
    user = fetch_one(db, "SELECT * FROM users WHERE id = %s", [int(payload.get("sub", 0))])
    if user is None or not user["is_active"]:
        raise unauthorized
    return user


AuthUser = Annotated[dict, Depends(get_auth_user)]


def get_current_user(user: AuthUser) -> dict:
    """Studio staff only: every staff endpoint goes through here, so clients are shut out by default."""
    if user["role"] == "client":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав для операции")
    return user


def get_client_user(user: AuthUser) -> dict:
    if user["role"] != "client":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Раздел доступен только клиентам")
    return user


CurrentUser = Annotated[dict, Depends(get_current_user)]
ClientUser = Annotated[dict, Depends(get_client_user)]


def require_roles(*roles: str) -> Callable[[dict], dict]:
    def checker(user: CurrentUser) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав для операции")
        return user

    return checker


# Managers and admins edit the studio data; engineers mostly read.
Staff = Depends(require_roles("admin", "manager"))
AdminOnly = Depends(require_roles("admin"))


def get_or_404(db: Conn, table: str, obj_id: int, label: str = "Запись") -> dict:
    row = fetch_one(db, sql.SQL("SELECT * FROM {} WHERE id = %s").format(sql.Identifier(table)), [obj_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} не найдена")
    return row
