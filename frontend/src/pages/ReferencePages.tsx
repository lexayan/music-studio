import EntityPage from "../components/EntityPage";
import { Badge } from "../components/ui";
import {
  EQUIPMENT_STATUS, PAYMENT_METHOD, ROLE, SERVICE_UNIT, fmtDate, fmtDateTime, fmtMoney, toOptions,
} from "../format";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Any = { id: number } & Record<string, any>;

const yesNo = (v: boolean) => (v ? <Badge kind="ok">Да</Badge> : <Badge kind="muted">Нет</Badge>);

export function ClientsPage() {
  return (
    <EntityPage<Any>
      title="Клиенты"
      endpoint="/clients"
      columns={[
        { key: "full_name", label: "ФИО / название" },
        { key: "stage_name", label: "Псевдоним", render: (r) => r.stage_name || "—" },
        { key: "phone", label: "Телефон", render: (r) => r.phone || "—" },
        { key: "email", label: "E-mail", render: (r) => r.email || "—" },
        { key: "discount_percent", label: "Скидка", align: "right", render: (r) => `${r.discount_percent}%` },
      ]}
      fields={[
        { name: "full_name", label: "ФИО / название", required: true, full: true },
        { name: "stage_name", label: "Сценическое имя" },
        { name: "phone", label: "Телефон" },
        { name: "email", label: "E-mail", type: "email" },
        { name: "discount_percent", label: "Скидка, %", type: "number", min: 0, max: 100 },
        { name: "notes", label: "Примечания", type: "textarea" },
      ]}
      defaults={{ discount_percent: 0 }}
    />
  );
}

export function EngineersPage() {
  return (
    <EntityPage<Any>
      title="Звукорежиссёры"
      endpoint="/engineers"
      columns={[
        { key: "full_name", label: "ФИО" },
        { key: "specialization", label: "Специализация" },
        { key: "phone", label: "Телефон", render: (r) => r.phone || "—" },
        { key: "hourly_rate", label: "Ставка/час", align: "right", render: (r) => fmtMoney(r.hourly_rate) },
        { key: "is_active", label: "Работает", render: (r) => yesNo(r.is_active) },
      ]}
      fields={[
        { name: "full_name", label: "ФИО", required: true, full: true },
        { name: "specialization", label: "Специализация", required: true },
        { name: "hourly_rate", label: "Ставка в час, ₽", type: "number", min: 0, step: "0.01" },
        { name: "phone", label: "Телефон" },
        { name: "email", label: "E-mail", type: "email" },
        { name: "is_active", label: "Работает в студии", type: "checkbox" },
      ]}
      defaults={{ hourly_rate: 0, is_active: true }}
    />
  );
}

export function RoomsPage() {
  return (
    <EntityPage<Any>
      title="Студийные залы"
      endpoint="/rooms"
      columns={[
        { key: "name", label: "Название" },
        { key: "description", label: "Описание", render: (r) => r.description || "—" },
        { key: "area_m2", label: "Площадь, м²", align: "right", render: (r) => r.area_m2 ?? "—" },
        { key: "capacity", label: "Вместимость", align: "right" },
        { key: "hourly_rate", label: "Цена/час", align: "right", render: (r) => fmtMoney(r.hourly_rate) },
        { key: "is_active", label: "Доступен", render: (r) => yesNo(r.is_active) },
      ]}
      fields={[
        { name: "name", label: "Название", required: true, full: true },
        { name: "hourly_rate", label: "Цена аренды в час, ₽", type: "number", min: 0, step: "0.01" },
        { name: "capacity", label: "Вместимость, чел.", type: "number", min: 1 },
        { name: "area_m2", label: "Площадь, м²", type: "number", min: 0 },
        { name: "is_active", label: "Доступен для бронирования", type: "checkbox" },
        { name: "description", label: "Описание", type: "textarea" },
      ]}
      defaults={{ hourly_rate: 0, capacity: 1, is_active: true }}
    />
  );
}

const equipmentKind: Record<string, string> = { available: "ok", in_use: "info", repair: "warn", decommissioned: "muted" };

export function EquipmentPage() {
  return (
    <EntityPage<Any>
      title="Оборудование"
      endpoint="/equipment"
      columns={[
        { key: "name", label: "Наименование" },
        { key: "category", label: "Категория" },
        { key: "serial_number", label: "Серийный №", render: (r) => r.serial_number || "—" },
        { key: "room", label: "Зал", render: (r) => r.room?.name ?? "Склад" },
        { key: "status", label: "Состояние", render: (r) => <Badge kind={equipmentKind[r.status]}>{EQUIPMENT_STATUS[r.status]}</Badge> },
        { key: "purchase_date", label: "Куплено", render: (r) => fmtDate(r.purchase_date) },
        { key: "price", label: "Стоимость", align: "right", render: (r) => fmtMoney(r.price) },
      ]}
      fields={[
        { name: "name", label: "Наименование", required: true, full: true },
        { name: "category", label: "Категория", required: true, placeholder: "Микрофон, Мониторы…" },
        { name: "serial_number", label: "Серийный номер" },
        { name: "room_id", label: "Зал", type: "select" },
        { name: "status", label: "Состояние", type: "select", required: true, options: toOptions(EQUIPMENT_STATUS) },
        { name: "purchase_date", label: "Дата покупки", type: "date" },
        { name: "price", label: "Стоимость, ₽", type: "number", min: 0, step: "0.01" },
      ]}
      refs={{ room_id: { endpoint: "/rooms", label: (r) => String(r.name) } }}
      defaults={{ status: "available" }}
    />
  );
}

