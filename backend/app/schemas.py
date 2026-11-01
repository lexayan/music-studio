from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

Role = Literal["admin", "manager", "engineer"]
EquipmentStatus = Literal["available", "in_use", "repair", "decommissioned"]
ServiceUnit = Literal["hour", "track", "fixed"]
ProjectStatus = Literal["planned", "in_progress", "mixing", "mastering", "completed", "cancelled"]
TrackStatus = Literal["recording", "editing", "mixing", "mastering", "done"]
BookingStatus = Literal["scheduled", "confirmed", "completed", "cancelled"]
PaymentMethod = Literal["cash", "card", "transfer"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users ----------

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserBase(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    full_name: str = Field(min_length=1, max_length=150)
    role: Role = "manager"
    is_active: bool = True
    engineer_id: int | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=6, max_length=72)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    role: Role | None = None
    is_active: bool | None = None
    engineer_id: int | None = None
    password: str | None = Field(default=None, min_length=6, max_length=72)


class UserRead(UserBase, ORM):
    id: int
    created_at: datetime


# ---------- clients ----------

class ClientBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    stage_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    discount_percent: int = Field(default=0, ge=0, le=100)
    notes: str | None = None


class ClientCreate(ClientBase):
    pass


class ClientUpdate(ClientBase):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    discount_percent: int | None = Field(default=None, ge=0, le=100)


class ClientRead(ClientBase, ORM):
    id: int
    email: str | None = None  # validated on input only, so legacy rows never break listing
    created_at: datetime


class ClientRef(ORM):
    id: int
    full_name: str
    stage_name: str | None = None


# ---------- engineers ----------

class EngineerBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    specialization: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    hourly_rate: Decimal = Field(default=Decimal(0), ge=0)
    is_active: bool = True


class EngineerCreate(EngineerBase):
    pass


class EngineerUpdate(EngineerBase):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    specialization: str | None = Field(default=None, min_length=1, max_length=100)
    hourly_rate: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class EngineerRead(EngineerBase, ORM):
    id: int
    email: str | None = None  # validated on input only, so legacy rows never break listing


class EngineerRef(ORM):
    id: int
    full_name: str


# ---------- rooms ----------

class RoomBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    area_m2: int | None = Field(default=None, ge=0)
    capacity: int = Field(default=1, ge=1)
    hourly_rate: Decimal = Field(default=Decimal(0), ge=0)
    is_active: bool = True


class RoomCreate(RoomBase):
    pass


class RoomUpdate(RoomBase):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    capacity: int | None = Field(default=None, ge=1)
    hourly_rate: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class RoomRead(RoomBase, ORM):
    id: int


class RoomRef(ORM):
    id: int
    name: str


# ---------- equipment ----------

class EquipmentBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=50)
    serial_number: str | None = Field(default=None, max_length=100)
    room_id: int | None = None
    status: EquipmentStatus = "available"
    purchase_date: date | None = None
    price: Decimal | None = Field(default=None, ge=0)


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(EquipmentBase):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    status: EquipmentStatus | None = None


class EquipmentRead(EquipmentBase, ORM):
    id: int
    room: RoomRef | None = None


# ---------- services ----------

class ServiceBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    price: Decimal = Field(default=Decimal(0), ge=0)
    unit: ServiceUnit = "hour"
    is_active: bool = True


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(ServiceBase):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    price: Decimal | None = Field(default=None, ge=0)
    unit: ServiceUnit | None = None
    is_active: bool | None = None


class ServiceRead(ServiceBase, ORM):
    id: int


class ServiceRef(ORM):
    id: int
    name: str


# ---------- projects / tracks ----------

class TrackBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    position: int = Field(default=1, ge=1)
    duration_sec: int | None = Field(default=None, ge=0)
    status: TrackStatus = "recording"


class TrackCreate(TrackBase):
    pass


class TrackUpdate(TrackBase):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    position: int | None = Field(default=None, ge=1)
    status: TrackStatus | None = None


class TrackRead(TrackBase, ORM):
    id: int
    project_id: int


class ProjectBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    client_id: int
    engineer_id: int | None = None
    genre: str | None = Field(default=None, max_length=80)
    status: ProjectStatus = "planned"
    start_date: date | None = None
    deadline: date | None = None
    notes: str | None = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(ProjectBase):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    client_id: int | None = None
    status: ProjectStatus | None = None


class ProjectRead(ProjectBase, ORM):
    id: int
    client: ClientRef
    engineer: EngineerRef | None = None
    tracks: list[TrackRead] = []


class ProjectRef(ORM):
    id: int
    title: str


# ---------- bookings ----------

class BookingBase(BaseModel):
    client_id: int
    room_id: int
    engineer_id: int | None = None
    service_id: int | None = None
    project_id: int | None = None
    start_time: datetime
    end_time: datetime
    status: BookingStatus = "scheduled"
    notes: str | None = None

    @model_validator(mode="after")
    def check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("Время окончания должно быть позже времени начала")
        return self


class BookingCreate(BookingBase):
    pass


class BookingUpdate(BaseModel):
    client_id: int | None = None
    room_id: int | None = None
    engineer_id: int | None = None
    service_id: int | None = None
    project_id: int | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: BookingStatus | None = None
    notes: str | None = None


class BookingRead(ORM):
    id: int
    client_id: int
    room_id: int
    engineer_id: int | None
    service_id: int | None
    project_id: int | None
    start_time: datetime
    end_time: datetime
    status: BookingStatus
    total_cost: Decimal
    notes: str | None
    created_at: datetime
    client: ClientRef
    room: RoomRef
    engineer: EngineerRef | None = None
    service: ServiceRef | None = None
    project: ProjectRef | None = None


class BookingQuote(BaseModel):
    hours: float
    room_cost: Decimal
    engineer_cost: Decimal
    service_cost: Decimal
    discount_percent: int
    total_cost: Decimal


# ---------- payments ----------

class PaymentBase(BaseModel):
    client_id: int
    booking_id: int | None = None
    amount: Decimal = Field(gt=0)
    method: PaymentMethod = "card"
    paid_at: datetime | None = None
    comment: str | None = None


class PaymentCreate(PaymentBase):
    pass


class PaymentUpdate(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    method: PaymentMethod | None = None
    paid_at: datetime | None = None
    comment: str | None = None


class PaymentRead(PaymentBase, ORM):
    id: int
    paid_at: datetime
    client: ClientRef
