import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, Empty, ErrorBox, PageHeader } from "../components/ui";
import { BOOKING_STATUS, fmtDateTime, fmtMoney, fmtTime } from "../format";
import type { Booking } from "../types";
import { statusKind } from "./BookingsPage";

interface Dashboard {
  clients_total: number;
  active_projects: number;
  bookings_today: number;
  revenue_month: string;
  billed_month: string;
  total_debt: string;
  equipment_in_repair: number;
  upcoming: Booking[];
}

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<Dashboard>("/reports/dashboard").then(setData).catch((e) => setError(e.message));
  }, []);

  const stats = data
    ? [
        { label: "Сессий сегодня", value: data.bookings_today, to: "/bookings" },
        { label: "Активных проектов", value: data.active_projects, to: "/projects" },
        { label: "Клиентов", value: data.clients_total, to: "/clients" },
        { label: "Поступления за месяц", value: fmtMoney(data.revenue_month), to: "/payments" },
        { label: "Оказано услуг за месяц", value: fmtMoney(data.billed_month), to: "/reports" },
        { label: "Задолженность клиентов", value: fmtMoney(data.total_debt), to: "/reports", warn: Number(data.total_debt) > 0 },
        { label: "Оборудование в ремонте", value: data.equipment_in_repair, to: "/equipment", warn: data.equipment_in_repair > 0 },
      ]
    : [];

  return (
    <div>
      <PageHeader title="Сводка" />
      <ErrorBox error={error} />
      <div className="stats">
        {stats.map((s) => (
          <Link key={s.label} to={s.to} className={`card stat ${s.warn ? "stat-warn" : ""}`}>
            <div className="stat-value">{s.value}</div>
            <div className="stat-label">{s.label}</div>
          </Link>
        ))}
      </div>

      <h2 className="section-title">Ближайшие сессии</h2>
      <div className="card table-wrap">
        <table>
          <thead>
            <tr><th>Когда</th><th>Клиент</th><th>Зал</th><th>Звукорежиссёр</th><th>Услуга</th><th>Статус</th><th className="num">Сумма</th></tr>
          </thead>
          <tbody>
            {data?.upcoming.map((b) => (
              <tr key={b.id}>
                <td>{fmtDateTime(b.start_time)}–{fmtTime(b.end_time)}</td>
                <td>{b.client.stage_name || b.client.full_name}</td>
                <td>{b.room.name}</td>
                <td>{b.engineer?.full_name ?? "—"}</td>
                <td>{b.service?.name ?? "—"}</td>
                <td><Badge kind={statusKind[b.status]}>{BOOKING_STATUS[b.status]}</Badge></td>
                <td className="num">{fmtMoney(b.total_cost)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {data && data.upcoming.length === 0 && <Empty>Запланированных сессий нет</Empty>}
      </div>
    </div>
  );
}
