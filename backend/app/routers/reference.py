"""Reference data: clients, engineers, rooms, equipment, services."""
from .. import schemas
from ..crud import build_crud_router

clients = build_crud_router(
    prefix="/api/clients", tag="Клиенты", table="clients", source="v_clients", label="Клиент",
    create_schema=schemas.ClientCreate, update_schema=schemas.ClientUpdate, read_schema=schemas.ClientRead,
    search_fields=("full_name", "stage_name", "phone", "email"), order_by="full_name",
)

engineers = build_crud_router(
    prefix="/api/engineers", tag="Звукорежиссёры", table="engineers", label="Звукорежиссёр",
    create_schema=schemas.EngineerCreate, update_schema=schemas.EngineerUpdate, read_schema=schemas.EngineerRead,
    search_fields=("full_name", "specialization"), order_by="full_name",
)

rooms = build_crud_router(
    prefix="/api/rooms", tag="Студийные залы", table="rooms", label="Зал",
    create_schema=schemas.RoomCreate, update_schema=schemas.RoomUpdate, read_schema=schemas.RoomRead,
    search_fields=("name", "description"), order_by="name",
)

equipment = build_crud_router(
    prefix="/api/equipment", tag="Оборудование", table="equipment", source="v_equipment", label="Оборудование",
    create_schema=schemas.EquipmentCreate, update_schema=schemas.EquipmentUpdate, read_schema=schemas.EquipmentRead,
    search_fields=("name", "category", "serial_number"), order_by="name",
)

services = build_crud_router(
    prefix="/api/services", tag="Услуги", table="services", label="Услуга",
    create_schema=schemas.ServiceCreate, update_schema=schemas.ServiceUpdate, read_schema=schemas.ServiceRead,
    search_fields=("name", "description"), order_by="name",
)

routers = [clients, engineers, rooms, equipment, services]
