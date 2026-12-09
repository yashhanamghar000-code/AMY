/** Envelope returned by every AMY endpoint on success. */
export interface ApiSuccess<T> {
  success: true;
  data: T;
}

/** Envelope returned by AMY's own error handler. */
export interface ApiFailure {
  success: false;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

/** FastAPI's default error shape (HTTPException / validation). */
export interface FastApiError {
  detail: unknown;
}

export type ApiEnvelope<T> = ApiSuccess<T> | ApiFailure;
