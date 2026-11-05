import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Empty, ErrorBox, FormField, Modal, PageHeader, type FieldDef } from "../components/ui";
import {
  BOOKING_STATUS, addDays, fmtDateTime, fmtMoney, fmtTime, fromLocalInput, toLocalInput, toOptions, todayStr,
} from "../format";
import type { Booking, BookingStatus, Client, Engineer, Project, Quote, Room, Service } from "../types";

const DAY_START = 8;
const DAY_END = 24;
const HOUR_PX = 48;

export const statusKind: Record<BookingStatus, string> = {
  scheduled: "info", confirmed: "ok", completed: "muted", cancelled: "danger",
};

interface Refs {
  clients: Client[];
  rooms: Room[];
  engineers: Engineer[];
  services: Service[];
  projects: Project[];
}

type FormState = Record<string, string>;

export default function BookingsPage() {
  const { canEdit, user } = useAuth();
  const [view, setView] = useState<"schedule" | "list">("schedule");
  const [day, setDay] = useState(todayStr());
  const [range, setRange] = useState({ from: addDays(todayStr(), -7), to: addDays(todayStr(), 14) });
  const [filters, setFilters] = useState({ room_id: "", engineer_id: "", status: "", mine: user?.role === "engineer" });
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [refs, setRefs] = useState<Refs>({ clients: [], rooms: [], engineers: [], services: [], projects: [] });
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<{ id?: number; data: FormState } | null>(null);
  const [details, setDetails] = useState<Booking | null>(null);

  useEffect(() => {
    Promise.all([
      api.get<Client[]>("/clients"), api.get<Room[]>("/rooms"), api.get<Engineer[]>("/engineers"),
      api.get<Service[]>("/services"), api.get<Project[]>("/projects"),
    ]).then(([clients, rooms, engineers, services, projects]) => setRefs({ clients, rooms, engineers, services, projects }));
  }, []);

  const load = useCallback(() => {
    const period = view === "schedule" ? { date_from: day, date_to: day } : { date_from: range.from, date_to: range.to };
    api
      .get<Booking[]>("/bookings", {
        ...period,
        room_id: view === "list" ? filters.room_id : undefined,
        engineer_id: filters.engineer_id,
        status: view === "list" ? filters.status : undefined,
        mine: filters.mine || undefined,
      })
      .then((b) => { setBookings(b); setError(null); })
      .catch((e) => setError(e.message));
  }, [view, day, range, filters]);

  useEffect(load, [load]);

  const openCreate = (preset: Partial<FormState> = {}) => {
    const start = preset.start_time ?? `${day}T12:00`;
    setForm({
      data: {
        client_id: "", room_id: "", engineer_id: "", service_id: "", project_id: "",
        start_time: start, end_time: preset.end_time ?? toLocalInput(new Date(new Date(start).getTime() + 2 * 3600e3).toISOString()),
        status: "scheduled", notes: "", ...preset,
      },
    });
  };

  const openEdit = (b: Booking) => {
    setDetails(null);
    setForm({
      id: b.id,
      data: {
        client_id: String(b.client_id), room_id: String(b.room_id), engineer_id: String(b.engineer_id ?? ""),
        service_id: String(b.service_id ?? ""), project_id: String(b.project_id ?? ""),
        start_time: toLocalInput(b.start_time), end_time: toLocalInput(b.end_time), status: b.status, notes: b.notes ?? "",
      },
    });
  };

  const setStatus = async (b: Booking, status: BookingStatus) => {
    try {
      const updated = await api.patch<Booking>(`/bookings/${b.id}`, { status });
      setDetails(updated);
      load();
    } catch (e) {
      alert((e as Error).message);
    }
  };

  const remove = async (b: Booking) => {
    if (!confirm(`Удалить бронирование №${b.id}?`)) return;
    try {
      await api.del(`/bookings/${b.id}`);
      setDetails(null);
      load();
    } catch (e) {
      alert((e as Error).message);
    }
  };

  const activeRooms = refs.rooms.filter((r) => r.is_active);

  return (
    <div>
      <PageHeader title="Бронирования">
        <div className="seg">
          <button className={view === "schedule" ? "on" : ""} onClick={() => setView("schedule")}>Расписание</button>
          <button className={view === "list" ? "on" : ""} onClick={() => setView("list")}>Список</button>
        </div>
        {canEdit && <button className="btn btn-primary" onClick={() => openCreate()}>+ Новая бронь</button>}
      </PageHeader>

      <div className="toolbar card">
        {view === "schedule" ? (
          <>
            <button className="btn btn-sm" onClick={() => setDay(addDays(day, -1))}>‹</button>
            <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
            <button className="btn btn-sm" onClick={() => setDay(addDays(day, 1))}>›</button>
            <button className="btn btn-sm" onClick={() => setDay(todayStr())}>Сегодня</button>
          </>
        ) : (
          <>
            <label>с <input type="date" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} /></label>
            <label>по <input type="date" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} /></label>
            <select value={filters.room_id} onChange={(e) => setFilters({ ...filters, room_id: e.target.value })}>
              <option value="">Все залы</option>
              {refs.rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
            <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
              <option value="">Все статусы</option>
              {toOptions(BOOKING_STATUS).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </>
        )}
        {!filters.mine && (
          <select value={filters.engineer_id} onChange={(e) => setFilters({ ...filters, engineer_id: e.target.value })}>
            <option value="">Все звукорежиссёры</option>
            {refs.engineers.map((r) => <option key={r.id} value={r.id}>{r.full_name}</option>)}
          </select>
        )}
        {user?.engineer_id && (
          <label className="check-inline">
            <input type="checkbox" checked={filters.mine} onChange={(e) => setFilters({ ...filters, mine: e.target.checked })} />
            Только мои сессии
          </label>
        )}
      </div>

      <ErrorBox error={error} />

      {view === "schedule" ? (
        <ScheduleGrid
          day={day}
          rooms={activeRooms}
          bookings={bookings}
          onSlot={canEdit ? (roomId, hour) => openCreate({
            room_id: String(roomId),
            start_time: `${day}T${String(hour).padStart(2, "0")}:00`,
            end_time: `${hour + 2 >= 24 ? addDays(day, 1) : day}T${String((hour + 2) % 24).padStart(2, "0")}:00`,
          }) : undefined}
          onOpen={setDetails}
        />
      ) : (
        <div className="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>№</th><th>Начало</th><th>Конец</th><th>Клиент</th><th>Зал</th><th>Звукорежиссёр</th>
                <th>Услуга</th><th>Статус</th><th className="num">Стоимость</th>
              </tr>
            </thead>
            <tbody>
              {bookings.map((b) => (
                <tr key={b.id} className="clickable" onClick={() => setDetails(b)}>
                  <td>{b.id}</td>
                  <td>{fmtDateTime(b.start_time)}</td>
                  <td>{fmtTime(b.end_time)}</td>
                  <td>{b.client.stage_name || b.client.full_name}</td>
                  <td>{b.room.name}</td>
                  <td>{b.engineer?.full_name ?? "—"}</td>
                  <td>{b.service?.name ?? "—"}</td>
                  <td>
                    <Badge kind={statusKind[b.status]}>{BOOKING_STATUS[b.status]}</Badge>
                    {b.source === "client" && <> <Badge kind="warn">Онлайн</Badge></>}
                  </td>
                  <td className="num">{fmtMoney(b.total_cost)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {bookings.length === 0 && <Empty>Нет бронирований за период</Empty>}
        </div>
      )}

      {details && (
        <BookingDetails
          booking={details}
          canEdit={canEdit}
          canChangeStatus={canEdit || (user?.engineer_id != null && details.engineer_id === user.engineer_id)}
          onClose={() => setDetails(null)}
          onEdit={() => openEdit(details)}
          onStatus={(s) => setStatus(details, s)}
          onDelete={() => remove(details)}
        />
      )}

      {form && (
        <BookingForm
          id={form.id}
          initial={form.data}
          refs={refs}
          onClose={() => setForm(null)}
          onSaved={() => { setForm(null); load(); }}
        />
      )}
    </div>
  );
}

function ScheduleGrid({ day, rooms, bookings, onSlot, onOpen }: {
  day: string; rooms: Room[]; bookings: Booking[];
  onSlot?: (roomId: number, hour: number) => void; onOpen: (b: Booking) => void;
}) {
  const hours = Array.from({ length: DAY_END - DAY_START }, (_, i) => DAY_START + i);
  const dayStart = new Date(`${day}T00:00`).getTime();
  const position = (b: Booking) => {
    const from = Math.max((new Date(b.start_time).getTime() - dayStart) / 3600e3, DAY_START);
    const to = Math.min((new Date(b.end_time).getTime() - dayStart) / 3600e3, DAY_END);
    return { top: (from - DAY_START) * HOUR_PX, height: Math.max((to - from) * HOUR_PX, 18) };
  };

  if (rooms.length === 0) return <div className="card"><Empty>Добавьте залы, чтобы видеть расписание</Empty></div>;

  return (
    <div className="card schedule">
      <div className="schedule-head" style={{ gridTemplateColumns: `56px repeat(${rooms.length}, 1fr)` }}>
        <div />
        {rooms.map((r) => <div key={r.id} className="schedule-room">{r.name}</div>)}
      </div>
      <div className="schedule-body" style={{ gridTemplateColumns: `56px repeat(${rooms.length}, 1fr)` }}>
        <div className="schedule-hours">
          {hours.map((h) => <div key={h} style={{ height: HOUR_PX }}>{String(h).padStart(2, "0")}:00</div>)}
        </div>
        {rooms.map((r) => (
          <div key={r.id} className="schedule-col" style={{ height: hours.length * HOUR_PX }}>
            {hours.map((h) => (
              <div
                key={h}
                className={`slot ${onSlot ? "slot-free" : ""}`}
                style={{ height: HOUR_PX }}
                onClick={() => onSlot?.(r.id, h)}
                title={onSlot ? "Создать бронь" : undefined}
              />
            ))}
            {bookings.filter((b) => b.room_id === r.id).map((b) => (
              <div
                key={b.id}
                className={`event event-${b.status}`}
                style={position(b)}
                onClick={(e) => { e.stopPropagation(); onOpen(b); }}
              >
                <b>{fmtTime(b.start_time)}–{fmtTime(b.end_time)}</b> {b.client.stage_name || b.client.full_name}
                <div className="event-sub">{[b.service?.name, b.engineer?.full_name].filter(Boolean).join(" · ")}</div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

function BookingDetails({ booking: b, canEdit, canChangeStatus, onClose, onEdit, onStatus, onDelete }: {
  booking: Booking; canEdit: boolean; canChangeStatus: boolean;
  onClose: () => void; onEdit: () => void; onStatus: (s: BookingStatus) => void; onDelete: () => void;
}) {
  return (
    <Modal title={`Бронирование №${b.id}`} onClose={onClose}>
      <dl className="details">
        <dt>Статус</dt><dd><Badge kind={statusKind[b.status]}>{BOOKING_STATUS[b.status]}</Badge></dd>
        <dt>Источник</dt><dd>{b.source === "client" ? "Онлайн-запись клиента" : "Создана сотрудником"}</dd>
        <dt>Время</dt><dd>{fmtDateTime(b.start_time)} – {fmtTime(b.end_time)}</dd>
        <dt>Клиент</dt><dd>{b.client.full_name}{b.client.stage_name && ` (${b.client.stage_name})`}</dd>
        <dt>Зал</dt><dd>{b.room.name}</dd>
        <dt>Звукорежиссёр</dt><dd>{b.engineer?.full_name ?? "—"}</dd>
        <dt>Услуга</dt><dd>{b.service?.name ?? "—"}</dd>
        <dt>Проект</dt><dd>{b.project?.title ?? "—"}</dd>
        <dt>Стоимость</dt><dd><b>{fmtMoney(b.total_cost)}</b></dd>
        {b.notes && (<><dt>Примечание</dt><dd>{b.notes}</dd></>)}
      </dl>
      <div className="form-actions">
        {canChangeStatus && b.status === "scheduled" && <button className="btn" onClick={() => onStatus("confirmed")}>Подтвердить</button>}
        {canChangeStatus && (b.status === "scheduled" || b.status === "confirmed") && (
          <button className="btn btn-primary" onClick={() => onStatus("completed")}>Отметить проведённой</button>
        )}
        {canChangeStatus && b.status !== "cancelled" && b.status !== "completed" && (
          <button className="btn btn-danger" onClick={() => onStatus("cancelled")}>Отменить</button>
        )}
        {canEdit && <button className="btn" onClick={onEdit}>Изменить</button>}
        {canEdit && <button className="btn btn-danger" onClick={onDelete}>Удалить</button>}
      </div>
    </Modal>
  );
}

function BookingForm({ id, initial, refs, onClose, onSaved }: {
  id?: number; initial: FormState; refs: Refs; onClose: () => void; onSaved: () => void;
}) {
  const [data, setData] = useState<FormState>(initial);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [error, setError] = useState<string | null>(null);

  const payload = () => ({
    client_id: Number(data.client_id),
    room_id: Number(data.room_id),
    engineer_id: data.engineer_id ? Number(data.engineer_id) : null,
    service_id: data.service_id ? Number(data.service_id) : null,
    project_id: data.project_id ? Number(data.project_id) : null,
    start_time: fromLocalInput(data.start_time),
    end_time: fromLocalInput(data.end_time),
    status: data.status,
    notes: data.notes || null,
  });

  useEffect(() => {
    if (!data.client_id || !data.room_id || !data.start_time || !data.end_time || data.end_time <= data.start_time) {
      setQuote(null);
      return;
    }
    const t = setTimeout(() => {
      api.post<Quote>("/bookings/quote", payload()).then(setQuote).catch(() => setQuote(null));
    }, 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data.client_id, data.room_id, data.engineer_id, data.service_id, data.start_time, data.end_time]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      if (id) await api.patch(`/bookings/${id}`, payload());
      else await api.post("/bookings", payload());
      onSaved();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const projects = refs.projects.filter((p) => !data.client_id || p.client_id === Number(data.client_id));
  const fields: FieldDef[] = [
    { name: "client_id", label: "Клиент", type: "select", required: true, full: true,
      options: refs.clients.map((c) => ({ value: c.id, label: c.stage_name ? `${c.stage_name} — ${c.full_name}` : c.full_name })) },
    { name: "room_id", label: "Зал", type: "select", required: true,
      options: refs.rooms.filter((r) => r.is_active).map((r) => ({ value: r.id, label: `${r.name} (${fmtMoney(r.hourly_rate)}/ч)` })) },
    { name: "engineer_id", label: "Звукорежиссёр", type: "select",
      options: refs.engineers.filter((e) => e.is_active).map((e) => ({ value: e.id, label: `${e.full_name} (${fmtMoney(e.hourly_rate)}/ч)` })) },
    { name: "service_id", label: "Услуга", type: "select",
      options: refs.services.filter((s) => s.is_active).map((s) => ({ value: s.id, label: s.name })) },
    { name: "project_id", label: "Проект", type: "select", options: projects.map((p) => ({ value: p.id, label: p.title })) },
    { name: "start_time", label: "Начало", type: "datetime", required: true, step: "900" },
    { name: "end_time", label: "Окончание", type: "datetime", required: true, step: "900" },
    { name: "status", label: "Статус", type: "select", required: true, options: toOptions(BOOKING_STATUS) },
    { name: "notes", label: "Примечание", type: "textarea" },
  ];

  return (
    <Modal title={id ? `Бронирование №${id}` : "Новое бронирование"} onClose={onClose} wide>
      <form onSubmit={submit} className="form-grid">
        {fields.map((f) => (
          <FormField key={f.name} field={f} value={data[f.name]} onChange={(v) => setData({ ...data, [f.name]: String(v ?? "") })} />
        ))}
        <div className="quote full">
          {quote ? (
            <>
              <span>{quote.hours} ч</span>
              <span>Зал: {fmtMoney(quote.room_cost)}</span>
              <span>Инженер: {fmtMoney(quote.engineer_cost)}</span>
              <span>Услуга: {fmtMoney(quote.service_cost)}</span>
              {quote.discount_percent > 0 && <span>Скидка: {quote.discount_percent}%</span>}
              <b>Итого: {fmtMoney(quote.total_cost)}</b>
            </>
          ) : (
            <span className="muted">Выберите клиента, зал и время — стоимость рассчитается автоматически</span>
          )}
        </div>
        <div className="full"><ErrorBox error={error} /></div>
        <div className="form-actions full">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn btn-primary">Сохранить</button>
        </div>
      </form>
    </Modal>
  );
}
