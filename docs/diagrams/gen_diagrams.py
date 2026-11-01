"""Generate the note's diagrams as SVG and render them to PNG with headless Edge.

Usage: python gen_diagrams.py  (writes ../img/*.svg and ../img/*.png)
"""
import math
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageChops

OUT = Path(__file__).resolve().parent.parent / "img"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FONT = "Times New Roman"


class Svg:
    def __init__(self, w: int, h: int):
        self.w, self.h, self.items = w, h, []

    def add(self, s: str):
        self.items.append(s)

    def text(self, x, y, s, size=16, anchor="middle", bold=False, italic=False, underline=False):
        style = (" font-weight='bold'" if bold else "") + (" font-style='italic'" if italic else "") \
            + (" text-decoration='underline'" if underline else "")
        self.add(f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' "
                 f"dominant-baseline='middle'{style}>{escape(s)}</text>")

    def rect(self, x, y, w, h, rx=0, fill="white", dash=False, sw=1.6):
        d = " stroke-dasharray='8 5'" if dash else ""
        self.add(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' stroke='black' stroke-width='{sw}'{d}/>")

    def line(self, pts, dash=False, arrow=None, sw=1.4):
        d = " stroke-dasharray='7 5'" if dash else ""
        m = {"open": " marker-end='url(#open)'", "tri": " marker-end='url(#tri)'", "solid": " marker-end='url(#solid)'"}.get(arrow, "")
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.add(f"<polyline points='{p}' fill='none' stroke='black' stroke-width='{sw}'{d}{m}/>")

    def ellipse(self, cx, cy, rx, ry):
        self.add(f"<ellipse cx='{cx}' cy='{cy}' rx='{rx}' ry='{ry}' fill='white' stroke='black' stroke-width='1.4'/>")

    def polygon(self, pts):
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.add(f"<polygon points='{p}' fill='white' stroke='black' stroke-width='1.6'/>")

    def render(self) -> str:
        defs = """<defs>
<marker id='open' viewBox='0 0 12 12' refX='11' refY='6' markerWidth='12' markerHeight='12' orient='auto'>
  <path d='M0,0 L11,6 L0,12' fill='none' stroke='black' stroke-width='1.4'/></marker>
<marker id='tri' viewBox='0 0 14 14' refX='13' refY='7' markerWidth='14' markerHeight='14' orient='auto'>
  <path d='M0,0 L13,7 L0,14 z' fill='white' stroke='black' stroke-width='1.3'/></marker>
<marker id='solid' viewBox='0 0 12 12' refX='11' refY='6' markerWidth='10' markerHeight='10' orient='auto'>
  <path d='M0,0 L11,6 L0,12 z' fill='black'/></marker>
</defs>"""
        return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' "
                f"viewBox='0 0 {self.w} {self.h}' font-family='{FONT}'>"
                f"<rect width='100%' height='100%' fill='white'/>{defs}{''.join(self.items)}</svg>")


def save(svg: Svg, name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    src = OUT / f"{name}.svg"
    png = OUT / f"{name}.png"
    src.write_text(svg.render(), encoding="utf-8")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={svg.w},{svg.h}", "--force-device-scale-factor=2",
                    f"--screenshot={png}", src.as_uri()], check=True, capture_output=True, timeout=60)
    img = Image.open(png).convert("RGB")
    bbox = ImageChops.difference(img, Image.new("RGB", img.size, "white")).getbbox()
    if bbox:
        pad = 12
        img = img.crop((max(bbox[0] - pad, 0), max(bbox[1] - pad, 0),
                        min(bbox[2] + pad, img.width), min(bbox[3] + pad, img.height)))
    img.save(png, dpi=(200, 200))
    print("saved", png.name, img.size)


# ---------------------------------------------------------------- tables (logical/physical)

ROW = 26
HEAD = 34


