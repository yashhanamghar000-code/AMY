import type { CommandAccepted } from "../../types/tasks";
import { apiRequest } from "./client";

export function sendCommand(message: string): Promise<CommandAccepted> {
  return apiRequest<CommandAccepted>("/amy/command", {
    method: "POST",
    body: { message },
  });
}
