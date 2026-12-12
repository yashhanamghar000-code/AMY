import type { ApprovalLink, Brand, BrandProfile, ClientApprovalView, MonthlyUsage, PostComment } from "../../types/team";
import { env } from "../../config/env";
import { apiRequest } from "./client";

const id = encodeURIComponent;

// Brands (agencies)
export const listBrands = () => apiRequest<Brand[]>("/brands");
export const createBrand = (input: { name: string; profile: BrandProfile }) =>
  apiRequest<Brand>("/brands", { method: "POST", body: input });
export const updateBrand = (brandId: string, input: { name?: string; profile?: BrandProfile }) =>
  apiRequest<Brand>(`/brands/${id(brandId)}`, { method: "PATCH", body: input });
export const deleteBrand = (brandId: string) => apiRequest<{ deleted: boolean }>(`/brands/${id(brandId)}`, { method: "DELETE" });

// Comments on drafts
export const listComments = (postId: string) => apiRequest<PostComment[]>(`/content/${id(postId)}/comments`);
export const addComment = (postId: string, text: string) =>
  apiRequest<PostComment>(`/content/${id(postId)}/comments`, { method: "POST", body: { text } });
export const resolveComment = (postId: string, commentId: string, resolved = true) =>
  apiRequest<PostComment>(`/content/${id(postId)}/comments/${id(commentId)}/resolve`, { method: "POST", body: { resolved } });
export const deleteComment = (postId: string, commentId: string) =>
  apiRequest<{ deleted: boolean }>(`/content/${id(postId)}/comments/${id(commentId)}`, { method: "DELETE" });

// Client approval links
export const listApprovalLinks = (postId: string) => apiRequest<ApprovalLink[]>(`/content/${id(postId)}/approval-links`);
export const createApprovalLink = (postId: string, days: number) =>
  apiRequest<ApprovalLink>(`/content/${id(postId)}/approval-links`, { method: "POST", body: { days } });
export const revokeApprovalLink = (postId: string, linkId: string) =>
  apiRequest<{ revoked: boolean }>(`/content/${id(postId)}/approval-links/${id(linkId)}`, { method: "DELETE" });

/** Full link to send to the client (this app's own address). */
export const approvalLinkUrl = (path: string) => `${window.location.origin}${path}`;

// Public (no account): the client's approval page
export const getClientApproval = (token: string) =>
  apiRequest<ClientApprovalView>(`/public/approvals/${id(token)}`, { workspaceId: null });
export const sendClientDecision = (token: string, input: { decision: "approve" | "changes"; name: string; comment: string }) =>
  apiRequest<ClientApprovalView>(`/public/approvals/${id(token)}`, { method: "POST", body: input, workspaceId: null });
export const clientPosterUrl = (token: string) => `${env.apiBaseUrl}/public/approvals/${id(token)}/poster`;

// Usage per month
export const getMonthlyUsage = (months = 6) => apiRequest<MonthlyUsage>(`/workspaces/current/usage/monthly?months=${months}`);
