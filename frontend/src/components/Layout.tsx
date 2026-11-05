import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { ROLE } from "../format";

const NAV = [
  { to: "/", label: "Сводка", icon: "◉", end: true },
  { to: "/bookings", label: "Бронирования", icon: "▦" },
  { to: "/projects", label: "Проекты", icon: "♫" },
  { to: "/clients", label: "Клиенты", icon: "☺" },
  { to: "/payments", label: "Оплаты", icon: "Br" },
  { to: "/rooms", label: "Залы", icon: "▣" },
  { to: "/engineers", label: "Звукорежиссёры", icon: "🎧" },
  { to: "/equipment", label: "Оборудование", icon: "🎛" },
  { to: "/services", label: "Услуги и прайс", icon: "☰" },
  { to: "/reports", label: "Отчёты", icon: "▤" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon">🎙</span>
          <div>
            <div className="brand-title">Студия</div>
            <div className="brand-sub">АИС звукозаписи</div>
          </div>
        </div>
        <nav>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? "active" : "")}>
              <span className="nav-icon">{n.icon}</span>{n.label}
            </NavLink>
          ))}
          {user?.role === "admin" && (
            <NavLink to="/users" className={({ isActive }) => (isActive ? "active" : "")}>
              <span className="nav-icon">⚙</span>Пользователи
            </NavLink>
          )}
        </nav>
        <div className="sidebar-user">
          <div className="user-name">{user?.full_name}</div>
          <div className="user-role">{user && ROLE[user.role]}</div>
          <button className="btn btn-sm btn-ghost" onClick={logout}>Выйти</button>
        </div>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