class Table:
    def __init__(self, svg, x, y, w, title, rows):
        self.x, self.y, self.w, self.title, self.rows = x, y, w, title, rows
        self.h = HEAD + ROW * len(rows) + 6
        svg.rect(x, y, w, self.h)
        svg.add(f"<rect x='{x}' y='{y}' width='{w}' height='{HEAD}' fill='#e8e8e8' stroke='black' stroke-width='1.6'/>")
        svg.text(x + w / 2, y + HEAD / 2 + 1, title, 17, bold=True)
        for i, (key, label) in enumerate(rows):
            ry = y + HEAD + ROW * i + ROW / 2 + 3
            if key:
                svg.text(x + 10, ry, key, 13, anchor="start", bold=True)
            svg.text(x + 50, ry, label, 15, anchor="start", underline=(key == "PK"))

    def row_y(self, i):
        return self.y + HEAD + ROW * i + ROW / 2 + 3

    def left(self, i):
        return (self.x, self.row_y(i))

    def right(self, i):
        return (self.x + self.w, self.row_y(i))


def connector(svg, start, steps, end, one_at_end=True):
    """Orthogonal line: start -> steps ('x', v) / ('y', v) -> end. Labels 'М' at start (child), '1' at end."""
    pts = [start]
    x, y = start
    for axis, v in steps:
        x, y = (v, y) if axis == "x" else (x, v)
        pts.append((x, y))
    # finish orthogonally: vertical to the target row, then horizontal into the box side
    pts += [(x, end[1]), end]
    svg.line(pts)
    # cardinality marks a little away from the boxes
    def mark(p, q, s):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) or 1
        x, y = p[0] + dx / L * 14 + (0 if dx else 10), p[1] + dy / L * 14 - (10 if dx else 0)
        placed = svg.__dict__.setdefault("marks", [])
        if any(abs(x - px) < 18 and abs(y - py) < 18 for px, py in placed):
            return  # several relations meet at one key: one label is enough
        placed.append((x, y))
        svg.text(x, y, s, 15, bold=True)
    mark(pts[0], pts[1], "М")
    mark(pts[-1], pts[-2], "1")