export function ServicesPage() {
  return (
    <EntityPage<Any>
      title="Услуги и прайс-лист"
      endpoint="/services"
      columns={[
        { key: "name", label: "Услуга" },
        { key: "description", label: "Описание", render: (r) => r.description || "—" },
        { key: "price", label: "Цена", align: "right", render: (r) => (Number(r.price) ? fmtMoney(r.price) : "по тарифу зала") },
        { key: "unit", label: "Единица", render: (r) => SERVICE_UNIT[r.unit] },
        { key: "is_active", label: "Активна", render: (r) => yesNo(r.is_active) },
      ]}
      fields={[
        { name: "name", label: "Название", required: true, full: true },
        { name: "price", label: "Цена, ₽", type: "number", min: 0, step: "0.01" },
        { name: "unit", label: "Единица", type: "select", required: true, options: toOptions(SERVICE_UNIT) },
        { name: "is_active", label: "Активна", type: "checkbox" },
        { name: "description", label: "Описание", type: "textarea" },
      ]}
      defaults={{ price: 0, unit: "hour", is_active: true }}
    />
  );
}

export function PaymentsPage() {
  return (
    <EntityPage<Any>
      title="Оплаты"
      endpoint="/payments"
      searchable={false}
      columns={[
        { key: "paid_at", label: "Дата", render: (r) => fmtDateTime(r.paid_at) },
        { key: "client", label: "Клиент", render: (r) => r.client.stage_name || r.client.full_name },
        { key: "booking_id", label: "Бронь", render: (r) => (r.booking_id ? `№${r.booking_id}` : "—") },
        { key: "method", label: "Способ", render: (r) => PAYMENT_METHOD[r.method] },
        { key: "amount", label: "Сумма", align: "right", render: (r) => <b>{fmtMoney(r.amount)}</b> },
        { key: "comment", label: "Комментарий", render: (r) => r.comment || "—" },
      ]}
      fields={[
        { name: "client_id", label: "Клиент", type: "select", required: true, full: true },
        { name: "booking_id", label: "Бронирование", type: "select", full: true },
        { name: "amount", label: "Сумма, ₽", type: "number", required: true, min: 0.01, step: "0.01" },
        { name: "method", label: "Способ оплаты", type: "select", required: true, options: toOptions(PAYMENT_METHOD) },
        { name: "comment", label: "Комментарий", type: "textarea" },
      ]}
      refs={{
        client_id: { endpoint: "/clients", label: (c) => String(c.stage_name || c.full_name) },
        booking_id: {
          endpoint: "/bookings",
          label: (b: Any) => `№${b.id} · ${fmtDateTime(b.start_time)} · ${b.client.full_name} · ${fmtMoney(b.total_cost)}`,
        },
      }}
      defaults={{ method: "card" }}
      toPayload={(d, editing) => {
        // client and booking are fixed once a payment is recorded
        if (editing) {
          delete d.client_id;
          delete d.booking_id;
        }
        return d;
      }}
    />
  );
}

export function UsersPage() {
  return (
    <EntityPage<Any>
      title="Пользователи системы"
      endpoint="/users"
      searchable={false}
      createOnly={["password"]}
      columns={[
        { key: "username", label: "Логин" },
        { key: "full_name", label: "ФИО" },
        { key: "role", label: "Роль", render: (r) => <Badge kind={r.role === "admin" ? "warn" : "info"}>{ROLE[r.role]}</Badge> },
        { key: "is_active", label: "Активен", render: (r) => yesNo(r.is_active) },
        { key: "created_at", label: "Создан", render: (r) => fmtDate(r.created_at) },
      ]}
      fields={[
        { name: "username", label: "Логин", required: true },
        { name: "password", label: "Пароль (при редактировании — только для смены)", type: "password", required: true },
        { name: "full_name", label: "ФИО", required: true, full: true },
        { name: "role", label: "Роль", type: "select", required: true, options: toOptions(ROLE) },
        { name: "engineer_id", label: "Связанный звукорежиссёр", type: "select" },
        { name: "is_active", label: "Активен", type: "checkbox" },
      ]}
      refs={{ engineer_id: { endpoint: "/engineers", label: (e) => String(e.full_name) } }}
      defaults={{ role: "manager", is_active: true }}
      toPayload={(d, editing) => {
        if (editing) delete d.username;
        return d;
      }}
    />
  );
}
