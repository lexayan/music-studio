"""Generic CRUD router factory for simple reference tables, on plain SQL."""
from fastapi import APIRouter, HTTPException, Query, status
from psycopg import sql
from pydantic import BaseModel

from . import db as q
from .deps import DB, CurrentUser, Staff


def build_crud_router(
    *,
    prefix: str,
    tag: str,
    table: str,
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    read_schema: type[BaseModel],
    label: str,
    source: str | None = None,
    search_fields: tuple[str, ...] = (),
    order_by: str = "id",
) -> APIRouter:
    """`source` is the table or view rows are read from (e.g. a view with joined names)."""
    router = APIRouter(prefix=prefix, tags=[tag])
    src = sql.Identifier(source or table)

    def read_one(db, item_id: int) -> dict:
        row = q.fetch_one(db, sql.SQL("SELECT * FROM {} WHERE id = %s").format(src), [item_id])
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label}: запись не найдена")
        return row

    @router.get("", response_model=list[read_schema])
    def list_items(
        db: DB,
        _: CurrentUser,
        q_: str | None = Query(default=None, alias="q", description="Поиск по тексту"),
        skip: int = Query(default=0, ge=0),
        limit: int = Query(default=200, ge=1, le=1000),
    ):
        where, params = sql.SQL(""), []
        if q_ and search_fields:
            where = sql.SQL(" WHERE ") + sql.SQL(" OR ").join(
                sql.SQL("{} ILIKE %s").format(sql.Identifier(f)) for f in search_fields
            )
            params = [f"%{q_}%"] * len(search_fields)
        query = sql.SQL("SELECT * FROM {}{} ORDER BY {} LIMIT %s OFFSET %s").format(
            src, where, sql.Identifier(order_by)
        )
        return q.fetch_all(db, query, [*params, limit, skip])

    @router.get("/{item_id}", response_model=read_schema)
    def get_item(item_id: int, db: DB, _: CurrentUser):
        return read_one(db, item_id)

    @router.post("", response_model=read_schema, status_code=status.HTTP_201_CREATED, dependencies=[Staff])
    def create_item(payload: create_schema, db: DB):  # type: ignore[valid-type]
        new_id = q.insert(db, table, payload.model_dump())
        return read_one(db, new_id)

    @router.patch("/{item_id}", response_model=read_schema, dependencies=[Staff])
    def update_item(item_id: int, payload: update_schema, db: DB):  # type: ignore[valid-type]
        if not q.update(db, table, item_id, payload.model_dump(exclude_unset=True)):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label}: запись не найдена")
        return read_one(db, item_id)

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Staff])
    def delete_item(item_id: int, db: DB):
        if not q.delete(db, table, item_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label}: запись не найдена")

    return router
