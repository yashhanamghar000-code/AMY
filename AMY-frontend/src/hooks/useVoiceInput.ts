import { useCallback, useRef } from "react";

import { getVoiceStatus, transcribeAudio } from "../services/api/playground";
import type { VoiceStatus } from "../types/playground";
import { type SpeechHandlers, useSpeechRecognition } from "./useSpeechRecognition";

export interface VoiceHandlers extends SpeechHandlers {
  /** The recording is being turned into text on the server. */
  onTranscribing?: () => void;
}

function canRecord(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof (window as { MediaRecorder?: unknown }).MediaRecorder !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

/**
 * Voice → command. Uses the server's local speech model when GET /voice/status says
 * "server" (audio is recorded here and uploaded, max `max_seconds`), otherwise the
 * browser's speech recognition. Calling it again while recording stops the recording.
 */
export function useVoiceInput(handlers: VoiceHandlers, lang = "en-IN") {
  const browserVoice = useSpeechRecognition(handlers, lang);
  const status = useRef<VoiceStatus | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);

  return useCallback(async () => {
    if (recorder.current) {
      recorder.current.stop();
      return;
    }
    if (!status.current) {
      try {
        status.current = await getVoiceStatus();
      } catch {
        status.current = { enabled: true, method: "browser", max_seconds: 30 };
      }
    }
    if (status.current.method !== "server" || !canRecord()) {
      browserVoice();
      return;
    }

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      handlers.onError();
      return;
    }
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    const limit = window.setTimeout(() => rec.state !== "inactive" && rec.stop(), status.current.max_seconds * 1000);
    recorder.current = rec;
    rec.ondataavailable = (event) => {
      if (event.data.size > 0) chunks.push(event.data);
    };
    rec.onstop = () => {
      window.clearTimeout(limit);
      recorder.current = null;
      stream.getTracks().forEach((track) => track.stop());
      handlers.onEnd();
      if (chunks.length === 0) return;
      handlers.onTranscribing?.();
      transcribeAudio(new Blob(chunks, { type: rec.mimeType || "audio/webm" }))
        .then(({ text }) => (text.trim() ? handlers.onResult(text.trim()) : handlers.onError()))
        .catch(() => handlers.onError());
    };
    rec.start();
    handlers.onStart();
  }, [browserVoice, handlers]);
}
