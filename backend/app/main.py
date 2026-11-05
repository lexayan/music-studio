from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from psycopg import errors

from . import db
from .config import settings
from .errors import check_error_handler, integrity_error_handler, validation_error_handler
from .routers import auth, bookings, payments, portal, projects, reference, reports, users
from .security import hash_password


def init_db() -> None:
    """Create the schema on first start and make sure an administrator exists."""
    with db.connect() as conn:
        if not db.schema_exists(conn):
            db.create_schema(conn)
        db.upgrade_schema(conn)
        if db.fetch_value(conn, "SELECT count(*) FROM users") == 0:
            db.insert(conn, "users", {
                "username": "admin", "full_name": "Администратор", "role": "admin",
                "hashed_password": hash_password("admin123"),
            })


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="АИС «Музыкальная студия»",
    description="Учёт клиентов, залов, оборудования, бронирований, проектов и оплат музыкальной студии.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(errors.IntegrityError, integrity_error_handler)
app.add_exception_handler(errors.CheckViolation, check_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

for r in (auth.router, users.router, *reference.routers, projects.router,
          bookings.router, payments.router, reports.router, portal.router, portal.accounts):
    app.include_router(r)


@app.get("/api/health", tags=["Служебное"])
def health():
    return {"status": "ok"}
