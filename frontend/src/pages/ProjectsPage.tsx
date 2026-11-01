import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Empty, ErrorBox, FormField, Modal, PageHeader, type FieldDef } from "../components/ui";
import { PROJECT_STATUS, TRACK_STATUS, fmtDate, fmtDuration, toOptions } from "../format";
import type { Client, Engineer, Project, Track } from "../types";

const projectKind: Record<string, string> = {
  planned: "muted", in_progress: "info", mixing: "warn", mastering: "warn", completed: "ok", cancelled: "danger",
};

export default function ProjectsPage() {
  const { canEdit } = useAuth();
  const [projects, setProjects] = useState<Project[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [engineers, setEngineers] = useState<Engineer[]>([]);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<{ id?: number; data: Record<string, string> } | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);

  const load = useCallback(() => {
    api.get<Project[]>("/projects", { status, q })
      .then((p) => { setProjects(p); setError(null); })
      .catch((e) => setError(e.message));
  }, [status, q]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  useEffect(() => {
    api.get<Client[]>("/clients").then(setClients);
    api.get<Engineer[]>("/engineers").then(setEngineers);
  }, []);

  const fields: FieldDef[] = [
    { name: "title", label: "Название", required: true, full: true },
    { name: "client_id", label: "Клиент", type: "select", required: true,
      options: clients.map((c) => ({ value: c.id, label: c.stage_name || c.full_name })) },
    { name: "engineer_id", label: "Ведущий звукорежиссёр", type: "select",
      options: engineers.map((e) => ({ value: e.id, label: e.full_name })) },
    { name: "genre", label: "Жанр" },
    { name: "status", label: "Этап", type: "select", required: true, options: toOptions(PROJECT_STATUS) },
    { name: "start_date", label: "Дата начала", type: "date" },
    { name: "deadline", label: "Дедлайн", type: "date" },
    { name: "notes", label: "Примечания", type: "textarea" },
  ];

  const openForm = (p?: Project) => {
    setFormError(null);
    setForm({
      id: p?.id,
      data: Object.fromEntries(fields.map((f) => [f.name, String((p as unknown as Record<string, unknown>)?.[f.name] ?? (f.name === "status" ? "planned" : ""))])),
    });
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const d = form.data;
    const body = {
      title: d.title, client_id: Number(d.client_id), engineer_id: d.engineer_id ? Number(d.engineer_id) : null,
      genre: d.genre || null, status: d.status, start_date: d.start_date || null, deadline: d.deadline || null, notes: d.notes || null,
    };
    try {
      if (form.id) await api.patch(`/projects/${form.id}`, body);
      else await api.post("/projects", body);
      setForm(null);
      load();
    } catch (err) {
      setFormError((err as Error).message);
    }
  };

  const remove = async (p: Project) => {
    if (!confirm(`Удалить проект «${p.title}» вместе с треками?`)) return;
    await api.del(`/projects/${p.id}`).catch((e) => alert(e.message));
    load();
  };

  return (
    <div>
      <PageHeader title="Проекты">
        <input className="search" placeholder="Поиск…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Все этапы</option>
          {toOptions(PROJECT_STATUS).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
        {canEdit && <button className="btn btn-primary" onClick={() => openForm()}>+ Новый проект</button>}
      </PageHeader>
      <ErrorBox error={error} />

      <div className="project-list">
        {projects.map((p) => {
          const done = p.tracks.filter((t) => t.status === "done").length;
          const overdue = p.deadline && p.status !== "completed" && p.status !== "cancelled" && new Date(p.deadline) < new Date();
          return (
            <div key={p.id} className="card project">
              <div className="project-head" onClick={() => setOpen(open === p.id ? null : p.id)}>
                <div>
                  <div className="project-title">{p.title}</div>
                  <div className="muted">
                    {p.client.stage_name || p.client.full_name}{p.genre && ` · ${p.genre}`}
                    {p.engineer && ` · ${p.engineer.full_name}`}
                  </div>
                </div>
                <div className="project-meta">
                  <Badge kind={projectKind[p.status]}>{PROJECT_STATUS[p.status]}</Badge>
                  <span className={overdue ? "text-danger" : "muted"}>дедлайн {fmtDate(p.deadline)}</span>
                  <span className="muted">треки {done}/{p.tracks.length}</span>
                </div>
              </div>
              {p.tracks.length > 0 && (
                <div className="progress"><div style={{ width: `${(done / p.tracks.length) * 100}%` }} /></div>
              )}
              {open === p.id && (
                <div className="project-body">
                  {p.notes && <p className="muted">{p.notes}</p>}
                  <TrackTable project={p} canEdit={canEdit} onChange={load} />
                  {canEdit && (
                    <div className="form-actions">
                      <button className="btn" onClick={() => openForm(p)}>Изменить проект</button>
                      <button className="btn btn-danger" onClick={() => remove(p)}>Удалить</button>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
        {projects.length === 0 && <div className="card"><Empty>Проектов нет</Empty></div>}
      </div>

      {form && (
        <Modal title={form.id ? "Редактирование проекта" : "Новый проект"} onClose={() => setForm(null)}>
          <form className="form-grid" onSubmit={submit}>
            {fields.map((f) => (
              <FormField key={f.name} field={f} value={form.data[f.name]}
                onChange={(v) => setForm({ ...form, data: { ...form.data, [f.name]: String(v ?? "") } })} />
            ))}
            <div className="full"><ErrorBox error={formError} /></div>
            <div className="form-actions full">
              <button type="button" className="btn" onClick={() => setForm(null)}>Отмена</button>
              <button type="submit" className="btn btn-primary">Сохранить</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}

function TrackTable({ project, canEdit, onChange }: { project: Project; canEdit: boolean; onChange: () => void }) {
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState("");

  const parseDuration = (v: string) => {
    if (!v) return null;
    const [m, s] = v.split(":").map(Number);
    return s === undefined ? m : m * 60 + s;
  };

  const add = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    await api.post(`/projects/${project.id}/tracks`, {
      title, duration_sec: parseDuration(duration), position: project.tracks.length + 1,
    }).catch((err) => alert(err.message));
    setTitle("");
    setDuration("");
    onChange();
  };

  const setStatus = async (t: Track, status: string) => {
    await api.patch(`/projects/${project.id}/tracks/${t.id}`, { status }).catch((err) => alert(err.message));
    onChange();
  };

  const remove = async (t: Track) => {
    if (!confirm(`Удалить трек «${t.title}»?`)) return;
    await api.del(`/projects/${project.id}/tracks/${t.id}`).catch((err) => alert(err.message));
    onChange();
  };

  return (
    <div>
      <table className="tracks">
        <thead>
          <tr><th>#</th><th>Трек</th><th>Длительность</th><th>Этап</th>{canEdit && <th />}</tr>
        </thead>
        <tbody>
          {project.tracks.map((t) => (
            <tr key={t.id}>
              <td>{t.position}</td>
              <td>{t.title}</td>
              <td>{fmtDuration(t.duration_sec)}</td>
              <td>
                <select value={t.status} onChange={(e) => setStatus(t, e.target.value)}>
                  {toOptions(TRACK_STATUS).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </td>
              {canEdit && <td className="row-actions"><button className="btn btn-sm btn-danger" onClick={() => remove(t)}>✕</button></td>}
            </tr>
          ))}
        </tbody>
      </table>
      <form className="track-add" onSubmit={add}>
        <input placeholder="Название нового трека" value={title} onChange={(e) => setTitle(e.target.value)} />
        <input placeholder="мм:сс" value={duration} onChange={(e) => setDuration(e.target.value)} pattern="\d{1,2}(:\d{2})?" />
        <button className="btn btn-sm" type="submit">+ Трек</button>
      </form>
    </div>
  );
}
