import { useEffect, useState, type FormEvent } from "react";

import { Link, useRouter } from "../../app/router";
import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import { env } from "../../config/env";
import { useAuth } from "../../contexts/AuthContext";
import { getAuthConfig } from "../../services/api/auth";
import type { AuthConfig } from "../../types/account";
import { AuthLayout } from "./AuthLayout";

const GOOGLE_ERRORS: Record<string, string> = {
  google: "Google sign-in failed. Please try again.",
  google_email: "Your Google account e-mail is not verified.",
};

export function LoginPage() {
  const { login } = useAuth();
  const { search, navigate } = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(GOOGLE_ERRORS[search.get("error") ?? ""] ?? "");
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const next = search.get("next") || "/";

  useEffect(() => {
    getAuthConfig().then(setConfig).catch(() => setConfig(null));
  }, []);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      navigate(next, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout title="Sign in" subtitle="Plan, write and publish your company's LinkedIn content with AI agents.">
      <form className="form" onSubmit={submit}>
        {error && <Notice kind="error">{error}</Notice>}
        <TextField label="E-mail" type="email" value={email} onChange={setEmail} autoComplete="email" required />
        <TextField
          label="Password"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          required
        />
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        {config?.google_enabled && (
          <a className="btn" href={`${env.apiBaseUrl}/auth/google/start`}>
            Continue with Google
          </a>
        )}
      </form>
      {config?.allow_signup !== false && (
        <p className="muted auth-switch">
          New to AMY? <Link to={`/signup${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`}>Create an account</Link>
        </p>
      )}
    </AuthLayout>
  );
}

export default LoginPage;
