import { env } from "@/shared/config/env";

export class ApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface RequestOptions {
  signal?: AbortSignal;
  /** Non-2xx statuses whose JSON body should still be returned (e.g. 503 readiness reports). */
  acceptStatuses?: readonly number[];
  /** JSON request body. */
  body?: unknown;
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

/** Send a JSON request to the backend. Throws ApiError on network failure or unaccepted status. */
export async function requestJson<T>(
  method: Method,
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      headers,
      ...(options.body !== undefined ? { body: JSON.stringify(options.body) } : {}),
      ...(options.signal ? { signal: options.signal } : {}),
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("Cannot reach the CodeScope API.");
  }
  if (!response.ok && !options.acceptStatuses?.includes(response.status)) {
    throw await toApiError(response);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Prefer the backend's own explanation (FastAPI sends `{ "detail": "..." }`) over a bare status code. */
export async function toApiError(response: Response): Promise<ApiError> {
  let detail: string | null = null;
  try {
    const body: unknown = await response.json();
    const raw = (body as { detail?: unknown } | null)?.detail;
    if (typeof raw === "string") detail = raw;
    else if (Array.isArray(raw)) {
      detail = raw
        .map((item) => (item && typeof item === "object" && "msg" in item ? String((item as { msg: unknown }).msg) : null))
        .filter((m): m is string => m !== null)
        .join("; ") || null;
    }
  } catch {
    /* body was not JSON */
  }
  return new ApiError(detail ?? `API responded with status ${response.status}.`, response.status);
}

/** GET a JSON resource from the backend. Throws ApiError on network failure or unaccepted status. */
export function getJson<T>(path: string, options: Omit<RequestOptions, "body"> = {}): Promise<T> {
  return requestJson<T>("GET", path, options);
}
