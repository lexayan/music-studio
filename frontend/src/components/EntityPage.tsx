import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorBox, FormField, Modal, PageHeader, type FieldDef, type Option } from "./ui";

type Row = { id: number } & Record<string, unknown>;

export interface Column<T> {
  key: string;
  label: string;
  render?: (row: T) => ReactNode;
  align?: "right";
}

export interface RefSource {
  endpoint: string;
  label: (item: Row) => string;
}

interface Props<T extends Row> {
  title: string;
  endpoint: string;
  columns: Column<T>[];
  fields: FieldDef[];
  refs?: Record<string, RefSource>;
  defaults?: Record<string, unknown>;
  /** Last-chance transform of the form before sending; `editing` is true on PATCH. */
  toPayload?: (data: Record<string, unknown>, editing: boolean) => Record<string, unknown>;
  editable?: boolean;
  searchable?: boolean;
  /** Extra buttons in a row; `reload` refreshes the table after their action. */
  rowActions?: (row: T, reload: () => void) => ReactNode;
  /** Fields required only when creating (e.g. password). */
  createOnly?: string[];
}

export default function EntityPage<T extends Row>({
  title, endpoint, columns, fields, refs = {}, defaults = {}, toPayload, editable, searchable = true, createOnly = [], rowActions,
}: Props<T>) {
  const { canEdit } = useAuth();
  const allowEdit = editable ?? canEdit;
  const [rows, setRows] = useState<T[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<T | null>(null);
  const [form, setForm] = useState<Record<string, unknown> | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [options, setOptions] = useState<Record<string, Option[]>>({});

  const load = useCallback(() => {
    setLoading(true);
    api
      .get<T[]>(endpoint, { q: searchable ? q : undefined })
      .then((data) => { setRows(data); setError(null); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [endpoint, q, searchable]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  const refsKey = JSON.stringify(Object.keys(refs));
  useEffect(() => {
    Object.entries(refs).forEach(([name, src]) => {
      api.get<Row[]>(src.endpoint).then((items) =>
        setOptions((o) => ({ ...o, [name]: items.map((i) => ({ value: i.id, label: src.label(i) })) })),
      );
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refsKey]);

  const resolvedFields = useMemo(
    () =>
      fields.map((f) => ({
        ...f,
        options: f.options ?? options[f.name],
        required: f.required && !(editing && createOnly.includes(f.name)),
      })),
    [fields, options, editing, createOnly],
  );

  const openCreate = () => {
    setEditing(null);
    setFormError(null);
    setForm(Object.fromEntries(fields.map((f) => [f.name, defaults[f.name] ?? (f.type === "checkbox" ? false : "")])));
  };

  const openEdit = (row: T) => {
    setEditing(row);
    setFormError(null);
    setForm(Object.fromEntries(fields.map((f) => [f.name, createOnly.includes(f.name) ? "" : row[f.name] ?? ""])));
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form) return;
    let data: Record<string, unknown> = {};
    for (const f of fields) {
      let v = form[f.name];
      if (v === "") v = null;
      else if (v != null && (f.type === "number" || (f.type === "select" && refs[f.name]))) v = Number(v);
      if (editing && createOnly.includes(f.name) && v == null) continue;
      data[f.name] = v;
    }
    if (toPayload) data = toPayload(data, Boolean(editing));
    try {
      if (editing) await api.patch(`${endpoint}/${editing.id}`, data);
      else await api.post(endpoint, data);
      setForm(null);
      load();
    } catch (err) {
      setFormError((err as Error).message);
    }
  };

  const remove = async (row: T) => {
    if (!confirm("Удалить запись? Действие необратимо.")) return;
    try {
      await api.del(`${endpoint}/${row.id}`);
      load();
    } catch (err) {
      alert((err as Error).message);
    }
  };

  return (
    <div>
      <PageHeader title={title}>
        {searchable && <input className="search" placeholder="Поиск…" value={q} onChange={(e) => setQ(e.target.value)} />}
        {allowEdit && <button className="btn btn-primary" onClick={openCreate}>+ Добавить</button>}
      </PageHeader>
      <ErrorBox error={error} />
      <div className="card table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((c) => <th key={c.key} className={c.align === "right" ? "num" : ""}>{c.label}</th>)}
              {allowEdit && <th />}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                {columns.map((c) => (
                  <td key={c.key} className={c.align === "right" ? "num" : ""}>
                    {c.render ? c.render(row) : String(row[c.key] ?? "—")}
                  </td>
                ))}
                {allowEdit && (
                  <td className="row-actions">
                    {rowActions?.(row, load)}
                    <button className="btn btn-sm" onClick={() => openEdit(row)}>Изменить</button>
                    <button className="btn btn-sm btn-danger" onClick={() => remove(row)}>Удалить</button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {!loading && rows.length === 0 && <Empty />}
      </div>

      {form && (
        <Modal title={editing ? "Редактирование" : "Новая запись"} onClose={() => setForm(null)}>
          <form onSubmit={submit} className="form-grid">
            {resolvedFields.map((f) => (
              <FormField key={f.name} field={f} value={form[f.name]} onChange={(v) => setForm({ ...form, [f.name]: v })} />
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
