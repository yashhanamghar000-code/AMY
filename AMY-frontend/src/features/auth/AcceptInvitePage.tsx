import { useEffect, useState } from "react";

import { Link, useRouter } from "../../app/router";
import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { acceptInvitation, previewInvitation } from "../../services/api/workspaces";
import type { InvitationPreview } from "../../types/account";
import { AuthLayout } from "./AuthLayout";

export function AcceptInvitePage({ token }: { token: string }) {
  const { status, user, refresh, selectWorkspace, logout } = useAuth();
  const { navigate } = useRouter();
  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const here = `/invite/${encodeURIComponent(token)}`;

  useEffect(() => {
    previewInvitation(token).then(setPreview).catch((err) => setError(errorMessage(err)));
  }, [token]);

  const accept = async () => {
    setBusy(true);
    setError("");
    try {
      const workspace = await acceptInvitation(token);
      selectWorkspace(workspace.id);
      await refresh();
      navigate("/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!preview && !error) {
    return <Loading />;
  }

  const unusable = preview && (preview.expired || preview.accepted);

  return (
    <AuthLayout
      title={preview ? `Join ${preview.workspace_name}` : "Invitation"}
      subtitle={preview ? `You were invited as ${preview.role} (${preview.email}).` : undefined}
    >
      {error && <Notice kind="error">{error}</Notice>}
      {unusable && <Notice kind="error">This invitation has {preview.accepted ? "already been used" : "expired"}.</Notice>}
      {preview && !unusable && status === "signed-in" && (
        <div className="form">
          <p className="muted">Signed in as {user?.email}.</p>
          <button className="btn btn-primary" type="button" onClick={accept} disabled={busy}>
            {busy ? "Joining…" : "Accept invitation"}
          </button>
          <button className="btn" type="button" onClick={() => void logout()}>
            Use another account
          </button>
        </div>
      )}
      {preview && !unusable && status !== "signed-in" && (
        <div className="form">
          <Link className="btn btn-primary" to={`/signup?next=${encodeURIComponent(here)}`}>
            Create an account
          </Link>
          <Link className="btn" to={`/login?next=${encodeURIComponent(here)}`}>
            I already have an account
          </Link>
        </div>
      )}
    </AuthLayout>
  );
}

export default AcceptInvitePage;
