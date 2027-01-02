export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

/** A shared error and timeout policy for live statistics. No retries behind the user's back. */
export async function statsRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const timer = AbortSignal.timeout(65000);
  const signal = options.signal ? AbortSignal.any([options.signal, timer]) : timer;
  let response: Response;
  try {
    response = await fetch(path, { ...options, signal, cache: "no-store" });
  } catch {
    if (options.signal?.aborted) throw new ApiError(0, "Request cancelled.");
    throw new ApiError(0, "Statistics are temporarily unavailable. Please try again.");
  }
  if (response.ok) {
    try { return await response.json() as T; }
    catch { throw new ApiError(response.status, "The statistics service returned an unexpected response. Please try again."); }
  }
  if (response.status === 429) {
    const seconds = Number(response.headers.get("Retry-After"));
    throw new ApiError(429, seconds > 0 && seconds <= 120
      ? `Too many requests. Try again in about ${Math.ceil(seconds)} seconds.`
      : "Too many requests. Please wait a moment and try again.");
  }
  if (response.status === 422) {
    try {
      const body = await response.json();
      if (typeof body.detail === "string") throw new ApiError(422,body.detail);
    } catch (error) { if (error instanceof ApiError) throw error; }
    throw new ApiError(422, "Check the query filters and minimums.");
  }
  if (response.status === 404) throw new ApiError(404, "The requested record was not found.");
  if (response.status === 413) throw new ApiError(413, "The query is too large. Try fewer filters.");
  throw new ApiError(response.status, "The statistics service may be starting up or temporarily unavailable. Please try again.");
}