def schema_diagram(name, physical: bool):
    if physical:
        T = {
            "users": ("users", [("PK", "id: serial"), ("", "username: varchar(50) UQ"), ("", "full_name: varchar(150)"),
                                ("", "hashed_password: varchar(255)"), ("", "role: varchar(20)"), ("", "is_active: boolean"),
                                ("FK", "engineer_id: integer"), ("", "created_at: timestamptz")]),
            "engineers": ("engineers", [("PK", "id: serial"), ("", "full_name: varchar(150)"), ("", "specialization: varchar(100)"),
                                        ("", "phone: phone_number"), ("", "email: email_address"), ("", "hourly_rate: money_amount"),
                                        ("", "is_active: boolean")]),
            "projects": ("projects", [("PK", "id: serial"), ("", "title: varchar(200)"), ("FK", "client_id: integer"),
                                      ("FK", "engineer_id: integer"), ("", "genre: varchar(80)"), ("", "status: varchar(20)"),
                                      ("", "start_date: date"), ("", "deadline: date"), ("", "notes: text")]),
            "tracks": ("tracks", [("PK", "id: serial"), ("FK", "project_id: integer"), ("", "position: integer"),
                                  ("", "title: varchar(200)"), ("", "duration_sec: integer"), ("", "status: varchar(20)")]),
            "bookings": ("bookings", [("PK", "id: serial"), ("FK", "client_id: integer"), ("FK", "room_id: integer"),
                                      ("FK", "engineer_id: integer"), ("FK", "service_id: integer"), ("FK", "project_id: integer"),
                                      ("", "start_time: timestamptz"), ("", "end_time: timestamptz"), ("", "status: varchar(20)"),
                                      ("", "total_cost: money_amount"), ("", "notes: text"), ("", "created_at: timestamptz")]),
            "payments": ("payments", [("PK", "id: serial"), ("FK", "client_id: integer"), ("FK", "booking_id: integer"),
                                      ("", "amount: numeric(12,2)"), ("", "method: varchar(20)"), ("", "paid_at: timestamptz"),
                                      ("", "comment: text")]),
            "clients": ("clients", [("PK", "id: serial"), ("", "full_name: varchar(150)"), ("", "stage_name: varchar(150)"),
                                    ("", "phone: phone_number"), ("", "email: email_address"), ("", "discount_percent: integer"),
                                    ("", "notes: text"), ("", "created_at: timestamptz")]),
            "services": ("services", [("PK", "id: serial"), ("", "name: varchar(150) UQ"), ("", "description: text"),
                                      ("", "price: money_amount"), ("", "unit: varchar(20)"), ("", "is_active: boolean")]),
            "rooms": ("rooms", [("PK", "id: serial"), ("", "name: varchar(100) UQ"), ("", "description: text"),
                                ("", "area_m2: integer"), ("", "capacity: integer"), ("", "hourly_rate: money_amount"),
                                ("", "is_active: boolean")]),
            "equipment": ("equipment", [("PK", "id: serial"), ("", "name: varchar(150)"), ("", "category: varchar(50)"),
                                        ("", "serial_number: varchar(100) UQ"), ("FK", "room_id: integer"),
                                        ("", "status: varchar(20)"), ("", "purchase_date: date"), ("", "price: money_amount")]),
        }
        width = 330
    else:
        T = {
            "users": ("Пользователь", [("PK", "Код пользователя"), ("", "Логин"), ("", "ФИО"), ("", "Хеш пароля"),
                                       ("", "Роль"), ("", "Активен"), ("FK", "Код звукорежиссёра"), ("", "Дата создания")]),
            "engineers": ("Звукорежиссёр", [("PK", "Код звукорежиссёра"), ("", "ФИО"), ("", "Специализация"),
                                            ("", "Телефон"), ("", "E-mail"), ("", "Ставка в час"), ("", "Работает")]),
            "projects": ("Проект", [("PK", "Код проекта"), ("", "Название"), ("FK", "Код клиента"),
                                    ("FK", "Код звукорежиссёра"), ("", "Жанр"), ("", "Этап"), ("", "Дата начала"),
                                    ("", "Дедлайн"), ("", "Примечания")]),
            "tracks": ("Трек", [("PK", "Код трека"), ("FK", "Код проекта"), ("", "Позиция"), ("", "Название"),
                                ("", "Длительность"), ("", "Этап")]),
            "bookings": ("Бронирование", [("PK", "Код брони"), ("FK", "Код клиента"), ("FK", "Код зала"),
                                          ("FK", "Код звукорежиссёра"), ("FK", "Код услуги"), ("FK", "Код проекта"),
                                          ("", "Начало"), ("", "Окончание"), ("", "Статус"), ("", "Стоимость"),
                                          ("", "Примечание"), ("", "Дата создания")]),
            "payments": ("Оплата", [("PK", "Код оплаты"), ("FK", "Код клиента"), ("FK", "Код брони"), ("", "Сумма"),
                                    ("", "Способ оплаты"), ("", "Дата оплаты"), ("", "Комментарий")]),
            "clients": ("Клиент", [("PK", "Код клиента"), ("", "ФИО / название"), ("", "Сценическое имя"),
                                   ("", "Телефон"), ("", "E-mail"), ("", "Скидка, %"), ("", "Примечания"),
                                   ("", "Дата регистрации")]),
            "services": ("Услуга", [("PK", "Код услуги"), ("", "Название"), ("", "Описание"), ("", "Цена"),
                                    ("", "Единица тарификации"), ("", "Активна")]),
            "rooms": ("Зал", [("PK", "Код зала"), ("", "Название"), ("", "Описание"), ("", "Площадь"),
                              ("", "Вместимость"), ("", "Цена в час"), ("", "Доступен")]),
            "equipment": ("Оборудование", [("PK", "Код оборудования"), ("", "Наименование"), ("", "Категория"),
                                           ("", "Серийный номер"), ("FK", "Код зала"), ("", "Состояние"),
                                           ("", "Дата покупки"), ("", "Стоимость")]),
        }
        width = 290

    gap = 110
    cx = [40 + i * (width + gap) for i in range(5)]
    svg = Svg(cx[4] + width + 40, 1060)
    t = {}
    t["users"] = Table(svg, cx[0], 40, width, *T["users"])
    t["tracks"] = Table(svg, cx[0], 600, width, *T["tracks"])
    t["engineers"] = Table(svg, cx[1], 40, width, *T["engineers"])
    t["projects"] = Table(svg, cx[1], 600, width, *T["projects"])
    t["bookings"] = Table(svg, cx[2], 40, width, *T["bookings"])
    t["payments"] = Table(svg, cx[2], 470 + 120, width, *T["payments"])
    t["clients"] = Table(svg, cx[3], 40, width, *T["clients"])
    t["services"] = Table(svg, cx[3], 340, width, *T["services"])
    t["rooms"] = Table(svg, cx[3], 600, width, *T["rooms"])
    t["equipment"] = Table(svg, cx[4], 600, width, *T["equipment"])

    ch = [cx[i] + width + gap / 2 for i in range(4)]  # vertical channels between columns
    b, p = t["bookings"], t["payments"]
    # users.engineer_id -> engineers.id
    connector(svg, t["users"].right(6), [("x", ch[0] - 15)], t["engineers"].left(0))
    # tracks.project_id -> projects.id
    connector(svg, t["tracks"].right(1), [("x", ch[0] - 15)], t["projects"].left(0))
    # projects.engineer_id -> engineers.id (same column, right channel)
    connector(svg, t["projects"].right(3), [("x", ch[1] - 30)], t["engineers"].right(0))
    # bookings -> engineers, projects (left)
    connector(svg, b.left(3), [("x", ch[1] - 10)], t["engineers"].right(1) if False else (cx[1] + width, t["engineers"].row_y(0) + 8))
    connector(svg, b.left(5), [("x", ch[1] + 10)], t["projects"].right(0))
    # bookings -> clients, services, rooms (right)
    connector(svg, b.right(1), [("x", ch[2] - 20)], t["clients"].left(0))
    connector(svg, b.right(4), [("x", ch[2])], t["services"].left(0))
    connector(svg, b.right(2), [("x", ch[2] + 20)], t["rooms"].left(0))
    # payments -> bookings (same column, left side)
    connector(svg, p.left(2), [("x", cx[2] - 25)], (cx[2], b.row_y(0) + 8))
    # payments -> clients
    connector(svg, p.right(1), [("x", ch[2] + 35)], (cx[3], t["clients"].row_y(0) + 8))
    # projects.client_id -> clients.id: through the gap between bookings and payments
    gap_y = (b.y + b.h + p.y) / 2
    connector(svg, t["projects"].right(2), [("x", ch[1] + 30), ("y", gap_y), ("x", ch[2] - 35)],
              (cx[3], t["clients"].row_y(0) - 8))
    # equipment.room_id -> rooms.id
    connector(svg, t["equipment"].left(4), [("x", ch[3])], t["rooms"].right(0))
    svg.h = max(tb.y + tb.h for tb in t.values()) + 40
    save(svg, name)


