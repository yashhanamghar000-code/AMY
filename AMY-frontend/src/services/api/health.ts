import { apiRequest } from "./client";

export interface HealthStatus {
  status: string;
  services: Record<string, string>;
  storage: string;
  mock_mode: boolean;
}

export function getHealth(): Promise<HealthStatus> {
  return apiRequest<HealthStatus>("/health");
}
