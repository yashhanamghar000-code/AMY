export interface Activity {
  id: number;
  agent: string;
  text: string;
  time: string;
}

export interface ChatMessage {
  sender: "amy" | "user";
  text: string;
}

export type SystemState = "READY" | "WORKING" | "COMPLETED" | "ERROR";
