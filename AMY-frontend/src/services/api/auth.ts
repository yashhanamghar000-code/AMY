import type { AuthConfig, Session } from "../../types/account";
import { apiRequest } from "./client";

export const getAuthConfig = () => apiRequest<AuthConfig>("/auth/config", { workspaceId: null });

export const me = () => apiRequest<Session>("/auth/me", { workspaceId: null });

export const login = (email: string, password: string) =>
  apiRequest<Session>("/auth/login", { method: "POST", body: { email, password }, workspaceId: null });

export interface SignupInput {
  email: string;
  password: string;
  full_name?: string;
  workspace_name?: string | null;
}

export const signup = (input: SignupInput) =>
  apiRequest<Session>("/auth/signup", { method: "POST", body: input, workspaceId: null });

export const logout = () =>
  apiRequest<{ signed_out: boolean }>("/auth/logout", { method: "POST", workspaceId: null });

export const changePassword = (current_password: string, new_password: string) =>
  apiRequest<unknown>("/auth/password", {
    method: "PUT",
    body: { current_password, new_password },
    workspaceId: null,
  });
