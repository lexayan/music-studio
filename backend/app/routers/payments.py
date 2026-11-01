from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, status

from .. import db as q
from .. import schemas
from ..deps import DB, CurrentUser, Staff, get_or_404
from .bookings import STUDIO_TZ, ensure_aware

router = APIRouter(prefix="/api/payments", tags=["Оплаты"])


def _get_payment(db, payment_id: int) -> dict:
    row = q.fetch_one(db, "SELECT * FROM v_payments WHERE id = %s", [payment_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Оплата не найдена")
    return row


@router.get("", response_model=list[schemas.PaymentRead])
def list_payments(
    db: DB, _: CurrentUser,
    client_id: int | None = None, booking_id: int | None = None,
    date_from: date | None = None, date_to: date | None = None,
):
    return q.fetch_all(db, """
        SELECT * FROM v_payments
         WHERE (%(client)s::int IS NULL OR client_id = %(client)s)
           AND (%(booking)s::int IS NULL OR booking_id = %(booking)s)
           AND (%(from)s::timestamptz IS NULL OR paid_at >= %(from)s)
           AND (%(to)s::timestamptz IS NULL OR paid_at < %(to)s)
         ORDER BY paid_at DESC
    """, {
        "client": client_id, "booking": booking_id,
        "from": datetime.combine(date_from, time.min, STUDIO_TZ) if date_from else None,
        "to": datetime.combine(date_to + timedelta(days=1), time.min, STUDIO_TZ) if date_to else None,
    })


@router.post("", response_model=schemas.PaymentRead, status_code=status.HTTP_201_CREATED, dependencies=[Staff])
def create_payment(payload: schemas.PaymentCreate, db: DB):
    get_or_404(db, "clients", payload.client_id, "Клиент")
    if payload.booking_id:
        booking = get_or_404(db, "bookings", payload.booking_id, "Бронирование")
        if booking["client_id"] != payload.client_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Бронирование принадлежит другому клиенту")
    data = payload.model_dump()
    if data["paid_at"]:
        data["paid_at"] = ensure_aware(data["paid_at"])
    else:
        del data["paid_at"]  # column default now()
    return _get_payment(db, q.insert(db, "payments", data))


@router.patch("/{payment_id}", response_model=schemas.PaymentRead, dependencies=[Staff])
def update_payment(payment_id: int, payload: schemas.PaymentUpdate, db: DB):
    data = payload.model_dump(exclude_unset=True)
    if data.get("paid_at"):
        data["paid_at"] = ensure_aware(data["paid_at"])
    if not q.update(db, "payments", payment_id, data):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Оплата не найдена")
    return _get_payment(db, payment_id)


@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Staff])
def delete_payment(payment_id: int, db: DB):
    if not q.delete(db, "payments", payment_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Оплата не найдена")
