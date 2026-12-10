import type { PlansResponse } from "../../types/account";
import { apiRequest } from "./client";

export const getPlans = () => apiRequest<PlansResponse>("/billing/plans", { workspaceId: null });

export const checkout = (plan: string) =>
  apiRequest<{ url: string }>("/billing/checkout", { method: "POST", body: { plan } });

export const portal = () => apiRequest<{ url: string }>("/billing/portal", { method: "POST" });

/** Local development only (no payment). */
export const devSetPlan = (plan: string) =>
  apiRequest<{ plan: string }>("/billing/dev/set-plan", { method: "POST", body: { plan } });
