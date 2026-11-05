"""Client portal: online booking and the client's own data.

Everything here is scoped to the signed-in client. Other clients' bookings are visible
only as busy slots, without names, and internal notes never leave the staff API.
"""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, status

from .. import db as q
from .. import schemas
from ..config import settings
from ..db import Conn
from ..deps import DB, ClientUser, Staff, get_or_404
from ..security import create_access_token, hash_password
from .bookings import STUDIO_TZ, calculate_quote, ensure_aware

router = APIRouter(prefix="/api/portal", tags=["Личный кабинет"])
accounts = APIRouter(prefix="/api/clients", tags=["Клиенты"])

OPEN_STATUSES = ("scheduled", "confirmed")

BUSY_SQL = """
SELECT start_time, end_time FROM bookings
 WHERE status <> 'cancelled'
   AND start_time < %(end)s AND end_time > %(start)s
   AND (room_id = %(room)s OR (%(engineer)s::int IS NOT NULL AND engineer_id = %(engineer)s))
"""


def _active(db: Conn, table: str, row_id: int, label: str) -> dict:
    row = get_or_404(db, table, row_id, label)
    if not row["is_active"]:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{label}: сейчас недоступно для записи")
    return row


def _earliest_start() -> datetime:
    return datetime.now(STUDIO_TZ) + timedelta(hours=settings.booking_min_lead_hours)


def _last_day() -> date:
    return datetime.now(STUDIO_TZ).date() + timedelta(days=settings.booking_horizon_days)


def validate_slot(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """Online bookings take whole hours inside the working day and the booking horizon."""
    start, end = ensure_aware(start).astimezone(STUDIO_TZ), ensure_aware(end).astimezone(STUDIO_TZ)
    invalid = lambda message: HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, message)  # noqa: E731
    if end <= start:
        raise invalid("Время окончания должно быть позже времени начала")
    if start.minute or start.second or end.minute or end.second:
        raise invalid("Онлайн-запись идёт на целые часы")
    opens = datetime.combine(start.date(), time(settings.work_start_hour), STUDIO_TZ)
    closes = opens + timedelta(hours=settings.work_end_hour - settings.work_start_hour)
    if start < opens or end > closes:
        raise invalid(f"Студия работает с {settings.work_start_hour}:00 до {settings.work_end_hour}:00")
    if start < _earliest_start():
        raise invalid(f"Записаться можно не позднее чем за {settings.booking_min_lead_hours} ч до начала")
    if start.date() > _last_day():
        raise invalid(f"Запись открыта на {settings.booking_horizon_days} дней вперёд")
    return start, end


def _can_cancel(booking: dict) -> bool:
    deadline = booking["start_time"] - timedelta(hours=settings.cancel_min_hours)
    return booking["status"] in OPEN_STATUSES and datetime.now(STUDIO_TZ) <= deadline


def _portal_booking(row: dict) -> dict:
    return row | {"can_cancel": _can_cancel(row)}


