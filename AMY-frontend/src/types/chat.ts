export interface Activity {
  id: number;
  agent: string;
  text: string;
  time: string;
}

export interface ChatMessage {
  sender: "amy" | "user";
  text: string;
  /** A finished poster to preview in the chat (asset id + its post). */
  poster?: { assetId: string; postId: string };
}

export type SystemState = "READY" | "WORKING" | "COMPLETED" | "ERROR";
