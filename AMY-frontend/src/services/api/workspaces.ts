import type {
  AuditEntry,
  CompanyProfile,
  CreatedInvitation,
  Invitation,
  InvitationPreview,
  Member,
  ProfileResponse,
  Role,
  UsageSummary,
  VoiceProposal,
  WorkspaceSummary,
} from "../../types/account";
import { apiRequest } from "./client";

export const listWorkspaces = () => apiRequest<WorkspaceSummary[]>("/workspaces", { workspaceId: null });

export const createWorkspace = (name: string) =>
  apiRequest<WorkspaceSummary>("/workspaces", { method: "POST", body: { name }, workspaceId: null });

export const renameWorkspace = (name: string) =>
  apiRequest<WorkspaceSummary>("/workspaces/current", { method: "PATCH", body: { name } });

export const getProfile = () => apiRequest<ProfileResponse>("/workspaces/current/profile");

export const updateProfile = (profile: Partial<CompanyProfile>) =>
  apiRequest<ProfileResponse>("/workspaces/current/profile", { method: "PUT", body: profile });

export const learnVoice = (samples: string[]) =>
  apiRequest<VoiceProposal>("/workspaces/current/profile/voice", { method: "POST", body: { samples } });

export function uploadLogo(file: File) {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<ProfileResponse>("/workspaces/current/profile/logo", { method: "POST", body: form });
}

export const removeLogo = () =>
  apiRequest<ProfileResponse>("/workspaces/current/profile/logo", { method: "DELETE" });

export const completeOnboarding = () =>
  apiRequest<{ onboarding_completed: boolean }>("/workspaces/current/onboarding/complete", {
    method: "POST",
  });

export const listMembers = () => apiRequest<Member[]>("/workspaces/current/members");

export const changeRole = (userId: string, role: Role) =>
  apiRequest<Member[]>(`/workspaces/current/members/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body: { role },
  });

export const removeMember = (userId: string) =>
  apiRequest<unknown>(`/workspaces/current/members/${encodeURIComponent(userId)}`, { method: "DELETE" });

export const listInvitations = () => apiRequest<Invitation[]>("/workspaces/current/invitations");

export const invite = (email: string, role: Role) =>
  apiRequest<CreatedInvitation>("/workspaces/current/invitations", {
    method: "POST",
    body: { email, role },
  });

export const revokeInvitation = (id: string) =>
  apiRequest<unknown>(`/workspaces/current/invitations/${encodeURIComponent(id)}`, { method: "DELETE" });

export const getUsage = () => apiRequest<UsageSummary>("/workspaces/current/usage");

export const getAuditLog = () => apiRequest<AuditEntry[]>("/workspaces/current/audit-log");

export const previewInvitation = (token: string) =>
  apiRequest<InvitationPreview>(`/invitations/${encodeURIComponent(token)}`, { workspaceId: null });

export const acceptInvitation = (token: string) =>
  apiRequest<WorkspaceSummary>(`/invitations/${encodeURIComponent(token)}/accept`, {
    method: "POST",
    workspaceId: null,
  });
