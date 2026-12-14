export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function messageOf(err: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (err && typeof err === 'object' && typeof (err as { message?: unknown }).message === 'string') {
    return (err as { message: string }).message;
  }
  return fallback;
}

export function normalizeApiError(status: number, body: unknown): ApiError {
  const fallback = status === 401 ? 'Session expired. Please sign in.' : 'Something went wrong. Please try again.';
  if (body && typeof body === 'object') {
    const b = body as { error?: { code?: string; message?: string; details?: unknown }; detail?: unknown; message?: string };
    if (b.error && typeof b.error === 'object') {
      return new ApiError(status, b.error.code || `HTTP_${status}`, b.error.message || fallback, b.error.details);
    }
    // FastAPI validation error shape
    if (status === 422 && b.detail) {
      const msg = Array.isArray(b.detail)
        ? b.detail.map((d: { msg?: string; loc?: unknown[] }) => d.msg || 'Invalid value').join('; ')
        : typeof b.detail === 'string' ? b.detail : 'Please check the highlighted fields.';
      return new ApiError(status, 'VALIDATION_ERROR', msg, b.detail);
    }
    if (typeof b.message === 'string') return new ApiError(status, `HTTP_${status}`, b.message, body);
  }
  return new ApiError(status, status === 401 ? 'UNAUTHORIZED' : `HTTP_${status}`, fallback, body);
}
