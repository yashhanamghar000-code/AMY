import type { LinkedInStatus } from "../../types/account";
import { apiRequest } from "./client";

export const getStatus = () => apiRequest<LinkedInStatus>("/linkedin/status");

export const connect = () =>
  apiRequest<{ mode: "mock" | "oauth"; authorize_url?: string } & Partial<LinkedInStatus>>(
    "/linkedin/connect",
    { method: "POST" }
  );

export const disconnect = () => apiRequest<unknown>("/linkedin/connection", { method: "DELETE" });
