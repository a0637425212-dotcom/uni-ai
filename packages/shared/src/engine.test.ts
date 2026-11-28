import { describe, expect, it, vi } from "vitest";
import { createUniClient, normalizeMode, OptimizeRequest, OptimizeResponse, UniApiError } from "./index";

describe("OptimizeRequest", () => {
  it("applies safe defaults", () => {
    const parsed = OptimizeRequest.parse({ prompt: "  write a haiku  " });
    expect(parsed).toMatchObject({ prompt: "write a haiku", platform: "generic", mode: "auto", save_to_history: false });
  });

  it("rejects empty and oversized prompts", () => {
    expect(OptimizeRequest.safeParse({ prompt: "   " }).success).toBe(false);
    expect(OptimizeRequest.safeParse({ prompt: "x".repeat(20_001) }).success).toBe(false);
  });

  it("rejects unknown platforms", () => {
    expect(OptimizeRequest.safeParse({ prompt: "hi", platform: "myspace" }).success).toBe(false);
  });

  it("offers Quick, Deep and Auto", () => {
    for (const mode of ["quick", "deep", "auto"]) expect(OptimizeRequest.safeParse({ prompt: "hi", mode }).success).toBe(true);
    expect(OptimizeRequest.safeParse({ prompt: "hi", mode: "turbo" }).success).toBe(false);
  });
});

describe("normalizeMode", () => {
  it("maps values saved by older versions", () => {
    expect(normalizeMode("advanced")).toBe("deep");
    expect(normalizeMode("professional")).toBe("auto");
    expect(normalizeMode(undefined)).toBe("auto");
    expect(normalizeMode("quick")).toBe("quick");
  });
});

describe("OptimizeResponse", () => {
  const base = {
    id: "1",
    engine_mode: "ai",
    original: "a",
    optimized: "b",
    intent: {
      primary_objective: "x",
      secondary_objectives: [],
      domain: "general",
      task_type: "create",
      complexity: "low",
      expected_deliverable: "text",
      constraints: [],
      missing_information: [],
      target_model: null,
      language: "en",
    },
    context: { facts: [], assumptions: [], preferences: [], constraints: [], missing: [] },
    skills: [],
    evaluation: { overall: 8, criteria: [], method: "heuristic", disclaimer: "" },
    improvements: [],
    clarifying_questions: [],
    refinement_rounds: 0,
    warnings: [],
    model: "m",
    usage: null,
    latency_ms: 5000,
    saved: false,
  };

  it("parses the validation report and resolved mode", () => {
    const parsed = OptimizeResponse.parse({
      ...base,
      mode: "auto",
      resolved_mode: "quick",
      validation: { status: "failed", issues: [{ code: "entity_missing", severity: "hard", message: "Fes is missing." }], repair_attempted: true, checked: ["names and places"] },
    });
    expect(parsed.validation?.status).toBe("failed");
  });

  it("still accepts responses from an API without validation", () => {
    expect(OptimizeResponse.safeParse(base).success).toBe(true);
  });
});

describe("createUniClient", () => {
  it("surfaces structured API errors", async () => {
    const fetchImpl = vi.fn(async () =>
      new Response(JSON.stringify({ error: { code: "rate_limited", message: "Slow down." } }), { status: 429 }),
    );
    const client = createUniClient({ baseUrl: "http://api.test", fetchImpl });
    await expect(client.optimize({ prompt: "hello" })).rejects.toMatchObject({ status: 429, code: "rate_limited" });
  });

  it("maps network failures to a readable error", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("fetch failed");
    });
    const client = createUniClient({ baseUrl: "http://api.test", fetchImpl });
    const err = await client.skills().catch((e: unknown) => e);
    expect(err).toBeInstanceOf(UniApiError);
    expect((err as UniApiError).code).toBe("network_error");
  });

  it("attaches the bearer token when provided", async () => {
    const fetchImpl = vi.fn(async (_url: string | URL | Request, init?: RequestInit) => {
      expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer t0k");
      return new Response(JSON.stringify({ skills: [] }), { status: 200 });
    });
    const client = createUniClient({ baseUrl: "http://api.test/", fetchImpl, getAccessToken: () => "t0k" });
    await expect(client.skills()).resolves.toEqual({ skills: [] });
  });
});