def _own_booking(db: Conn, client_id: int, booking_id: int) -> dict:
    # A foreign booking answers exactly like a missing one.
    row = q.fetch_one(db, "SELECT * FROM v_bookings WHERE id = %s AND client_id = %s", [booking_id, client_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")
    return row


@router.post("/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.ClientRegister, db: DB):
    """Self-registration always creates a new client card: existing cards are linked by staff only."""
    client_id = q.insert(db, "clients", payload.model_dump(exclude={"username", "password"}))
    user_id = q.insert(db, "users", {
        "username": payload.username, "full_name": payload.full_name, "role": "client",
        "client_id": client_id, "hashed_password": hash_password(payload.password),
    })
    return schemas.Token(access_token=create_access_token(str(user_id), "client"))


@router.get("/catalog", response_model=schemas.PortalCatalog)
def catalog(db: DB, _: ClientUser):
    return {
        "rooms": q.fetch_all(db, "SELECT * FROM rooms WHERE is_active ORDER BY name"),
        "engineers": q.fetch_all(db, "SELECT * FROM engineers WHERE is_active ORDER BY full_name"),
        "services": q.fetch_all(db, "SELECT * FROM services WHERE is_active ORDER BY name"),
    }


@router.get("/slots", response_model=list[schemas.PortalSlot])
def slots(day: date, room_id: int, db: DB, _: ClientUser, engineer_id: int | None = None):
    _active(db, "rooms", room_id, "Зал")
    opens = datetime.combine(day, time(settings.work_start_hour), STUDIO_TZ)
    hours = settings.work_end_hour - settings.work_start_hour
    busy = q.fetch_all(db, BUSY_SQL, {
        "start": opens, "end": opens + timedelta(hours=hours), "room": room_id, "engineer": engineer_id,
    })
    earliest, bookable_day = _earliest_start(), day <= _last_day()
    result = []
    for i in range(hours):
        start, end = opens + timedelta(hours=i), opens + timedelta(hours=i + 1)
        free = not any(b["start_time"] < end and b["end_time"] > start for b in busy)
        result.append({"start_time": start, "end_time": end, "available": free and bookable_day and start >= earliest})
    return result


@router.post("/quote", response_model=schemas.BookingQuote)
def quote(payload: schemas.PortalBookingCreate, db: DB, user: ClientUser):
    start, end = validate_slot(payload.start_time, payload.end_time)
    return calculate_quote(db, client_id=user["client_id"], room_id=payload.room_id, engineer_id=payload.engineer_id,
                           service_id=payload.service_id, start=start, end=end)


@router.get("/bookings", response_model=list[schemas.PortalBooking])
def my_bookings(db: DB, user: ClientUser):
    rows = q.fetch_all(db, "SELECT * FROM v_bookings WHERE client_id = %s ORDER BY start_time DESC", [user["client_id"]])
    return [_portal_booking(r) for r in rows]


@router.post("/bookings", response_model=schemas.PortalBooking, status_code=status.HTTP_201_CREATED)
def create_booking(payload: schemas.PortalBookingCreate, db: DB, user: ClientUser):
    start, end = validate_slot(payload.start_time, payload.end_time)
    _active(db, "rooms", payload.room_id, "Зал")
    _active(db, "services", payload.service_id, "Услуга")
    if payload.engineer_id:
        _active(db, "engineers", payload.engineer_id, "Звукорежиссёр")
    open_count = q.fetch_value(
        db, "SELECT count(*) FROM bookings WHERE client_id = %s AND status = ANY(%s) AND end_time > now()",
        [user["client_id"], list(OPEN_STATUSES)],
    )
    if open_count >= settings.max_open_online_bookings:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Нельзя иметь больше {settings.max_open_online_bookings} активных броней. Отмените лишние или свяжитесь со студией",
        )
    # A taken slot is rejected by the EXCLUDE constraints, also when two clients book at the same moment.
    booking_id = q.insert(db, "bookings", {
        "client_id": user["client_id"], "room_id": payload.room_id, "engineer_id": payload.engineer_id,
        "service_id": payload.service_id, "start_time": start, "end_time": end,
        "status": "scheduled", "source": "client", "notes": payload.notes,
    })
    return _portal_booking(_own_booking(db, user["client_id"], booking_id))


@router.post("/bookings/{booking_id}/cancel", response_model=schemas.PortalBooking)
def cancel_booking(booking_id: int, db: DB, user: ClientUser):
    booking = _own_booking(db, user["client_id"], booking_id)
    if booking["status"] not in OPEN_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Эту бронь уже нельзя отменить")
    if not _can_cancel(booking):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Отменить онлайн можно не позднее чем за {settings.cancel_min_hours} ч. Свяжитесь со студией",
        )
    q.update(db, "bookings", booking_id, {"status": "cancelled"})
    return _portal_booking(_own_booking(db, user["client_id"], booking_id))


@router.get("/account", response_model=schemas.PortalAccount)
def account(db: DB, user: ClientUser):
    return q.fetch_one(db, """
        SELECT c.full_name, c.stage_name, c.phone, c.email, c.discount_percent, b.billed, b.paid, b.debt
          FROM clients c JOIN v_client_balances b ON b.client_id = c.id
         WHERE c.id = %s
    """, [user["client_id"]])


@router.get("/payments", response_model=list[schemas.PortalPayment])
def my_payments(db: DB, user: ClientUser):
    return q.fetch_all(db, "SELECT * FROM payments WHERE client_id = %s ORDER BY paid_at DESC", [user["client_id"]])


@accounts.post("/{client_id}/account", response_model=schemas.ClientRead, dependencies=[Staff])
def set_client_account(client_id: int, payload: schemas.ClientAccountSet, db: DB):
    """Give an existing client a portal login, or reset the login and password of the current one."""
    client = get_or_404(db, "clients", client_id, "Клиент")
    data = {"username": payload.username, "hashed_password": hash_password(payload.password)}
    existing = q.fetch_one(db, "SELECT id FROM users WHERE client_id = %s", [client_id])
    if existing:
        q.update(db, "users", existing["id"], data)
    else:
        q.insert(db, "users", data | {"full_name": client["full_name"], "role": "client", "client_id": client_id})
    return q.fetch_one(db, "SELECT * FROM v_clients WHERE id = %s", [client_id])
