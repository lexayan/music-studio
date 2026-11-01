import { useEffect, useState } from "react";
import { api } from "../api";
import { Empty, ErrorBox, PageHeader } from "../components/ui";
import { downloadCsv, fmtMoney, todayStr } from "../format";

interface MonthRevenue { month: string; paid: string; billed: string }
interface RoomUtil { room_id: number; room_name: string; sessions: number; hours: number; utilization_percent: number; revenue: string }
interface EngineerLoad { engineer_id: number; full_name: string; sessions: number; hours: number; revenue: string }
interface Balance { client_id: number; full_name: string; stage_name: string | null; billed: string; paid: string; debt: string }

const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
const monthLabel = (m: string) => `${MONTHS[Number(m.slice(5)) - 1]} ${m.slice(2, 4)}`;

export default function ReportsPage() {
  const [from, setFrom] = useState(todayStr().slice(0, 8) + "01");
  const [to, setTo] = useState(todayStr());
  const [revenue, setRevenue] = useState<MonthRevenue[]>([]);
  const [rooms, setRooms] = useState<RoomUtil[]>([]);
  const [engineers, setEngineers] = useState<EngineerLoad[]>([]);
  const [balances, setBalances] = useState<Balance[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<MonthRevenue[]>("/reports/revenue", { months: 6 }).then(setRevenue).catch((e) => setError(e.message));
    api.get<Balance[]>("/reports/balances").then(setBalances).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const period = { date_from: from, date_to: to };
    api.get<RoomUtil[]>("/reports/rooms", period).then(setRooms).catch((e) => setError(e.message));
    api.get<EngineerLoad[]>("/reports/engineers", period).then(setEngineers).catch((e) => setError(e.message));
  }, [from, to]);

  const maxRevenue = Math.max(1, ...revenue.flatMap((r) => [Number(r.paid), Number(r.billed)]));

  return (
    <div>
      <PageHeader title="Отчёты" />
      <ErrorBox error={error} />

      <div className="card report">
        <div className="report-head">
          <h2>Выручка по месяцам</h2>
          <div className="legend"><i className="lg-paid" /> поступило оплат <i className="lg-billed" /> оказано услуг</div>
        </div>
        <div className="bars">
          {revenue.map((r) => (
            <div key={r.month} className="bar-group" title={`Оплачено ${fmtMoney(r.paid)}, оказано ${fmtMoney(r.billed)}`}>
              <div className="bar-pair">
                <div className="bar bar-paid" style={{ height: `${(Number(r.paid) / maxRevenue) * 100}%` }} />
                <div className="bar bar-billed" style={{ height: `${(Number(r.billed) / maxRevenue) * 100}%` }} />
              </div>
              <div className="bar-label">{monthLabel(r.month)}</div>
              <div className="bar-value">{fmtMoney(r.paid)}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="toolbar card">
        <b>Период:</b>
        <label>с <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
        <label>по <input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
      </div>

      <div className="report-grid">
        <div className="card report">
          <div className="report-head">
            <h2>Загрузка залов</h2>
            <button className="btn btn-sm" onClick={() => downloadCsv(`zaly_${from}_${to}.csv`,
              ["Зал", "Сессий", "Часов", "Загрузка %", "Выручка"],
              rooms.map((r) => [r.room_name, r.sessions, r.hours, r.utilization_percent, r.revenue]))}>CSV</button>
          </div>
          <table>
            <thead><tr><th>Зал</th><th className="num">Сессий</th><th className="num">Часов</th><th>Загрузка</th><th className="num">Выручка</th></tr></thead>
            <tbody>
              {rooms.map((r) => (
                <tr key={r.room_id}>
                  <td>{r.room_name}</td>
                  <td className="num">{r.sessions}</td>
                  <td className="num">{r.hours}</td>
                  <td><div className="meter"><div style={{ width: `${Math.min(r.utilization_percent, 100)}%` }} /><span>{r.utilization_percent}%</span></div></td>
                  <td className="num">{fmtMoney(r.revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card report">
          <div className="report-head">
            <h2>Нагрузка звукорежиссёров</h2>
            <button className="btn btn-sm" onClick={() => downloadCsv(`inzhenery_${from}_${to}.csv`,
              ["Звукорежиссёр", "Сессий", "Часов", "Выручка"],
              engineers.map((r) => [r.full_name, r.sessions, r.hours, r.revenue]))}>CSV</button>
          </div>
          <table>
            <thead><tr><th>Звукорежиссёр</th><th className="num">Сессий</th><th className="num">Часов</th><th className="num">Выручка</th></tr></thead>
            <tbody>
              {engineers.map((r) => (
                <tr key={r.engineer_id}>
                  <td>{r.full_name}</td>
                  <td className="num">{r.sessions}</td>
                  <td className="num">{r.hours}</td>
                  <td className="num">{fmtMoney(r.revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card report">
        <div className="report-head">
          <h2>Взаиморасчёты с клиентами</h2>
          <button className="btn btn-sm" onClick={() => downloadCsv("vzaimoraschety.csv",
            ["Клиент", "Псевдоним", "Оказано", "Оплачено", "Долг"],
            balances.map((b) => [b.full_name, b.stage_name ?? "", b.billed, b.paid, b.debt]))}>CSV</button>
        </div>
        <table>
          <thead><tr><th>Клиент</th><th className="num">Оказано услуг</th><th className="num">Оплачено</th><th className="num">Долг / аванс</th></tr></thead>
          <tbody>
            {balances.map((b) => {
              const debt = Number(b.debt);
              return (
                <tr key={b.client_id}>
                  <td>{b.full_name}{b.stage_name && <span className="muted"> ({b.stage_name})</span>}</td>
                  <td className="num">{fmtMoney(b.billed)}</td>
                  <td className="num">{fmtMoney(b.paid)}</td>
                  <td className={`num ${debt > 0 ? "text-danger" : debt < 0 ? "text-ok" : ""}`}>
                    {debt > 0 ? fmtMoney(debt) : debt < 0 ? `аванс ${fmtMoney(-debt)}` : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {balances.length === 0 && <Empty />}
        <p className="muted small">Оказано услуг — сумма проведённых сессий. Оплаты сверх этой суммы считаются авансом.</p>
      </div>
    </div>
  );
}
