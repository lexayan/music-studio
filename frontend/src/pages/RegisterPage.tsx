import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorBox, FormField, type FieldDef } from "../components/ui";

const FIELDS: FieldDef[] = [
  { name: "full_name", label: "ФИО или название группы", required: true },
  { name: "stage_name", label: "Сценическое имя" },
  { name: "phone", label: "Телефон", required: true, placeholder: "+375 29 000-00-00" },
  { name: "email", label: "E-mail", type: "email" },
  { name: "username", label: "Логин (латиницей)", required: true },
  { name: "password", label: "Пароль (не менее 6 символов)", type: "password", required: true },
];

export default function RegisterPage() {
  const { user, register } = useAuth();
  const [data, setData] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register({ ...data, stage_name: data.stage_name || null, email: data.email || null });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <h1>Регистрация клиента</h1>
        <p className="muted">Запись в студию онлайн, история сессий и оплат</p>
        {FIELDS.map((f) => (
          <FormField key={f.name} field={f} value={data[f.name]} onChange={(v) => setData({ ...data, [f.name]: String(v ?? "") })} />
        ))}
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Создаём…" : "Зарегистрироваться"}</button>
        <p className="muted">Уже есть логин? <Link className="link" to="/login">Войти</Link></p>
        <p className="muted small-note">Если вы уже были в студии, попросите менеджера выдать вход: тогда в кабинете будет ваша история и скидка.</p>
      </form>
    </div>
  );
}
