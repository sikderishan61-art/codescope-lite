import { ApiError } from "@/shared/api/client";

export interface ErrorDescription {
  title: string;
  message: string;
  /** Extra guidance, e.g. a command to run. */
  hint?: string;
}

/** Turn any thrown value into copy that says what happened and what to do next. */
export function describeError(error: unknown): ErrorDescription {
  if (error instanceof ApiError) {
    if (error.status === null) {
      return {
        title: "Can't reach the backend",
        message: "The request never got a response, so the API may be stopped or unreachable.",
        hint: "Start it with `uvicorn app.main:app --reload` from the backend folder, then retry.",
      };
    }
    if (error.status === 404) {
      return {
        title: "Not available from this backend yet",
        message: "The API is running but doesn't provide this resource yet, so there is nothing to show.",
        hint: "This endpoint isn't part of the current backend version. See docs/api-contract.md for what the UI expects.",
      };
    }
    if (error.status === 409) return { title: "Request conflicts with current state", message: error.message };
    if (error.status === 422) return { title: "Check the details and try again", message: error.message };
    if (error.status >= 500) {
      return { title: "The backend reported an error", message: error.message, hint: "Check the backend logs, then retry." };
    }
    return { title: "Request failed", message: error.message };
  }
  return { title: "Something went wrong", message: error instanceof Error ? error.message : "Unexpected error." };
}
