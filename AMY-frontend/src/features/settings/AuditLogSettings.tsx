import { useEffect, useState } from "react";

import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { getAuditLog } from "../../services/api/workspaces";
import type { AuditEntry } from "../../types/account";
import { formatDateTime } from "../../utils/time";

export function AuditLogSettings() {
  const { workspace } = useAuth();
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAuditLog().then(setEntries).catch((err) => setError(errorMessage(err)));
  }, [workspace?.id]);

  if (!entries) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  return (
    <div className="panel card">
      <p className="muted">Who did what in this workspace (latest 100 actions).</p>
      <table className="table">
        <thead>
          <tr>
            <th>When</th>
            <th>Who</th>
            <th>Action</th>
            <th>Target</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.id}>
              <td className="nowrap">{formatDateTime(entry.created_at)}</td>
              <td>{entry.user_email ?? "system"}</td>
              <td>
                <code>{entry.action}</code>
              </td>
              <td className="muted">{entry.target ?? ""}</td>
            </tr>
          ))}
          {entries.length === 0 && (
            <tr>
              <td colSpan={4} className="muted">
                Nothing yet.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
