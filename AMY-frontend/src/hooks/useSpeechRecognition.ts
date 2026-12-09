import { useCallback } from "react";

/* Minimal typing for the browser Web Speech API (not in lib.dom). */
interface SpeechRecognitionResultEvent {
  results?: ArrayLike<ArrayLike<{ transcript?: string }>>;
}

interface BrowserSpeechRecognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: unknown) => void) | null;
  onresult: ((event: SpeechRecognitionResultEvent) => void) | null;
  start: () => void;
}

type RecognitionCtor = new () => BrowserSpeechRecognition;

export interface SpeechHandlers {
  onStart: () => void;
  onEnd: () => void;
  onError: () => void;
  onResult: (text: string) => void;
  onUnsupported: () => void;
}

export function getSpeechRecognition(): RecognitionCtor | undefined {
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition;
}

/** Voice → text using the browser; the text is sent like a typed command. */
export function useSpeechRecognition(handlers: SpeechHandlers, lang = "en-IN") {
  return useCallback(() => {
    const Recognition = getSpeechRecognition();

    if (!Recognition) {
      handlers.onUnsupported();
      return;
    }

    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onstart = handlers.onStart;
    recognition.onend = handlers.onEnd;
    recognition.onerror = handlers.onError;
    recognition.onresult = (event) => {
      const spoken = event.results?.[0]?.[0]?.transcript?.trim();
      if (spoken) {
        handlers.onResult(spoken);
      }
    };
    recognition.start();
  }, [handlers, lang]);
}
