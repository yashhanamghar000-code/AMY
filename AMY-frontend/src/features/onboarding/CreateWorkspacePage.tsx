import { useState, type FormEvent } from "react";

import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { createWorkspace } from "../../services/api/workspaces";

/** Shown when the user belongs to no workspace yet (or wants another one). */
export function CreateWorkspacePage({ onDone }: { onDone?: () => void }) {
  const { refresh, selectWorkspace, workspaces } = useAuth();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const workspace = await createWorkspace(name);
      selectWorkspace(workspace.id);
      await refresh();
      onDone?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page narrow">
      <div className="page-header">
        <div>
          <div className="eyebrow">WORKSPACE</div>
          <h1>{workspaces.length ? "Add a company" : "Create your company workspace"}</h1>
          <p className="muted">Each company gets its own posts, brand profile, LinkedIn account and team.</p>
        </div>
      </div>
      <form className="panel card form" onSubmit={submit}>
        {error && <Notice kind="error">{error}</Notice>}
        <TextField label="Company name" value={name} onChange={setName} required />
        <div className="form-actions">
          <button className="btn btn-primary" type="submit" disabled={busy || !name.trim()}>
            {busy ? "Creating…" : "Create workspace"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default CreateWorkspacePage;
