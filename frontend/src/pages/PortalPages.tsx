import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Badge, Empty, ErrorBox, PageHeader } from "../components/ui";
import {
  BOOKING_STATUS, PAYMENT_METHOD, SERVICE_UNIT, addDays, fmtDate, fmtDateTime, fmtMoney, fmtTime, todayStr,
} from "../format";
import type { BookingStatus, Quote } from "../types";
import { statusKind } from "./BookingsPage";

interface Catalog {
  rooms: { id: number; name: string; description: string | null; capacity: number; hourly_rate: string }[];
  engineers: { id: number; full_name: string; specialization: string; hourly_rate: string }[];
  services: { id: number; name: string; description: string | null; price: string; unit: string }[];
}

interface Slot { start_time: string; end_time: string; available: boolean }

interface PortalBooking {
  id: number;
  start_time: string;
  end_time: string;
  status: BookingStatus;
  total_cost: string;
  room: { name: string };
  engineer: { full_name: string } | null;
  service: { name: string } | null;
  project: { title: string } | null;
  can_cancel: boolean;
}

interface Account {
  full_name: string;
  discount_percent: number;
  billed: string;
  paid: string;
  debt: string;
}

interface Payment { id: number; booking_id: number | null; amount: string; method: string; paid_at: string }

export function PortalBookPage() {
  const navigate = useNavigate();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [day, setDay] = useState(todayStr());
  const [roomId, setRoomId] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [engineerId, setEngineerId] = useState("");
  const [slots, setSlots] = useState<Slot[]>([]);
  const [start, setStart] = useState<number | null>(null); // index in slots
  const [hours, setHours] = useState(1);
  const [notes, setNotes] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Catalog>("/portal/catalog").then((c) => {
      setCatalog(c);
      setRoomId(String(c.rooms[0]?.id ?? ""));
      setServiceId(String(c.services[0]?.id ?? ""));
    }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    setStart(null);
    setHours(1);
    if (!roomId) return;
    api.get<Slot[]>("/portal/slots", { day, room_id: roomId, engineer_id: engineerId })
      .then(setSlots)
      .catch((e) => setError(e.message));
  }, [day, roomId, engineerId]);

  // A session can last only as long as the following slots stay free.
  const maxHours = useMemo(() => {
    if (start === null) return 1;
    let n = 0;
    while (slots[start + n]?.available) n += 1;
    return Math.max(n, 1);
  }, [slots, start]);

  const body = () => start === null ? null : {
    room_id: Number(roomId),
    service_id: Number(serviceId),
    engineer_id: engineerId ? Number(engineerId) : null,
    start_time: slots[start].start_time,
    end_time: slots[start + hours - 1].end_time,
    notes: notes.trim() || null,
  };

  useEffect(() => {
    const data = body();
    if (!data || !serviceId) {
      setQuote(null);
      return;
    }
    api.post<Quote>("/portal/quote", data).then(setQuote).catch(() => setQuote(null));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [start, hours, serviceId, engineerId, roomId]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const data = body();
    if (!data) return;
    setBusy(true);
    setError(null);
    try {
      await api.post("/portal/bookings", data);
      navigate("/portal/bookings");
    } catch (err) {
      setError((err as Error).message);
      // Someone may have taken the slot in the meantime: show the fresh picture.
      api.get<Slot[]>("/portal/slots", { day, room_id: roomId, engineer_id: engineerId }).then(setSlots);
      setStart(null);
    } finally {
      setBusy(false);
    }
  };

  const room = catalog?.rooms.find((r) => r.id === Number(roomId));
  const free = slots.some((s) => s.available);

  return (
    <div>
      <PageHeader title="Запись в студию" />
      <form onSubmit={submit}>
        <div className="card portal-card form-grid">
          <label className="field">
            <span>Зал</span>
            <select value={roomId} onChange={(e) => setRoomId(e.target.value)}>
              {catalog?.rooms.map((r) => <option key={r.id} value={r.id}>{r.name} — {fmtMoney(r.hourly_rate)}/ч</option>)}
            </select>
          </label>
          <label className="field">
            <span>Услуга</span>
            <select value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
              {catalog?.services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}{Number(s.price) ? ` — ${fmtMoney(s.price)} ${SERVICE_UNIT[s.unit]}` : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="field full">
            <span>Звукорежиссёр</span>
            <select value={engineerId} onChange={(e) => setEngineerId(e.target.value)}>
              <option value="">Без звукорежиссёра</option>
              {catalog?.engineers.map((e) => (
                <option key={e.id} value={e.id}>{e.full_name} — {e.specialization}, {fmtMoney(e.hourly_rate)}/ч</option>
              ))}
            </select>
          </label>
          {room?.description && <p className="muted full room-note">{room.description}. Вместимость: {room.capacity} чел.</p>}
        </div>

        <div className="card portal-card">
          <div className="day-nav">
            <button type="button" className="btn btn-sm" disabled={day <= todayStr()} onClick={() => setDay(addDays(day, -1))}>‹</button>
            <input type="date" value={day} min={todayStr()} onChange={(e) => e.target.value && setDay(e.target.value)} />
            <button type="button" className="btn btn-sm" onClick={() => setDay(addDays(day, 1))}>›</button>
          </div>
          <div className="slots">
            {slots.map((s, i) => {
              const picked = start !== null && i >= start && i < start + hours;
              return (
                <button
                  key={s.start_time}
                  type="button"
                  className={`slot-btn ${picked ? "picked" : ""}`}
                  disabled={!s.available}
                  aria-label={`${fmtTime(s.start_time)}, ${s.available ? "свободно" : "занято"}`}
                  onClick={() => { setStart(i); setHours(1); }}
                >
                  {fmtTime(s.start_time)}
                </button>
              );
            })}
          </div>
          {slots.length > 0 && !free && <Empty>На этот день свободного времени нет, выберите другой</Empty>}
        </div>

        {start !== null && (
          <div className="card portal-card form-grid">
            <label className="field">
              <span>Длительность</span>
              <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
                {Array.from({ length: maxHours }, (_, i) => i + 1).map((h) => <option key={h} value={h}>{h} ч</option>)}
              </select>
            </label>
            <div className="field">
              <span>Время</span>
              <div className="time-value">{fmtDate(slots[start].start_time)}, {fmtTime(slots[start].start_time)}–{fmtTime(slots[start + hours - 1].end_time)}</div>
            </div>
            <label className="field full">
              <span>Комментарий для студии</span>
              <textarea rows={2} maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
            {quote && (
              <div className="quote full">
                <span>Зал: {fmtMoney(quote.room_cost)}</span>
                <span>Инженер: {fmtMoney(quote.engineer_cost)}</span>
                <span>Услуга: {fmtMoney(quote.service_cost)}</span>
                {quote.discount_percent > 0 && <span>Ваша скидка: {quote.discount_percent}%</span>}
                <b>Итого: {fmtMoney(quote.total_cost)}</b>
              </div>
            )}
            <div className="form-actions full">
              <button className="btn btn-primary" disabled={busy || !quote}>{busy ? "Записываем…" : "Записаться"}</button>
            </div>
          </div>
        )}
        <ErrorBox error={error} />
      </form>
    </div>
  );
}

export function PortalBookingsPage() {
  const [bookings, setBookings] = useState<PortalBooking[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api.get<PortalBooking[]>("/portal/bookings").then(setBookings).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const cancel = async (b: PortalBooking) => {
    if (!confirm(`Отменить сессию ${fmtDateTime(b.start_time)}?`)) return;
    try {
      await api.post(`/portal/bookings/${b.id}/cancel`);
      setError(null);
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const now = Date.now();
  const isUpcoming = (b: PortalBooking) => new Date(b.end_time).getTime() > now && (b.status === "scheduled" || b.status === "confirmed");
  const upcoming = (bookings ?? []).filter(isUpcoming).reverse();
  const history = (bookings ?? []).filter((b) => !isUpcoming(b));

  const table = (rows: PortalBooking[], actions: boolean) => (
    <div className="card table-wrap">
      <table>
        <thead>
          <tr><th>Когда</th><th>Зал</th><th>Услуга</th><th>Звукорежиссёр</th><th>Статус</th><th className="num">Стоимость</th>{actions && <th />}</tr>
        </thead>
        <tbody>
          {rows.map((b) => (
            <tr key={b.id}>
              <td>{fmtDateTime(b.start_time)}–{fmtTime(b.end_time)}</td>
              <td>{b.room.name}</td>
              <td>{b.service?.name ?? "—"}</td>
              <td>{b.engineer?.full_name ?? "—"}</td>
              <td><Badge kind={statusKind[b.status]}>{BOOKING_STATUS[b.status]}</Badge></td>
              <td className="num">{fmtMoney(b.total_cost)}</td>
              {actions && (
                <td className="row-actions">
                  {b.can_cancel
                    ? <button className="btn btn-sm btn-danger" onClick={() => cancel(b)}>Отменить</button>
                    : <span className="muted">через студию</span>}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {bookings && rows.length === 0 && <Empty />}
    </div>
  );

  return (
    <div>
      <PageHeader title="Мои сессии" />
      <ErrorBox error={error} />
      <h2 className="section-title first">Предстоящие</h2>
      {table(upcoming, true)}
      <h2 className="section-title">История</h2>
      {table(history, false)}
    </div>
  );
}

export function PortalBalancePage() {
  const [account, setAccount] = useState<Account | null>(null);
  const [payments, setPayments] = useState<Payment[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<Account>("/portal/account").then(setAccount).catch((e) => setError(e.message));
    api.get<Payment[]>("/portal/payments").then(setPayments).catch((e) => setError(e.message));
  }, []);

  const debt = Number(account?.debt ?? 0);

  return (
    <div>
      <PageHeader title="Оплаты и долг" />
      <ErrorBox error={error} />
      {account && (
        <div className="stats">
          <div className={`card stat ${debt > 0 ? "stat-warn" : ""}`}>
            <div className="stat-value">{fmtMoney(Math.abs(debt))}</div>
            <div className="stat-label">{debt > 0 ? "Ваш долг" : debt < 0 ? "Ваш аванс" : "Долга нет"}</div>
          </div>
          <div className="card stat">
            <div className="stat-value">{fmtMoney(account.billed)}</div>
            <div className="stat-label">Проведено сессий на сумму</div>
          </div>
          <div className="card stat">
            <div className="stat-value">{fmtMoney(account.paid)}</div>
            <div className="stat-label">Оплачено</div>
          </div>
          <div className="card stat">
            <div className="stat-value">{account.discount_percent}%</div>
            <div className="stat-label">Ваша скидка</div>
          </div>
        </div>
      )}
      <h2 className="section-title">История оплат</h2>
      <div className="card table-wrap">
        <table>
          <thead><tr><th>Дата</th><th>Способ</th><th>Сессия</th><th className="num">Сумма</th></tr></thead>
          <tbody>
            {payments?.map((p) => (
              <tr key={p.id}>
                <td>{fmtDateTime(p.paid_at)}</td>
                <td>{PAYMENT_METHOD[p.method]}</td>
                <td>{p.booking_id ? `№${p.booking_id}` : "Аванс"}</td>
                <td className="num">{fmtMoney(p.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {payments?.length === 0 && <Empty>Оплат пока нет</Empty>}
      </div>
      <p className="muted portal-note">В долг входят только проведённые сессии. Оплата принимается в студии.</p>
    </div>
  );
}