# ---------------------------------------------------------------- ER (Chen)

def er_chen():
    svg = Svg(1900, 1250)
    ent = {}

    def entity(key, x, y, label, attrs):
        w, h = 190, 56
        svg.rect(x - w / 2, y - h / 2, w, h, sw=2)
        svg.text(x, y, label, 19, bold=True)
        ent[key] = (x, y)
        for ax, ay, a, k in attrs:
            svg.line([(x, y), (x + ax, y + ay)], sw=1.1)
            rw = max(58, len(a) * 5.6)
            svg.ellipse(x + ax, y + ay, rw, 22)
            svg.text(x + ax, y + ay, a, 15, underline=k)
        svg.rect(x - w / 2, y - h / 2, w, h, sw=2)  # redraw on top of attribute lines
        svg.text(x, y, label, 19, bold=True)

    def rel(a, b, label, ca, cb, at=None):
        (x1, y1), (x2, y2) = ent[a], ent[b]
        mx, my = at or ((x1 + x2) / 2, (y1 + y2) / 2)
        svg.line([(x1, y1), (mx, my)])
        svg.line([(mx, my), (x2, y2)])
        dw, dh = max(80, len(label) * 6.2), 38
        svg.polygon([(mx - dw, my), (mx, my - dh), (mx + dw, my), (mx, my + dh)])
        svg.text(mx, my, label, 16, italic=True)
        for (ex, ey), c in (((x1, y1), ca), ((x2, y2), cb)):
            dx, dy = mx - ex, my - ey
            L = math.hypot(dx, dy)
            svg.text(ex + dx / L * 120, ey + dy / L * 120 - 12, c, 17, bold=True)

    # relationships first so entities/attributes are drawn above the lines
    pos = {"client": (950, 170), "booking": (950, 640), "room": (1600, 640), "engineer": (300, 640),
           "service": (1600, 1080), "project": (300, 1080), "track": (300, 1250 - 60),
           "payment": (1600, 170), "equipment": (1600, 1080), "user": (300, 170)}
    pos.update({"service": (950, 1100), "equipment": (1600, 1100), "track": (120, 1100), "project": (520, 1100)})
    ent.update(pos)
    rel("client", "booking", "оформляет", "1", "М")
    rel("room", "booking", "занят в", "1", "М")
    rel("engineer", "booking", "проводит", "1", "М")
    rel("service", "booking", "оказывается в", "1", "М")
    rel("project", "booking", "включает", "1", "М", at=(735, 870))
    rel("client", "project", "заказывает", "1", "М", at=(520, 420))
    rel("project", "track", "состоит из", "1", "М")
    rel("engineer", "project", "ведёт", "1", "М", at=(410, 870))
    rel("client", "payment", "вносит", "1", "М")
    rel("booking", "payment", "оплачивается", "1", "М", at=(1290, 420))
    rel("room", "equipment", "оснащён", "1", "М")
    rel("user", "engineer", "является", "0..1", "1")

    entity("client", *pos["client"], "Клиент", [(-170, -90, "Код клиента", True), (0, -105, "ФИО", False),
                                                  (170, -90, "Скидка", False), (-230, 0, "Телефон", False)])
    entity("booking", *pos["booking"], "Бронирование", [(-200, -70, "Код брони", True), (210, -75, "Начало", False),
                                                        (210, 75, "Окончание", False), (-190, 85, "Стоимость", False),
                                                        (0, 105, "Статус", False)])
    entity("room", *pos["room"], "Зал", [(160, -70, "Код зала", True), (195, 0, "Название", False),
                                         (160, 70, "Цена в час", False)])
    entity("engineer", *pos["engineer"], "Звукорежиссёр", [(-170, -75, "Код", True), (-215, 0, "ФИО", False),
                                                           (-170, 75, "Ставка", False)])
    entity("service", *pos["service"], "Услуга", [(-150, 70, "Код услуги", True), (0, 95, "Цена", False),
                                                  (150, 70, "Единица", False)])
    entity("project", *pos["project"], "Проект", [(0, 95, "Код проекта", True), (-150, 80, "Название", False)])
    entity("track", *pos["track"], "Трек", [(-60, 95, "Код трека", True), (90, 95, "Название", False)])
    entity("payment", *pos["payment"], "Оплата", [(170, -70, "Код оплаты", True), (200, 10, "Сумма", False),
                                                  (150, 80, "Дата", False)])
    entity("equipment", *pos["equipment"], "Оборудование", [(-40, 100, "Код", True), (150, 90, "Серийный №", False),
                                                            (210, 0, "Состояние", False)])
    entity("user", *pos["user"], "Пользователь", [(-170, -70, "Логин", True), (0, -100, "Роль", False),
                                                  (170, -70, "Пароль", False)])
    svg.h = 1240
    save(svg, "er_chen")


