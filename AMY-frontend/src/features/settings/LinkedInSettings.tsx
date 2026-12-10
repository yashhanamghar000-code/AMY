import { useCallback, useEffect, useState } from "react";

import { useRouter } from "../../app/router";
import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { connect, disconnect, getStatus } from "../../services/api/linkedin";
import type { LinkedInStatus } from "../../types/account";
import { formatDateTime } from "../../utils/time";

const RESULT_MESSAGES: Record<string, { kind: "success" | "error"; text: string }> = {
  connected: { kind: "success", text: "LinkedIn connected." },
  error: { kind: "error", text: "LinkedIn did not complete the connection. Please try again." },
  forbidden: { kind: "error", text: "Only admins can connect LinkedIn." },
};

export function LinkedInSettings() {
  const { can, workspace } = useAuth();
  const { search } = useRouter();
  const [status, setStatus] = useState<LinkedInStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const result = RESULT_MESSAGES[search.get("linkedin") ?? ""];

  const load = useCallback(async () => {
    try {
      setStatus(await getStatus());
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const onConnect = async () => {
    setBusy(true);
    setError("");
    try {
      const data = await connect();
      if (data.mode === "oauth" && data.authorize_url) {
        window.location.assign(data.authorize_url);
        return;
      }
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const onDisconnect = async () => {
    if (!window.confirm("Disconnect LinkedIn? Scheduled posts will fail until you reconnect.")) {
      return;
    }
    setBusy(true);
    try {
      await disconnect();
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!status) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  return (
    <div className="panel card form">
      <p className="muted">Each company connects its own LinkedIn account. AMY only posts what you approved.</p>
      {result && <Notice kind={result.kind}>{result.text}</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      {status.mock_mode && (
        <Notice>Demo mode: connecting creates a simulated LinkedIn account and nothing is really posted.</Notice>
      )}
      {!status.mock_mode && !status.oauth_configured && (
        <Notice kind="error">The server has no LinkedIn app configured yet (LINKEDIN_CLIENT_ID / SECRET).</Notice>
      )}

      {status.connected ? (
        <div className="connection-card">
          <div>
            <strong>{status.display_name}</strong>
            <span className="muted small">
              {status.account_type} · connected {formatDateTime(status.connected_at)}
              {status.expires_at ? ` · token expires ${formatDateTime(status.expires_at)}` : ""}
            </span>
          </div>
          {can("manage_linkedin") && (
            <button className="btn btn-ghost-danger" type="button" onClick={() => void onDisconnect()} disabled={busy}>
              Disconnect
            </button>
          )}
        </div>
      ) : (
        <div className="connection-card">
          <div>
            <strong>Not connected</strong>
            <span className="muted small">Connect to publish and schedule posts.</span>
          </div>
          {can("manage_linkedin") ? (
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => void onConnect()}
              disabled={busy || (!status.mock_mode && !status.oauth_configured)}
            >
              {busy ? "Connecting…" : "Connect LinkedIn"}
            </button>
          ) : (
            <span className="muted small">Ask an admin to connect.</span>
          )}
        </div>
      )}
    </div>
  );
}
