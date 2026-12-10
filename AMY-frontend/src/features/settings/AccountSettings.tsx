import { useState, type FormEvent } from "react";

import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { changePassword } from "../../services/api/auth";

export function AccountSettings() {
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setMessage("Password changed. Other devices were signed out.");
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <div className="panel card">
        <h2>{user?.full_name || "Your account"}</h2>
        <p className="muted">{user?.email}</p>
      </div>
      {user?.has_password && (
        <form className="panel card form" onSubmit={submit}>
          <h2>Change password</h2>
          {error && <Notice kind="error">{error}</Notice>}
          {message && <Notice kind="success">{message}</Notice>}
          <TextField label="Current password" type="password" value={current} onChange={setCurrent} autoComplete="current-password" required />
          <TextField label="New password" type="password" value={next} onChange={setNext} autoComplete="new-password" required />
          <div className="form-actions">
            <button className="btn btn-primary" type="submit">
              Change password
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
