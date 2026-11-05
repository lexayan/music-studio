"""Create the database (if missing) and fill it with demo data.

Usage:  python -m app.seed            # create DB + schema + demo data (only if empty)
        python -m app.seed --reset    # drop the whole schema and re-seed
"""
import argparse
from datetime import date, datetime, time, timedelta

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from . import db
from .config import settings
from .routers.bookings import STUDIO_TZ
from .security import hash_password


def ensure_database() -> None:
    params = conninfo_to_dict(settings.dsn)
    name = params["dbname"]
    with psycopg.connect(make_conninfo(settings.dsn, dbname="postgres"), autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            print(f"Создана база данных {name}")


def at(day_offset: int, hour: int) -> datetime:
    return datetime.combine(date.today() + timedelta(days=day_offset), time(hour), STUDIO_TZ)


def seed_demo(conn: db.Conn) -> None:
    if db.fetch_value(conn, "SELECT count(*) FROM clients"):
        print("Демо-данные уже есть — пропускаю.")
        return
    add = lambda table, **data: db.insert(conn, table, data)  # noqa: E731

    eng = [
        add("engineers", full_name="Игорь Соколов", specialization="Запись и сведение",
            phone="+7 900 111-22-33", email="sokolov@soundstudio.ru", hourly_rate=50),
        add("engineers", full_name="Анна Лебедева", specialization="Мастеринг",
            phone="+7 900 222-33-44", email="lebedeva@soundstudio.ru", hourly_rate=65),
        add("engineers", full_name="Дмитрий Орлов", specialization="Саунд-дизайн, озвучка",
            phone="+7 900 333-44-55", email="orlov@soundstudio.ru", hourly_rate=40),
    ]
    rooms = [
        add("rooms", name="Зал A — Live", description="Большой зал для записи живых составов, барабаны",
            area_m2=45, capacity=8, hourly_rate=85),
        add("rooms", name="Зал B — Vocal", description="Вокальная кабина и контрольная комната",
            area_m2=18, capacity=3, hourly_rate=50),
        add("rooms", name="Зал C — Mix", description="Комната сведения и мастеринга",
            area_m2=20, capacity=2, hourly_rate=60),
    ]
    srv = [
        add("services", name="Запись", description="Звукозапись с инженером", price=0, unit="hour"),
        add("services", name="Сведение трека", description="Сведение одной композиции", price=270, unit="track"),
        add("services", name="Мастеринг трека", description="Мастеринг одной композиции", price=135, unit="track"),
        add("services", name="Аранжировка", description="Аранжировка под ключ", price=500, unit="fixed"),
        add("services", name="Репетиция", description="Аренда зала для репетиции", price=0, unit="hour"),
    ]
    cl = [
        add("clients", full_name="Петров Алексей Викторович", stage_name="Lexa P", phone="+7 911 000-11-22",
            email="lexa@example.com", discount_percent=10),
        add("clients", full_name="Группа «Северный ветер»", stage_name="Северный ветер", phone="+7 912 000-22-33",
            email="band@example.com", discount_percent=5, notes="Постоянные клиенты, репетиции по средам"),
        add("clients", full_name="Смирнова Мария Олеговна", stage_name="MARI", phone="+7 913 000-33-44",
            email="mari@example.com"),
        add("clients", full_name="ООО «Медиа Продакшн»", phone="+7 495 000-44-55", email="office@media.example",
            notes="Озвучка рекламных роликов, оплата по счёту"),
    ]

    for name, category, serial, room, status, bought, price in [
        ("Neumann U87 Ai", "Микрофон", "NU87-0001", rooms[1], "available", date(2023, 3, 10), 10700),
        ("Shure SM57", "Микрофон", "SM57-0042", rooms[0], "available", None, 400),
        ("Universal Audio Apollo x8", "Аудиоинтерфейс", "UA-X8-777", rooms[0], "in_use", None, 9700),
        ("Yamaha HS8 (пара)", "Мониторы", "HS8-2211", rooms[2], "available", None, 2200),
        ("Pearl Masters (ударная установка)", "Инструмент", "PRL-5501", rooms[0], "available", None, 7000),
        ("Avalon VT-737sp", "Преамп", "AV737-19", None, "repair", None, 8700),
    ]:
        add("equipment", name=name, category=category, serial_number=serial, room_id=room,
            status=status, purchase_date=bought, price=price)

    today = date.today()
    prj = [
        add("projects", title="EP «Огни города»", client_id=cl[0], engineer_id=eng[0], genre="Поп",
            status="in_progress", start_date=today - timedelta(days=20), deadline=today + timedelta(days=30)),
        add("projects", title="Альбом «Тайга»", client_id=cl[1], engineer_id=eng[0], genre="Рок",
            status="mixing", start_date=today - timedelta(days=60), deadline=today + timedelta(days=14)),
        add("projects", title="Сингл «Луна»", client_id=cl[2], engineer_id=eng[1], genre="R&B",
            status="planned", deadline=today + timedelta(days=45)),
    ]
    for project, position, title, duration, status in [
        (prj[0], 1, "Огни города", 212, "mixing"), (prj[0], 2, "Ночной трамвай", 185, "recording"),
        (prj[0], 3, "Окна", None, "recording"), (prj[1], 1, "Тайга", 301, "mixing"),
        (prj[1], 2, "Река", 254, "mastering"), (prj[2], 1, "Луна", None, "recording"),
    ]:
        add("tracks", project_id=project, position=position, title=title, duration_sec=duration, status=status)

    bookings = []
    # (client, room, engineer, service, project, day, start_hour, hours, status); cost comes from the trigger
    for ci, ri, ei, si, pi, day, hour, hours, status in [
        (0, 1, 0, 0, 0, -14, 12, 3, "completed"), (1, 0, 0, 0, 1, -10, 14, 5, "completed"),
        (1, 0, None, 4, None, -7, 18, 3, "completed"), (3, 1, 2, 0, None, -5, 11, 2, "completed"),
        (1, 2, 0, 1, 1, -3, 12, 4, "completed"), (0, 1, 0, 0, 0, -1, 15, 3, "completed"),
        (2, 1, 1, 0, 2, 0, 12, 2, "confirmed"), (1, 0, None, 4, None, 0, 18, 3, "confirmed"),
        (0, 2, 0, 1, 0, 1, 13, 4, "scheduled"), (1, 2, 1, 2, 1, 2, 11, 3, "scheduled"),
        (3, 1, 2, 0, None, 3, 10, 2, "scheduled"), (2, 1, 1, 0, 2, 5, 14, 3, "scheduled"),
    ]:
        bookings.append(add(
            "bookings", client_id=cl[ci], room_id=rooms[ri], engineer_id=eng[ei] if ei is not None else None,
            service_id=srv[si], project_id=prj[pi] if pi is not None else None,
            start_time=at(day, hour), end_time=at(day, hour + hours), status=status,
        ))
    cost = lambda booking_id: db.fetch_value(conn, "SELECT total_cost FROM bookings WHERE id = %s", [booking_id])  # noqa: E731

    add("payments", client_id=cl[0], booking_id=bookings[0], amount=cost(bookings[0]), method="card", paid_at=at(-14, 15))
    add("payments", client_id=cl[1], booking_id=bookings[1], amount=500, method="cash", paid_at=at(-10, 19),
        comment="Частичная оплата")
    add("payments", client_id=cl[1], booking_id=bookings[2], amount=cost(bookings[2]), method="cash", paid_at=at(-7, 21))
    add("payments", client_id=cl[3], booking_id=bookings[3], amount=cost(bookings[3]), method="transfer",
        paid_at=at(-4, 10), comment="Оплата по счёту №17")
    add("payments", client_id=cl[2], amount=170, method="card", paid_at=at(-2, 12), comment="Предоплата за сингл")

    add("users", username="manager", full_name="Ольга Менеджер", role="manager",
        hashed_password=hash_password("manager123"))
    add("users", username="sokolov", full_name="Игорь Соколов", role="engineer", engineer_id=eng[0],
        hashed_password=hash_password("engineer123"))
    add("users", username="lexa", full_name="Петров Алексей Викторович", role="client", client_id=cl[0],
        hashed_password=hash_password("client123"))
    print("Демо-данные загружены.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="удалить схему целиком и заполнить заново")
    args = parser.parse_args()

    ensure_database()
    if args.reset:
        with db.connect() as conn:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    from .main import init_db  # creates the schema and the admin account
    init_db()
    with db.connect() as conn:
        seed_demo(conn)


if __name__ == "__main__":
    main()
