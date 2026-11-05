from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from .. import schemas
from ..db import fetch_one, update
from ..deps import DB, AuthUser
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


@router.post("/login", response_model=schemas.Token)
def login(db: DB, form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = fetch_one(db, "SELECT id, role, is_active, hashed_password FROM users WHERE username = %s", [form.username])
    if user is None or not verify_password(form.password, user["hashed_password"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль")
    if not user["is_active"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Учётная запись отключена")
    return schemas.Token(access_token=create_access_token(str(user["id"]), user["role"]))


@router.get("/me", response_model=schemas.UserRead)
def me(user: AuthUser):
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: schemas.PasswordChange, db: DB, user: AuthUser):
    if not verify_password(payload.old_password, user["hashed_password"]):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Текущий пароль указан неверно")
    update(db, "users", user["id"], {"hashed_password": hash_password(payload.new_password)})