# ---------------------------------------------------------------- architecture

def architecture():
    svg = Svg(1640, 560)
    cols = [
        (40, "Клиентская часть", ["Веб-браузер", "React 18 + TypeScript (SPA)", "React Router — страницы", "fetch API, JWT в localStorage"]),
        (610, "Сервер приложений", ["FastAPI (ASGI, Uvicorn)", "Маршрутизаторы REST API", "Pydantic — проверка данных",
                                    "JWT + bcrypt — авторизация", "psycopg 3 — SQL-запросы"]),
        (1180, "Сервер баз данных", ["СУБД PostgreSQL 15", "Таблицы и домены", "Ограничения целостности",
                                     "Представления", "Функции и триггеры PL/pgSQL"]),
    ]
    for x, title, lines in cols:
        svg.rect(x, 40, 420, 470, rx=12, sw=2)
        svg.text(x + 210, 80, title, 22, bold=True)
        svg.line([(x + 20, 105), (x + 400, 105)], sw=1)
        for i, s in enumerate(lines):
            svg.rect(x + 30, 130 + i * 72, 360, 52, rx=6, fill="#f2f2f2", sw=1.2)
            svg.text(x + 210, 156 + i * 72, s, 17)
    for x1, x2, label in ((460, 610, "HTTP / JSON"), (1030, 1180, "SQL, TCP 5432")):
        svg.line([(x1, 260), (x2, 260)], arrow="solid", sw=1.8)
        svg.line([(x2, 300), (x1, 300)], arrow="solid", sw=1.8)
        svg.text((x1 + x2) / 2, 235, label, 15, italic=True)
    save(svg, "architecture")


