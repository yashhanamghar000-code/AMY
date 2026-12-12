import type { Standup, VoiceStatus } from "../../types/playground";
import { apiRequest } from "./client";

export function getStandup(timezone?: string) {
  const query = timezone ? `?timezone=${encodeURIComponent(timezone)}` : "";
  return apiRequest<Standup>(`/standup${query}`);
}

export const getVoiceStatus = () => apiRequest<VoiceStatus>("/voice/status");

/** Sends a short recording to the server's local speech model; returns the text. */
export function transcribeAudio(audio: Blob) {
  const form = new FormData();
  const type = (audio.type || "audio/webm").split(";")[0];
  const ext = type.split("/")[1] ?? "webm";
  form.append("file", audio, `speech.${ext}`);
  return apiRequest<{ text: string }>("/voice/transcribe", { method: "POST", body: form, timeoutMs: 120_000 });
}
