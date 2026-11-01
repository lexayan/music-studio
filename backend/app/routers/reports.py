from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from .. import db as q
from .. import schemas
from ..config import settings
from ..deps import DB, CurrentUser
from .bookings import STUDIO_TZ

router = APIRouter(prefix="/api/reports", tags=["Отчёты"])


class Dashboard(BaseModel):
    clients_total: int
    active_projects: int
    bookings_today: int
    revenue_month: Decimal
    billed_month: Decimal
    total_debt: Decimal
    equipment_in_repair: int
    upcoming: list[schemas.BookingRead]


class MonthRevenue(BaseModel):
    month: str
    paid: Decimal
    billed: Decimal


class RoomUtilization(BaseModel):
    room_id: int
    room_name: str
    sessions: int
    hours: float
    utilization_percent: float
    revenue: Decimal


class EngineerLoad(BaseModel):
    engineer_id: int
    full_name: str
    sessions: int
    hours: float
    revenue: Decimal


class ClientBalance(BaseModel):
    client_id: int
    full_name: str
    stage_name: str | None
    billed: Decimal
    paid: Decimal
    debt: Decimal


DASHBOARD_SQL = """
SELECT
    (SELECT count(*) FROM clients) AS clients_total,
    (SELECT count(*) FROM projects WHERE status NOT IN ('completed', 'cancelled')) AS active_projects,
    (SELECT count(*) FROM bookings WHERE status <> 'cancelled'
        AND start_time < %(day)s::timestamptz + interval '1 day' AND end_time > %(day)s) AS bookings_today,
    (SELECT coalesce(sum(amount), 0) FROM payments WHERE paid_at >= %(month)s) AS revenue_month,
    (SELECT coalesce(sum(total_cost), 0) FROM bookings
      WHERE status = 'completed' AND start_time >= %(month)s) AS billed_month,
    (SELECT coalesce(sum(debt), 0) FROM v_client_balances WHERE debt > 0) AS total_debt,
    (SELECT count(*) FROM equipment WHERE status = 'repair') AS equipment_in_repair
"""

# Months without payments still appear thanks to generate_series.
REVENUE_SQL = """
WITH months AS (
    SELECT generate_series(%(first)s::date, %(last)s::date, interval '1 month')::date AS m
)
SELECT to_char(m, 'YYYY-MM') AS month,
       coalesce((SELECT sum(amount) FROM payments
                  WHERE date_trunc('month', timezone(%(tz)s, paid_at))::date = m), 0) AS paid,
       coalesce((SELECT sum(total_cost) FROM bookings
                  WHERE status = 'completed'
                    AND date_trunc('month', timezone(%(tz)s, start_time))::date = m), 0) AS billed
  FROM months ORDER BY m
"""


def _period(date_from: date | None, date_to: date | None) -> tuple[date, date, datetime, datetime]:
    today = datetime.now(STUDIO_TZ).date()
    date_from = date_from or today.replace(day=1)
    date_to = date_to or today
    return (
        date_from, date_to,
        datetime.combine(date_from, time.min, STUDIO_TZ),
        datetime.combine(date_to + timedelta(days=1), time.min, STUDIO_TZ),
    )


def _month_start(d: date, shift: int = 0) -> date:
    m = d.year * 12 + d.month - 1 + shift
    return date(m // 12, m % 12 + 1, 1)


@router.get("/dashboard", response_model=Dashboard)
def dashboard(db: DB, _: CurrentUser):
    now = datetime.now(STUDIO_TZ)
    stats = q.fetch_one(db, DASHBOARD_SQL, {
        "day": datetime.combine(now.date(), time.min, STUDIO_TZ),
        "month": datetime.combine(now.date().replace(day=1), time.min, STUDIO_TZ),
    })
    upcoming = q.fetch_all(db, """
        SELECT * FROM v_bookings WHERE status <> 'cancelled' AND end_time >= %s
         ORDER BY start_time LIMIT 8
    """, [now])
    return {**stats, "upcoming": upcoming}


@router.get("/revenue", response_model=list[MonthRevenue])
def revenue_by_month(db: DB, _: CurrentUser, months: int = Query(default=6, ge=1, le=36)):
    today = datetime.now(STUDIO_TZ).date()
    return q.fetch_all(db, REVENUE_SQL, {
        "first": _month_start(today, -(months - 1)), "last": _month_start(today), "tz": settings.studio_timezone,
    })


@router.get("/rooms", response_model=list[RoomUtilization])
def room_utilization(db: DB, _: CurrentUser, date_from: date | None = None, date_to: date | None = None):
    d_from, d_to, start, end = _period(date_from, date_to)
    available_hours = ((d_to - d_from).days + 1) * settings.work_hours_per_day
    rows = q.fetch_all(db, "SELECT * FROM rep_room_utilization(%s, %s, %s)", [start, end, available_hours])
    return [{**r, "utilization_percent": r["utilization_percent"] or 0} for r in rows]


@router.get("/engineers", response_model=list[EngineerLoad])
def engineer_load(db: DB, _: CurrentUser, date_from: date | None = None, date_to: date | None = None):
    _, _, start, end = _period(date_from, date_to)
    return q.fetch_all(db, "SELECT * FROM rep_engineer_load(%s, %s)", [start, end])


@router.get("/balances", response_model=list[ClientBalance])
def balances(db: DB, _: CurrentUser, only_debtors: bool = False):
    return q.fetch_all(db, """
        SELECT * FROM v_client_balances
         WHERE NOT %s OR debt > 0
         ORDER BY full_name
    """, [only_debtors])
