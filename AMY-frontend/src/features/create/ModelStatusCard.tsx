import { useCallback, useEffect, useState } from "react";

import { Badge, errorMessage, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { getModelStatus, releaseModels } from "../../services/api/creative";
import type { ModelInfo, ModelStatus } from "../../types/creative";

const TONE: Record<string, string> = {
  ready: "ok",
  loaded: "info",
  mock: "muted",
  hosted: "ok",
  not_installed: "warn",
  not_running: "danger",
  not_configured: "danger",
};

function mb(value: number | null | undefined): string {
  return value == null ? "—" : `${(value / 1024).toFixed(1)} GB`;
}

function ModelRow({ info, detailed }: { info: ModelInfo; detailed: boolean }) {
  return (
    <div className="model-row">
      <div className="model-row-head">
        <strong>{info.label}</strong>
        <Badge tone={TONE[info.state] ?? "muted"}>{info.state_label}</Badge>
      </div>
      {detailed && info.model && (
        <div className="muted small">
          {info.model}
          {info.vram_mb ? ` · ${mb(info.vram_mb)} on GPU` : ""}
        </div>
      )}
      {info.hint && <div className="field-hint">{info.hint}</div>}
    </div>
  );
}

/** Availability of the content and image models. Admins also see GPU memory and can free it. */
export function ModelStatusCard({ compact = false, onStatus }: { compact?: boolean; onStatus?: (s: ModelStatus) => void }) {
  const { can, workspace } = useAuth();
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const detailed = can("manage_models");

  const load = useCallback(async () => {
    try {
      const data = await getModelStatus();
      setStatus(data);
      setError("");
      onStatus?.(data);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [onStatus]);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const release = async () => {
    setBusy(true);
    try {
      setStatus(await releaseModels());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`panel card model-status${compact ? " compact" : ""}`}>
      <div className="model-status-head">
        <h2>AI models</h2>
        <button className="btn btn-small" type="button" onClick={() => void load()}>
          Refresh
        </button>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {status && (
        <>
          {status.mock_mode && <Notice>Demo mode: results are placeholders and no model runs.</Notice>}
          <ModelRow info={status.content_model} detailed={detailed} />
          <ModelRow info={status.image_model} detailed={detailed} />
          {status.generation.busy && (
            <div className="muted small">
              Working on {status.generation.running === "image" ? "an image" : "text"}
              {status.generation.queued ? ` · ${status.generation.queued} waiting` : ""}
            </div>
          )}
          {detailed && !compact && (
            <>
              {status.gpu ? (
                <div className="muted small">
                  GPU: {status.gpu.name} · {mb(status.gpu.used_mb)} of {mb(status.gpu.total_mb)} in use
                </div>
              ) : (
                <div className="muted small">No GPU information on this server.</div>
              )}
              {status.generation.sequential_loading && (
                <div className="field-hint">Models take turns on the GPU (one is unloaded before the other starts).</div>
              )}
              <div className="form-actions">
                <button className="btn" type="button" onClick={() => void release()} disabled={busy}>
                  {busy ? "Freeing…" : "Free GPU memory"}
                </button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
