export const fmtMoney = (v: string | number | null | undefined) => {
  if (v == null) return "—";
  const n = Number(v);
  // Kopecks only when there are any: "85 Br", but "242,25 Br".
  const digits = Number.isInteger(n) ? 0 : 2;
  return `${n.toLocaleString("ru-RU", { minimumFractionDigits: digits, maximumFractionDigits: 2 })} Br`;
};

export const fmtDate = (iso: string | null | undefined) =>
  iso ? new Date(iso.length === 10 ? `${iso}T00:00` : iso).toLocaleDateString("ru-RU") : "—";

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

export const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });

export const fmtDuration = (sec: number | null) =>
  sec == null ? "—" : `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;

const pad = (n: number) => String(n).padStart(2, "0");

/** ISO string -> value for <input type="datetime-local"> in the browser's time zone. */
export const toLocalInput = (iso: string) => {
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

export const fromLocalInput = (v: string) => new Date(v).toISOString();

export const todayStr = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

export const addDays = (dateStr: string, days: number) => {
  const d = new Date(`${dateStr}T00:00`);
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

export const BOOKING_STATUS: Record<string, string> = {
  scheduled: "Запланирована",
  confirmed: "Подтверждена",
  completed: "Проведена",
  cancelled: "Отменена",
};

export const PROJECT_STATUS: Record<string, string> = {
  planned: "Запланирован",
  in_progress: "Запись",
  mixing: "Сведение",
  mastering: "Мастеринг",
  completed: "Завершён",
  cancelled: "Отменён",
};

export const TRACK_STATUS: Record<string, string> = {
  recording: "Запись",
  editing: "Редактура",
  mixing: "Сведение",
  mastering: "Мастеринг",
  done: "Готов",
};

export const EQUIPMENT_STATUS: Record<string, string> = {
  available: "Доступно",
  in_use: "Используется",
  repair: "В ремонте",
  decommissioned: "Списано",
};

export const SERVICE_UNIT: Record<string, string> = { hour: "за час", track: "за трек", fixed: "фикс." };

export const PAYMENT_METHOD: Record<string, string> = { cash: "Наличные", card: "Карта", transfer: "Перевод" };

export const ROLE: Record<string, string> = { admin: "Администратор", manager: "Менеджер", engineer: "Звукорежиссёр", client: "Клиент" };

export const toOptions = (map: Record<string, string>) => Object.entries(map).map(([value, label]) => ({ value, label }));

export function downloadCsv(filename: string, header: string[], rows: (string | number)[][]) {
  const esc = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
  const csv = "﻿" + [header, ...rows].map((r) => r.map(esc).join(";")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}
