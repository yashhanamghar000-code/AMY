/**
 * Who is signed in, which company workspaces they belong to and which one
 * is selected. The selected workspace is sent with every API request.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import * as authApi from "../services/api/auth";
import { onUnauthorized, setApiWorkspace } from "../services/api/client";
import { ApiError } from "../services/api/errors";
import type { Role, Session, User, WorkspaceSummary } from "../types/account";

const WORKSPACE_KEY = "amy.workspace";

const ROLE_RANK: Record<Role, number> = { viewer: 0, editor: 1, admin: 2, owner: 3 };

export type Capability =
  | "run_agents"
  | "edit_posts"
  | "approve_posts"
  | "publish_posts"
  | "manage_linkedin"
  | "manage_profile"
  | "manage_members"
  | "view_audit_log"
  | "manage_billing"
  | "manage_models";

const CAPABILITY_ROLE: Record<Capability, Role> = {
  run_agents: "editor",
  edit_posts: "editor",
  approve_posts: "admin",
  publish_posts: "admin",
  manage_linkedin: "admin",
  manage_profile: "admin",
  manage_members: "admin",
  view_audit_log: "admin",
  manage_billing: "owner",
  manage_models: "admin",
};

export function roleCan(role: Role | undefined, capability: Capability): boolean {
  return !!role && ROLE_RANK[role] >= ROLE_RANK[CAPABILITY_ROLE[capability]];
}

interface AuthValue {
  status: "loading" | "signed-out" | "signed-in" | "offline";
  user: User | null;
  workspaces: WorkspaceSummary[];
  workspace: WorkspaceSummary | null;
  can: (capability: Capability) => boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (input: authApi.SignupInput) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  selectWorkspace: (id: string) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

function pickWorkspace(workspaces: WorkspaceSummary[], preferred: string | null): WorkspaceSummary | null {
  return workspaces.find((ws) => ws.id === preferred) ?? workspaces[0] ?? null;
}

function storedWorkspace(): string | null {
  try {
    return window.localStorage.getItem(WORKSPACE_KEY);
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthValue["status"]>("loading");
  const [session, setSession] = useState<Session | null>(null);
  const [workspaceId, setWorkspaceId] = useState<string | null>(storedWorkspace);

  const workspace = useMemo(
    () => (session ? pickWorkspace(session.workspaces, workspaceId) : null),
    [session, workspaceId]
  );

  // Keep the API client in step with the selected workspace (before children render requests).
  setApiWorkspace(workspace?.id ?? null);

  const applySession = useCallback((next: Session | null) => {
    setSession(next);
    setStatus(next ? "signed-in" : "signed-out");
  }, []);

  const refresh = useCallback(async () => {
    try {
      applySession(await authApi.me());
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        applySession(null);
      } else {
        setStatus("offline");
      }
    }
  }, [applySession]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    onUnauthorized(() => applySession(null));
    return () => onUnauthorized(null);
  }, [applySession]);

  const selectWorkspace = useCallback((id: string) => {
    setWorkspaceId(id);
    try {
      window.localStorage.setItem(WORKSPACE_KEY, id);
    } catch {
      // storage unavailable: selection lasts for this tab only
    }
  }, []);

  const login = useCallback(
    async (email: string, password: string) => applySession(await authApi.login(email, password)),
    [applySession]
  );

  const signup = useCallback(
    async (input: authApi.SignupInput) => {
      const next = await authApi.signup(input);
      if (next.workspaces[0]) {
        selectWorkspace(next.workspaces[0].id);
      }
      applySession(next);
    },
    [applySession, selectWorkspace]
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      applySession(null);
    }
  }, [applySession]);

  const value = useMemo<AuthValue>(
    () => ({
      status,
      user: session?.user ?? null,
      workspaces: session?.workspaces ?? [],
      workspace,
      can: (capability) => roleCan(workspace?.role, capability),
      login,
      signup,
      logout,
      refresh,
      selectWorkspace,
    }),
    [status, session, workspace, login, signup, logout, refresh, selectWorkspace]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return value;
}