# ---------------------------------------------------------------- use cases

def use_cases():
    svg = Svg(1500, 1120)

    def actor(x, y, label):
        svg.add(f"<circle cx='{x}' cy='{y - 50}' r='16' fill='white' stroke='black' stroke-width='1.6'/>")
        svg.line([(x, y - 34), (x, y + 10)], sw=1.6)
        svg.line([(x - 26, y - 18), (x + 26, y - 18)], sw=1.6)
        svg.line([(x - 22, y + 45), (x, y + 10), (x + 22, y + 45)], sw=1.6)
        svg.text(x, y + 70, label, 18)

    svg.rect(300, 30, 900, 960, sw=1.8)
    svg.text(750, 58, "АИС «Музыкальная студия»", 20, bold=True)
    uc = {}

    def case(key, x, y, label, w=170):
        svg.ellipse(x, y, w, 30)
        svg.text(x, y, label, 16)
        uc[key] = (x, y, w)

    rows = [
        ("login", "Войти в систему"), ("dashboard", "Просмотреть сводку"),
        ("schedule", "Просмотреть расписание"), ("status", "Изменить статус сессии"),
        ("tracks", "Изменить этап трека"), ("book", "Создать / изменить бронь"),
        ("ref", "Вести справочники"), ("projects", "Вести проекты и треки"),
        ("pay", "Зарегистрировать оплату"), ("reports", "Сформировать отчёты"),
        ("users", "Управлять пользователями"),
    ]
    for i, (k, label) in enumerate(rows):
        case(k, 640, 110 + i * 78, label)
    case("check", 1040, 500, "Проверить занятость", 140)
    case("quote", 1040, 600, "Рассчитать стоимость", 140)

    actors = {"eng": (120, 260, "Звукорежиссёр"), "mgr": (120, 640, "Менеджер"), "adm": (1370, 820, "Администратор")}
    for x, y, label in actors.values():
        actor(x, y, label)
    links = {"eng": ["login", "dashboard", "schedule", "status", "tracks"],
             "mgr": ["login", "dashboard", "schedule", "status", "book", "ref", "projects", "pay", "reports"],
             "adm": ["users"]}
    for a, cases in links.items():
        ax, ay, _ = actors[a]
        for c in cases:
            x, y, w = uc[c]
            sx = ax + (40 if ax < x else -40)
            svg.line([(sx, ay - 18), (x - w if ax < x else x + w, y)], sw=1.1)
    # administrator inherits manager
    svg.line([(1370, 905), (1370, 1050), (120, 1050), (120, 728)], arrow="tri", sw=1.3)
    svg.text(750, 1072, "Администратор наследует возможности менеджера", 15, italic=True)
    for target in ("check", "quote"):
        x, y, w = uc["book"]
        tx, ty, tw = uc[target]
        svg.line([(x + w, y), (tx - tw, ty)], dash=True, arrow="open")
        svg.text((x + w + tx - tw) / 2 + 10, (y + ty) / 2 - 14, "«include»", 14, italic=True)
    save(svg, "use_cases")


# ---------------------------------------------------------------- classes

