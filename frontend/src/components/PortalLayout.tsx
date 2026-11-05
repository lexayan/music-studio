import { useState, type FormEvent } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorBox, FormField, Modal } from "./ui";

const NAV = [
  { to: "/portal", label: "Записаться", end: true },
  { to: "/portal/bookings", label: "Мои сессии" },
  { to: "/portal/balance", label: "Оплаты и долг" },
];

export default function PortalLayout() {
  const { user, logout } = useAuth();
  const [changing, setChanging] = useState(false);

  return (
    <div className="portal">
      <header className="portal-head">
        <div className="brand">
          <span className="brand-icon">🎙</span>
          <div>
            <div className="brand-title">Студия</div>
            <div className="brand-sub">Личный кабинет</div>
          </div>
        </div>
        <nav>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? "active" : "")}>{n.label}</NavLink>
          ))}
        </nav>
        <div className="portal-user">
          <span>{user?.full_name}</span>
          <button className="btn btn-sm btn-ghost" onClick={() => setChanging(true)}>Пароль</button>
          <button className="btn btn-sm btn-ghost" onClick={logout}>Выйти</button>
        </div>
      </header>
      <main className="portal-content">
        <Outlet />
      </main>
      {changing && <PasswordModal onClose={() => setChanging(false)} />}
    </div>
  );
}

function PasswordModal({ onClose }: { onClose: () => void }) {
  const [data, setData] = useState({ old_password: "", new_password: "" });
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/auth/change-password", data);
      onClose();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <Modal title="Смена пароля" onClose={onClose}>
      <form className="form-grid" onSubmit={submit}>
        <FormField field={{ name: "old_password", label: "Текущий пароль", type: "password", required: true, full: true }}
          value={data.old_password} onChange={(v) => setData({ ...data, old_password: String(v) })} />
        <FormField field={{ name: "new_password", label: "Новый пароль (не менее 6 символов)", type: "password", required: true, full: true }}
          value={data.new_password} onChange={(v) => setData({ ...data, new_password: String(v) })} />
        <div className="full"><ErrorBox error={error} /></div>
        <div className="form-actions full">
          <button type="button" className="btn" onClick={onClose}>Отмена</button>
          <button type="submit" className="btn btn-primary">Сохранить</button>
        </div>
      </form>
    </Modal>
  );
}
