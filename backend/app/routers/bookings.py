from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, status

from .. import db as q
from .. import schemas
from ..config import settings
from ..db import Conn
from ..deps import DB, CurrentUser, Staff, get_or_404

router = APIRouter(prefix="/api/bookings", tags=["Бронирования"])

STUDIO_TZ = ZoneInfo(settings.studio_timezone)

CONFLICT_SQL = """
SELECT id, room_id, start_time, end_time, room->>'name' AS room_name,
       engineer->>'full_name' AS engineer_name, client->>'full_name' AS client_name
  FROM v_bookings
 WHERE status <> 'cancelled'
   AND tstzrange(start_time, end_time) && tstzrange(%(start)s, %(end)s)
   AND (room_id = %(room)s OR (%(engineer)s::int IS NOT NULL AND engineer_id = %(engineer)s))
   AND (%(exclude)s::int IS NULL OR id <> %(exclude)s)
 ORDER BY start_time
 LIMIT 1
"""


def ensure_aware(dt: datetime) -> datetime:
    """Naive datetimes from the UI are treated as studio local time."""
    return dt.replace(tzinfo=STUDIO_TZ) if dt.tzinfo is None else dt


def calculate_quote(db: Conn, *, client_id, room_id, engineer_id, service_id, start, end) -> dict:
    get_or_404(db, "clients", client_id, "Клиент")
    get_or_404(db, "rooms", room_id, "Зал")
    if engineer_id:
        get_or_404(db, "engineers", engineer_id, "Звукорежиссёр")
    if service_id:
        get_or_404(db, "services", service_id, "Услуга")
    return q.fetch_one(
        db, "SELECT * FROM calc_booking_quote(%s, %s, %s, %s, %s, %s)",
        [client_id, room_id, engineer_id, service_id, start, end],
    )


def check_conflicts(db: Conn, *, room_id, engineer_id, start, end, exclude_id=None) -> None:
    """Explain a clash in words; the EXCLUDE constraints in the schema are the final guarantee."""
    clash = q.fetch_one(db, CONFLICT_SQL, {
        "start": start, "end": end, "room": room_id, "engineer": engineer_id, "exclude": exclude_id,
    })
    if clash is None:
        return
    s, e = clash["start_time"].astimezone(STUDIO_TZ), clash["end_time"].astimezone(STUDIO_TZ)
    who = f"зал «{clash['room_name']}»" if clash["room_id"] == room_id else f"звукорежиссёр {clash['engineer_name']}"
    raise HTTPException(
        status.HTTP_409_CONFLICT,
        f"Пересечение по времени: {who} занят {s:%d.%m.%Y %H:%M}–{e:%H:%M} "
        f"(бронь №{clash['id']}, клиент {clash['client_name']})",
    )


def _get_booking(db: Conn, booking_id: int) -> dict:
    row = q.fetch_one(db, "SELECT * FROM v_bookings WHERE id = %s", [booking_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")
    return row


@router.get("", response_model=list[schemas.BookingRead])
def list_bookings(
    db: DB,
    user: CurrentUser,
    date_from: date | None = None,
    date_to: date | None = None,
    room_id: int | None = None,
    engineer_id: int | None = None,
    client_id: int | None = None,
    project_id: int | None = None,
    status_: schemas.BookingStatus | None = Query(default=None, alias="status"),
    mine: bool = Query(default=False, description="Только брони текущего звукорежиссёра"),
):
    if mine and user["engineer_id"]:
        engineer_id = user["engineer_id"]
    params = {
        "from": datetime.combine(date_from, time.min, STUDIO_TZ) if date_from else None,
        "to": datetime.combine(date_to + timedelta(days=1), time.min, STUDIO_TZ) if date_to else None,
        "room": room_id, "engineer": engineer_id, "client": client_id, "project": project_id, "status": status_,
    }
    return q.fetch_all(db, """
        SELECT * FROM v_bookings
         WHERE (%(from)s::timestamptz IS NULL OR end_time > %(from)s)
           AND (%(to)s::timestamptz IS NULL OR start_time < %(to)s)
           AND (%(room)s::int IS NULL OR room_id = %(room)s)
           AND (%(engineer)s::int IS NULL OR engineer_id = %(engineer)s)
           AND (%(client)s::int IS NULL OR client_id = %(client)s)
           AND (%(project)s::int IS NULL OR project_id = %(project)s)
           AND (%(status)s::text IS NULL OR status = %(status)s)
         ORDER BY start_time
    """, params)


@router.post("/quote", response_model=schemas.BookingQuote)
def quote(payload: schemas.BookingCreate, db: DB, _: CurrentUser):
    """Preview the cost without saving anything."""
    return calculate_quote(
        db, client_id=payload.client_id, room_id=payload.room_id, engineer_id=payload.engineer_id,
        service_id=payload.service_id, start=ensure_aware(payload.start_time), end=ensure_aware(payload.end_time),
    )


@router.get("/{booking_id}", response_model=schemas.BookingRead)
def get_booking(booking_id: int, db: DB, _: CurrentUser):
    return _get_booking(db, booking_id)


@router.post("", response_model=schemas.BookingRead, status_code=status.HTTP_201_CREATED, dependencies=[Staff])
def create_booking(payload: schemas.BookingCreate, db: DB):
    data = payload.model_dump()
    data["start_time"], data["end_time"] = ensure_aware(data["start_time"]), ensure_aware(data["end_time"])
    if payload.project_id:
        get_or_404(db, "projects", payload.project_id, "Проект")
    calculate_quote(db, client_id=data["client_id"], room_id=data["room_id"], engineer_id=data["engineer_id"],
                    service_id=data["service_id"], start=data["start_time"], end=data["end_time"])
    if payload.status != "cancelled":
        check_conflicts(db, room_id=data["room_id"], engineer_id=data["engineer_id"],
                        start=data["start_time"], end=data["end_time"])
    # total_cost is filled by the bookings_set_cost trigger
    return _get_booking(db, q.insert(db, "bookings", data))


@router.patch("/{booking_id}", response_model=schemas.BookingRead)
def update_booking(booking_id: int, payload: schemas.BookingUpdate, db: DB, user: CurrentUser):
    booking = _get_booking(db, booking_id)
    data = payload.model_dump(exclude_unset=True)

    # Engineers may only move their own sessions through statuses.
    if user["role"] == "engineer":
        if set(data) - {"status", "notes"} or booking["engineer_id"] != user["engineer_id"]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Звукорежиссёр может менять только статус своих сессий")

    for key in ("start_time", "end_time"):
        if data.get(key) is not None:
            data[key] = ensure_aware(data[key])
    merged = {k: booking[k] for k in ("client_id", "room_id", "engineer_id", "service_id",
                                       "start_time", "end_time", "status")} | data
    if merged["end_time"] <= merged["start_time"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Время окончания должно быть позже времени начала")
    if data.get("project_id"):
        get_or_404(db, "projects", data["project_id"], "Проект")
    calculate_quote(db, client_id=merged["client_id"], room_id=merged["room_id"], engineer_id=merged["engineer_id"],
                    service_id=merged["service_id"], start=merged["start_time"], end=merged["end_time"])
    if merged["status"] != "cancelled":
        check_conflicts(db, room_id=merged["room_id"], engineer_id=merged["engineer_id"],
                        start=merged["start_time"], end=merged["end_time"], exclude_id=booking_id)
    q.update(db, "bookings", booking_id, data)
    return _get_booking(db, booking_id)


@router.delete("/{booking_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Staff])
def delete_booking(booking_id: int, db: DB):
    if not q.delete(db, "bookings", booking_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")
