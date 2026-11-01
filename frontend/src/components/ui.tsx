import { useEffect, type ReactNode } from "react";

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className={`modal ${wide ? "modal-wide" : ""}`} onMouseDown={(e) => e.stopPropagation()} role="dialog" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Закрыть">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Badge({ kind, children }: { kind: string; children: ReactNode }) {
  return <span className={`badge badge-${kind}`}>{children}</span>;
}

export function ErrorBox({ error }: { error: string | null }) {
  return error ? <div className="error-box">{error}</div> : null;
}

export function Empty({ children = "Нет данных" }: { children?: ReactNode }) {
  return <div className="empty">{children}</div>;
}

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="page-header">
      <h1>{title}</h1>
      <div className="page-actions">{children}</div>
    </div>
  );
}

export interface Option {
  value: string | number;
  label: string;
}

export type FieldType = "text" | "email" | "number" | "textarea" | "select" | "checkbox" | "date" | "datetime" | "password";

export interface FieldDef {
  name: string;
  label: string;
  type?: FieldType;
  required?: boolean;
  options?: Option[];
  placeholder?: string;
  step?: string;
  min?: number;
  max?: number;
  full?: boolean; // span the whole form row
}

export function FormField({ field, value, onChange }: { field: FieldDef; value: unknown; onChange: (v: unknown) => void }) {
  const t = field.type ?? "text";
  const common = { id: field.name, name: field.name, required: field.required, placeholder: field.placeholder };
  let input: ReactNode;
  if (t === "textarea") {
    input = <textarea {...common} rows={3} value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)} />;
  } else if (t === "select") {
    input = (
      <select {...common} value={value == null ? "" : String(value)} onChange={(e) => onChange(e.target.value)}>
        <option value="">{field.required ? "— выберите —" : "— не указано —"}</option>
        {field.options?.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    );
  } else if (t === "checkbox") {
    return (
      <label className={`field field-check ${field.full ? "full" : ""}`}>
        <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} />
        <span>{field.label}</span>
      </label>
    );
  } else {
    const htmlType = t === "datetime" ? "datetime-local" : t;
    input = (
      <input
        {...common}
        type={htmlType}
        step={field.step}
        min={field.min}
        max={field.max}
        value={value == null ? "" : String(value)}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }
  return (
    <label className={`field ${field.full || t === "textarea" ? "full" : ""}`} htmlFor={field.name}>
      <span>{field.label}{field.required && " *"}</span>
      {input}
    </label>
  );
}
