"""Turn PostgreSQL integrity errors into readable HTTP 409/422 responses."""
from fastapi import Request, status
from fastapi.responses import JSONResponse
from psycopg import errors

# Messages for named constraints from schema.sql (and PostgreSQL's default *_key names).
CONSTRAINT_MESSAGES = {
    "booking_room_no_overlap": "Зал уже занят в выбранное время",
    "booking_engineer_no_overlap": "Звукорежиссёр уже занят в выбранное время",
    "booking_time_order": "Время окончания должно быть позже времени начала",
    "payment_positive": "Сумма оплаты должна быть больше нуля",
    "client_discount_range": "Скидка должна быть от 0 до 100 %",
    "project_dates_order": "Дедлайн не может быть раньше даты начала",
    "users_username_key": "Пользователь с таким логином уже существует",
    "user_client_link": "Роль «Клиент» выдаётся только вместе с карточкой клиента: через регистрацию или раздел «Клиенты»",
    "rooms_name_key": "Зал с таким названием уже существует",
    "services_name_key": "Услуга с таким названием уже существует",
    "equipment_serial_number_key": "Оборудование с таким серийным номером уже есть",
}


async def integrity_error_handler(request: Request, exc: errors.IntegrityError) -> JSONResponse:
    name = exc.diag.constraint_name or ""
    if name in CONSTRAINT_MESSAGES:
        message = CONSTRAINT_MESSAGES[name]
    elif isinstance(exc, errors.ForeignKeyViolation):
        # On DELETE the row is still referenced elsewhere; otherwise a referenced row is missing.
        message = ("Нельзя удалить — есть связанные записи" if request.method == "DELETE"
                   else "Ссылка на несуществующую запись")
    elif isinstance(exc, errors.UniqueViolation):
        message = "Такое значение уже существует"
    else:
        message = "Данные нарушают ограничение целостности" + (f" ({name})" if name else "")
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": message})


FIELD_LABELS = {
    "full_name": "ФИО", "stage_name": "Сценическое имя", "phone": "Телефон", "email": "E-mail",
    "discount_percent": "Скидка", "hourly_rate": "Ставка", "price": "Цена", "amount": "Сумма",
    "name": "Название", "title": "Название", "capacity": "Вместимость", "area_m2": "Площадь",
    "username": "Логин", "password": "Пароль", "old_password": "Текущий пароль", "new_password": "Новый пароль", "start_time": "Начало", "end_time": "Окончание",
    "client_id": "Клиент", "room_id": "Зал", "category": "Категория", "specialization": "Специализация",
}


def _explain(err: dict) -> str:
    kind, ctx, msg = err["type"], err.get("ctx") or {}, err.get("msg", "")
    if kind == "missing":
        return "обязательное поле"
    if kind in ("string_too_short", "string_too_long"):
        return "слишком короткое значение" if kind == "string_too_short" else "слишком длинное значение"
    if kind in ("greater_than_equal", "greater_than", "less_than_equal", "less_than"):
        op = {"greater_than_equal": "≥", "greater_than": ">", "less_than_equal": "≤", "less_than": "<"}[kind]
        limit = next(iter(ctx.values()), "")
        return f"значение должно быть {op} {limit}"
    if kind == "value_error":
        return "некорректный адрес электронной почты" if "email" in msg else msg.removeprefix("Value error, ")
    if kind == "string_pattern_mismatch":
        return "неверный формат"
    if kind == "literal_error":
        return "недопустимое значение"
    if kind.endswith("_parsing") or kind.endswith("_type"):
        return "неверный формат"
    return msg


async def validation_error_handler(_: Request, exc) -> JSONResponse:
    """Pydantic errors in Russian: «Поле: причина» for every invalid field."""
    parts = []
    for err in exc.errors():
        field = next((str(x) for x in reversed(err["loc"]) if isinstance(x, str) and x != "body"), "")
        label = FIELD_LABELS.get(field, field)
        parts.append(f"{label}: {_explain(err)}" if label else _explain(err))
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": "; ".join(parts)})


async def check_error_handler(_: Request, exc: errors.CheckViolation) -> JSONResponse:
    name = exc.diag.constraint_name or ""
    message = CONSTRAINT_MESSAGES.get(name, "Значение вне допустимого диапазона" + (f" ({name})" if name else ""))
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": message})