def classes():
    svg = Svg(1780, 1180)
    boxes = {}

    def cls(key, x, y, w, name, attrs, methods, stereo=None):
        h = 40 + (24 if stereo else 0) + 22 * max(len(attrs), 1) + 22 * max(len(methods), 1) + 18
        svg.rect(x, y, w, h, sw=1.6)
        ty = y + 22
        if stereo:
            svg.text(x + w / 2, ty, f"«{stereo}»", 14, italic=True)
            ty += 22
        svg.text(x + w / 2, ty, name, 17, bold=True)
        y1 = ty + 18
        svg.line([(x, y1), (x + w, y1)], sw=1.2)
        for i, a in enumerate(attrs):
            svg.text(x + 10, y1 + 14 + i * 22, a, 14, anchor="start")
        y2 = y1 + 22 * max(len(attrs), 1) + 6
        svg.line([(x, y2), (x + w, y2)], sw=1.2)
        for i, m in enumerate(methods):
            svg.text(x + 10, y2 + 14 + i * 22, m, 14, anchor="start")
        boxes[key] = (x, y, w, h)

    cls("settings", 40, 40, 360, "Settings", ["+database_url: str", "+secret_key: str", "+studio_timezone: str",
                                               "+work_hours_per_day: int"], ["+dsn(): str"], "config")
    cls("db", 40, 330, 360, "Database", [], ["+connect(): Connection", "+get_db(): Connection", "+fetch_all(sql, params): list",
                                              "+fetch_one(sql, params): dict", "+insert(table, data): int",
                                              "+update(table, id, data): int", "+delete(table, id): int"], "module db")
    cls("auth", 470, 40, 380, "Security / Deps", [], ["+hash_password(p): str", "+verify_password(p, h): bool",
                                                      "+create_access_token(sub, role): str", "+get_current_user(token): dict",
                                                      "+require_roles(*roles)"], "module")
    cls("crud", 470, 720, 380, "CrudRouter", ["-table: str", "-source: str", "-search_fields: tuple"],
        ["+list_items(q, skip, limit)", "+get_item(id)", "+create_item(payload)", "+update_item(id, payload)",
         "+delete_item(id)"], "factory")
    cls("bookings", 920, 40, 420, "BookingsRouter", [], ["+list_bookings(filters): list", "+quote(payload): BookingQuote",
                                                          "+create_booking(payload): BookingRead",
                                                          "+update_booking(id, payload): BookingRead",
                                                          "-calculate_quote(...): dict", "-check_conflicts(...)",
                                                          "-ensure_aware(dt): datetime"], "router")
    cls("projects", 920, 400, 420, "ProjectsRouter", [], ["+list_projects(q, status, client_id)", "+create_project(payload)",
                                                           "+update_project(id, payload)", "+add_track(id, payload)",
                                                           "+update_track(id, tid, payload)"], "router")
    cls("reports", 920, 720, 420, "ReportsRouter", [], ["+dashboard(): Dashboard", "+revenue_by_month(months)",
                                                         "+room_utilization(from, to)", "+engineer_load(from, to)",
                                                         "+balances(only_debtors)"], "router")
    cls("bcreate", 1410, 40, 330, "BookingCreate", ["+client_id: int", "+room_id: int", "+engineer_id: int | None",
                                                     "+service_id: int | None", "+start_time: datetime",
                                                     "+end_time: datetime", "+status: BookingStatus"],
        ["+check_times()"], "Pydantic")
    cls("bread", 1410, 400, 330, "BookingRead", ["+id: int", "+total_cost: Decimal", "+client: ClientRef",
                                                  "+room: RoomRef", "+engineer: EngineerRef | None"], [], "Pydantic")
    cls("quote", 1410, 690, 330, "BookingQuote", ["+hours: float", "+room_cost: Decimal", "+engineer_cost: Decimal",
                                                   "+service_cost: Decimal", "+total_cost: Decimal"], [], "Pydantic")
    cls("errors", 40, 720, 360, "ErrorHandlers", ["+CONSTRAINT_MESSAGES: dict"],
        ["+integrity_error_handler(req, exc)", "+check_error_handler(req, exc)"], "module")

    def anchor(key, side, dy=0):
        x, y, w, h = boxes[key]
        return {"r": (x + w, y + h / 2 + dy), "l": (x, y + h / 2 + dy), "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[side]

    def dep(a, b, side_a="r", side_b="l", label=None, via=None, dy_b=0):
        pa, pb = anchor(a, side_a), anchor(b, side_b, dy_b)
        pts = [pa]
        if via is not None:  # route through a vertical bus at x = via
            pts += [(via, pa[1]), (via, pb[1])]
        pts.append(pb)
        svg.line(pts, dash=True, arrow="open")
        if label:
            svg.text((pa[0] + pb[0]) / 2 + 30, (pa[1] + pb[1]) / 2, label, 13, italic=True)

    dep("db", "settings", "t", "b", "«use»")
    db_y = boxes["db"][1] + boxes["db"][3] / 2
    for i, r in enumerate(("bookings", "projects", "reports")):
        dep(r, "db", "l", "r", via=890 - i * 12, dy_b=-30 + i * 22)
    dep("crud", "db", "l", "r", via=440, dy_b=40)
    dep("crud", "auth", "t", "b")
    dep("bookings", "auth", "l", "r", dy_b=-40) if False else None
    for t in ("bcreate", "bread", "quote"):
        dep("bookings", t, "r", "l", via=1375)
    dep("errors", "db", "t", "b")
    svg.h = max(y + h for _, y, _, h in boxes.values()) + 40
    save(svg, "classes")


# ---------------------------------------------------------------- algorithm (ГОСТ 19.701)

def algorithm():
    svg = Svg(1180, 1580)
    cx, w, h = 470, 380, 70

    def term(y, s):
        svg.rect(cx - 150, y, 300, 56, rx=28, sw=1.8)
        svg.text(cx, y + 28, s, 17)
        return y + 56

    def proc(y, s, x=cx, width=w):
        svg.rect(x - width / 2, y, width, h, sw=1.8)
        lines = s.split("\n")
        for i, line in enumerate(lines):
            svg.text(x, y + h / 2 + (i - (len(lines) - 1) / 2) * 20, line, 16)
        return y + h

    def io(y, s):
        k = 25
        svg.polygon([(cx - w / 2 + k, y), (cx + w / 2 + k, y), (cx + w / 2 - k, y + h), (cx - w / 2 - k, y + h)])
        for i, line in enumerate(s.split("\n")):
            svg.text(cx, y + h / 2 + (i - (len(s.split(chr(10))) - 1) / 2) * 20, line, 16)
        return y + h

    def dec(y, s):
        dw, dh = 200, 60
        svg.polygon([(cx - dw, y + dh), (cx, y), (cx + dw, y + dh), (cx, y + 2 * dh)])
        for i, line in enumerate(s.split("\n")):
            svg.text(cx, y + dh + (i - (len(s.split(chr(10))) - 1) / 2) * 19, line, 15)
        return y + 2 * dh

    def down(y1, y2):
        svg.line([(cx, y1), (cx, y2)], arrow="solid")

    exits = []

    def side_exit(y_dec, label, _):
        # "да" branch to the right into an error block; its line to "Конец" is drawn at the end
        x0 = cx + 200
        svg.line([(x0, y_dec + 60), (x0 + 120, y_dec + 60)])
        svg.text(x0 + 30, y_dec + 45, "да", 15)
        proc(y_dec + 60 - h / 2, label, x=x0 + 250, width=260)
        exits.append((x0 + 380, y_dec + 60))

    y = 30
    y1 = term(y, "Начало"); down(y1, y1 + 40)
    y2 = io(y1 + 40, "Ввод данных брони:\nклиент, зал, время, …"); down(y2, y2 + 40)
    y3 = dec(y2 + 40, "Окончание\n≤ начала?"); side_exit(y2 + 40, "Ошибка 422", 0)
    svg.text(cx + 18, y3 + 18, "нет", 15, anchor="start"); down(y3, y3 + 40)
    y4 = dec(y3 + 40, "Клиент, зал, инженер\nили услуга не найдены?"); side_exit(y3 + 40, "Ошибка 404", 0)
    svg.text(cx + 18, y4 + 18, "нет", 15, anchor="start"); down(y4, y4 + 40)
    y5 = proc(y4 + 40, "Расчёт стоимости\ncalc_booking_quote()"); down(y5, y5 + 40)
    y6 = dec(y5 + 40, "Есть пересечение\nпо залу или инженеру?"); side_exit(y5 + 40, "Ошибка 409\n(текст конфликта)", 0)
    svg.text(cx + 18, y6 + 18, "нет", 15, anchor="start"); down(y6, y6 + 40)
    y7 = proc(y6 + 40, "INSERT INTO bookings\n(триггер задаёт total_cost)"); down(y7, y7 + 40)
    y8 = io(y7 + 40, "Вывод созданной брони\nиз v_bookings"); down(y8, y8 + 40)
    y_end = y8 + 40
    term(y_end, "Конец")
    for i, (x, yy) in enumerate(exits):
        k = len(exits) - 1 - i  # the first exit takes the outermost bus so lines never cross
        bus = x + 25 + k * 18
        svg.line([(x, yy), (bus, yy), (bus, y_end + 28 + (k - 1) * 8), (cx + 150, y_end + 28 + (k - 1) * 8)], arrow="solid")
    svg.h = y_end + 100
    save(svg, "algorithm")


if __name__ == "__main__":
    schema_diagram("logical_schema", physical=False)
    schema_diagram("physical_schema", physical=True)
    er_chen()
    architecture()
    use_cases()
    classes()
    algorithm()
