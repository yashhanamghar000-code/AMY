import { useState, type FormEvent } from "react";

import { Link, useRouter } from "../../app/router";
import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { AuthLayout } from "./AuthLayout";

export function SignupPage() {
  const { signup } = useAuth();
  const { search, navigate } = useRouter();
  const next = search.get("next") || "/";
  const joiningByInvite = next.startsWith("/invite/");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [company, setCompany] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await signup({
        email,
        password,
        full_name: fullName,
        workspace_name: joiningByInvite ? null : company || null,
      });
      navigate(next, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Create your account"
      subtitle={joiningByInvite ? "Create an account to join your team." : "Set up AMY for your company in two minutes."}
    >
      <form className="form" onSubmit={submit}>
        {error && <Notice kind="error">{error}</Notice>}
        <TextField label="Your name" value={fullName} onChange={setFullName} autoComplete="name" />
        <TextField label="Work e-mail" type="email" value={email} onChange={setEmail} autoComplete="email" required />
        <TextField
          label="Password"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          hint="At least 8 characters, not only digits."
          required
        />
        {!joiningByInvite && (
          <TextField
            label="Company name"
            value={company}
            onChange={setCompany}
            placeholder="e.g. Northwind Bakery"
            autoComplete="organization"
            required
          />
        )}
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create account"}
        </button>
      </form>
      <p className="muted auth-switch">
        Already have an account? <Link to={`/login${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`}>Sign in</Link>
      </p>
    </AuthLayout>
  );
}

export default SignupPage;
