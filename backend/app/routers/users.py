from fastapi import APIRouter, HTTPException, status

from .. import db as q
from .. import schemas
from ..deps import DB, AdminOnly, CurrentUser, get_or_404
from ..security import hash_password

router = APIRouter(prefix="/api/users", tags=["Пользователи"], dependencies=[AdminOnly])


@router.get("", response_model=list[schemas.UserRead])
def list_users(db: DB):
    return q.fetch_all(db, "SELECT * FROM users ORDER BY id")


@router.post("", response_model=schemas.UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: schemas.UserCreate, db: DB):
    data = payload.model_dump(exclude={"password"}) | {"hashed_password": hash_password(payload.password)}
    return get_or_404(db, "users", q.insert(db, "users", data))


@router.patch("/{user_id}", response_model=schemas.UserRead)
def update_user(user_id: int, payload: schemas.UserUpdate, db: DB, current: CurrentUser):
    get_or_404(db, "users", user_id, "Учётная запись")
    data = payload.model_dump(exclude_unset=True)
    if user_id == current["id"] and (data.get("role", "admin") != "admin" or data.get("is_active") is False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя понизить роль или отключить самого себя")
    if password := data.pop("password", None):
        data["hashed_password"] = hash_password(password)
    q.update(db, "users", user_id, data)
    return get_or_404(db, "users", user_id)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: DB, current: CurrentUser):
    if user_id == current["id"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя удалить самого себя")
    if not q.delete(db, "users", user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Учётная запись не найдена")
