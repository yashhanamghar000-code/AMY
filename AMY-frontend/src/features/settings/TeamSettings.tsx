import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Badge, errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import {
  changeRole,
  invite,
  listInvitations,
  listMembers,
  removeMember,
  revokeInvitation,
} from "../../services/api/workspaces";
import type { CreatedInvitation, Invitation, Member, Role } from "../../types/account";

const ROLE_HELP: Record<Role, string> = {
  owner: "Everything, including billing",
  admin: "Approve, publish, manage team and settings",
  editor: "Run agents, write and edit posts",
  viewer: "Read only",
};

export function TeamSettings() {
  const { can, user, workspace, refresh } = useAuth();
  const [members, setMembers] = useState<Member[] | null>(null);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role>("editor");
  const [created, setCreated] = useState<CreatedInvitation | null>(null);
  const [error, setError] = useState("");
  const manage = can("manage_members");

  const load = useCallback(async () => {
    try {
      setMembers(await listMembers());
      setInvitations(manage ? await listInvitations() : []);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [manage]);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const act = async (action: () => Promise<unknown>) => {
    setError("");
    try {
      await action();
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const submitInvite = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setCreated(null);
    try {
      setCreated(await invite(email, role));
      setEmail("");
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const leave = async () => {
    if (user && window.confirm(`Leave ${workspace?.name}?`)) {
      await act(() => removeMember(user.id));
      await refresh();
    }
  };

  if (!members) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  const assignable: Role[] = workspace?.role === "owner" ? ["owner", "admin", "editor", "viewer"] : ["admin", "editor", "viewer"];

  return (
    <div className="stack">
      {error && <Notice kind="error">{error}</Notice>}
      <div className="panel card">
        <h2>Members</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>E-mail</th>
              <th>Role</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {members.map((member) => (
              <tr key={member.user_id}>
                <td>{member.full_name || "—"}</td>
                <td>{member.email}</td>
                <td>
                  {manage && member.user_id !== user?.id && (member.role !== "owner" || workspace?.role === "owner") ? (
                    <select
                      aria-label={`Role of ${member.email}`}
                      value={member.role}
                      onChange={(event) => void act(() => changeRole(member.user_id, event.target.value as Role))}
                    >
                      {assignable.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <Badge>{member.role}</Badge>
                  )}
                </td>
                <td className="right">
                  {member.user_id === user?.id ? (
                    (member.role !== "owner" || members.filter((m) => m.role === "owner").length > 1) && (
                    <button className="btn btn-ghost-danger" type="button" onClick={() => void leave()}>
                      Leave
                    </button>
                    )
                  ) : (
                    manage &&
                    (member.role !== "owner" || workspace?.role === "owner") && (
                      <button
                        className="btn btn-ghost-danger"
                        type="button"
                        onClick={() => window.confirm(`Remove ${member.email}?`) && void act(() => removeMember(member.user_id))}
                      >
                        Remove
                      </button>
                    )
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {manage && (
        <div className="panel card">
          <h2>Invite someone</h2>
          <form className="inline-form" onSubmit={submitInvite}>
            <input type="email" aria-label="Invite e-mail" placeholder="colleague@company.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
            <select aria-label="Invite role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {(["admin", "editor", "viewer"] as Role[]).map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <button className="btn btn-primary" type="submit">
              Send invite
            </button>
          </form>
          <p className="muted small">{ROLE_HELP[role]}.</p>
          {created && (
            <Notice kind="success">
              {created.email_sent ? `Invitation e-mailed to ${created.email}. ` : `Share this link with ${created.email}: `}
              <code className="invite-link">{created.invite_link}</code>
              <button className="btn btn-small" type="button" onClick={() => void navigator.clipboard?.writeText(created.invite_link)}>
                Copy
              </button>
            </Notice>
          )}
          {invitations.length > 0 && (
            <>
              <h3>Pending invitations</h3>
              <ul className="schedule-list">
                {invitations.map((inv) => (
                  <li key={inv.id}>
                    <div>
                      <strong>{inv.email}</strong>
                      <span className="muted small">
                        {inv.role} · {inv.expired ? "expired" : `expires ${new Date(inv.expires_at).toLocaleDateString()}`}
                      </span>
                    </div>
                    <button className="btn btn-ghost-danger" type="button" onClick={() => void act(() => revokeInvitation(inv.id))}>
                      Revoke
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </div>
  );
}
