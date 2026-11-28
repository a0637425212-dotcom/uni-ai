import { z } from "zod";
import { ApiError, OptimizeRequest, OptimizeResponse, SkillSummary } from "./engine";

/**
 * Minimal typed client for the UNI API. Used by the extension background
 * worker and the dashboard server-side proxy. Tokens are passed in per call;
 * this module never stores credentials.
 */

export class UniApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "UniApiError";
  }
}

export interface UniClientOptions {
  baseUrl: string;
  getAccessToken?: () => Promise<string | null> | string | null;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

export function createUniClient(opts: UniClientOptions) {
  const fetchImpl = opts.fetchImpl ?? globalThis.fetch.bind(globalThis);
  const base = opts.baseUrl.replace(/\/+$/, "");

  async function request<T>(path: string, schema: z.ZodType<T>, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body) headers.set("Content-Type", "application/json");
    const token = opts.getAccessToken ? await opts.getAccessToken() : null;
    if (token) headers.set("Authorization", `Bearer ${token}`);

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), opts.timeoutMs ?? 90_000);
    let res: Response;
    try {
      res = await fetchImpl(`${base}${path}`, { ...init, headers, signal: controller.signal });
    } catch (err) {
      const aborted = err instanceof DOMException && err.name === "AbortError";
      throw new UniApiError(0, aborted ? "timeout" : "network_error", aborted
        ? "The UNI API took too long to respond."
        : `Can't reach the UNI API at ${base}. Check that it is running and reachable.`);
    } finally {
      clearTimeout(timer);
    }

    const body: unknown = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) {
      const parsed = ApiError.safeParse(body);
      throw new UniApiError(
        res.status,
        parsed.success ? parsed.data.error.code : "http_error",
        parsed.success ? parsed.data.error.message : `Request failed (${res.status}).`,
      );
    }
    return schema.parse(body);
  }

  return {
    optimize: (input: OptimizeRequest) =>
      request("/v1/optimize", OptimizeResponse, {
        method: "POST",
        body: JSON.stringify(OptimizeRequest.parse(input)),
      }),
    skills: () => request("/v1/skills", z.object({ skills: z.array(SkillSummary) })),
    health: () =>
      request(
        "/health",
        z.object({ status: z.string(), engine: z.object({ provider: z.string(), configured: z.boolean() }) }),
      ),
    request,
  };
}

export type UniClient = ReturnType<typeof createUniClient>;
