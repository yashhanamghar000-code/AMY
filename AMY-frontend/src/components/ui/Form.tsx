import type { ReactNode } from "react";

import { ApiError } from "../../services/api/errors";

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.status === 0 ? "Cannot reach the AMY server. Is it running?" : error.message;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

interface FieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
  hint?: string;
  required?: boolean;
  autoComplete?: string;
  disabled?: boolean;
  maxLength?: number;
}

export function TextField({ label, value, onChange, type = "text", hint, ...rest }: FieldProps) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <input type={type} value={value} onChange={(event) => onChange(event.target.value)} {...rest} />
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

export function TextArea({
  label,
  value,
  onChange,
  hint,
  rows = 4,
  ...rest
}: FieldProps & { rows?: number }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <textarea rows={rows} value={value} onChange={(event) => onChange(event.target.value)} {...rest} />
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

/** Edit a list of short strings as comma- or line-separated text. */
export function ListField({
  label,
  value,
  onChange,
  hint = "Separate items with commas or new lines.",
  ...rest
}: Omit<FieldProps, "value" | "onChange"> & { value: string[]; onChange: (value: string[]) => void }) {
  return (
    <TextArea
      label={label}
      rows={2}
      hint={hint}
      value={value.join(", ")}
      onChange={(text) =>
        onChange(
          text
            .split(/[,\n]/)
            .map((item) => item.trim())
            .filter((item, index, all) => item.length > 0 || index === all.length - 1)
        )
      }
      {...rest}
    />
  );
}

export function cleanList(value: string[]): string[] {
  return value.map((item) => item.trim()).filter(Boolean);
}

export function Notice({ kind = "info", children }: { kind?: "info" | "error" | "success"; children: ReactNode }) {
  return (
    <div className={`notice notice-${kind}`} role={kind === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

export function Badge({ children, tone }: { children: ReactNode; tone?: string }) {
  return <span className={`badge ${tone ? `badge-${tone}` : ""}`}>{children}</span>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="loading">{label}</div>;
}
