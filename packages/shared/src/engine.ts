import { z } from "zod";

/**
 * UNI Engine API contract (TypeScript side).
 * Mirrors apps/api/app/engine/schemas.py — keep both in sync.
 * Every response from the API is parsed with these schemas before use,
 * so a drifting backend fails loudly instead of rendering garbage.
 */

export const PLATFORM_IDS = [
  "chatgpt",
  "claude",
  "gemini",
  "grok",
  "perplexity",
  "deepseek",
  "mistral",
  "generic",
  // Media tools (phase 4). Picked in the dashboard Studio; the extension still detects ChatGPT and Claude only.
  "nano_banana",
  "kling",
  "higgsfield",
  "elevenlabs",
] as const;
export const PlatformId = z.enum(PLATFORM_IDS);
export type PlatformId = z.infer<typeof PlatformId>;

/**
 * quick: one fast model call, then deterministic validation (one repair call only if it fails).
 * deep:  a stronger model, the same validation, and a quality check by a different model. Slower.
 * auto:  deep for complex prompts, quick otherwise.
 * The API still accepts "professional" (= auto) and "advanced" (= deep) from older clients.
 */
export const OPTIMIZATION_MODES = ["quick", "deep", "auto"] as const;
export const OptimizationMode = z.enum(OPTIMIZATION_MODES);
export type OptimizationMode = z.infer<typeof OptimizationMode>;
export const ResolvedMode = z.enum(["quick", "deep"]);
export type ResolvedMode = z.infer<typeof ResolvedMode>;

/** Read a stored mode, including values saved by older versions. */
export function normalizeMode(value: unknown): OptimizationMode {
  if (value === "quick" || value === "deep" || value === "auto") return value;
  if (value === "advanced") return "deep";
  return "auto"; // "professional" and anything unknown
}

export const MODE_LABELS: Record<OptimizationMode, { label: string; hint: string }> = {
  quick: { label: "Quick", hint: "One fast model call, checked by rules. Usually 4 to 8 seconds." },
  deep: { label: "Deep", hint: "Stronger model and a second model's review. Up to 30 seconds." },
  auto: { label: "Auto", hint: "Quick for most prompts, Deep for complex ones." },
};

export const MAX_PROMPT_CHARS = 20_000;

export const OptimizeRequest = z.object({
  prompt: z.string().trim().min(1, "Write a prompt first.").max(MAX_PROMPT_CHARS),
  platform: PlatformId.default("generic"),
  mode: OptimizationMode.default("auto"),
  target_model: z.string().max(120).nullish(),
  language: z.string().max(16).nullish(),
  custom_instructions: z.string().max(4_000).nullish(),
  pinned_skills: z.array(z.string().max(80)).max(12).default([]),
  disabled_skills: z.array(z.string().max(80)).max(64).default([]),
  save_to_history: z.boolean().default(false),
});
export type OptimizeRequest = z.input<typeof OptimizeRequest>;

export const Intent = z.object({
  primary_objective: z.string(),
  secondary_objectives: z.array(z.string()),
  domain: z.string(),
  task_type: z.string(),
  complexity: z.enum(["low", "medium", "high"]),
  expected_deliverable: z.string(),
  constraints: z.array(z.string()),
  missing_information: z.array(z.string()),
  target_model: z.string().nullable(),
  language: z.string(),
});
export type Intent = z.infer<typeof Intent>;

export const ContextReport = z.object({
  facts: z.array(z.string()),
  assumptions: z.array(z.string()),
  preferences: z.array(z.string()),
  constraints: z.array(z.string()),
  missing: z.array(z.string()),
});
export type ContextReport = z.infer<typeof ContextReport>;

export const ActivatedSkill = z.object({
  id: z.string(),
  name: z.string(),
  category: z.string(),
  score: z.number(),
  reason: z.string(),
});
export type ActivatedSkill = z.infer<typeof ActivatedSkill>;

export const CriterionScore = z.object({
  key: z.string(),
  label: z.string(),
  score: z.number().min(0).max(10),
  explanation: z.string(),
});

export const Evaluation = z.object({
  overall: z.number().min(0).max(10),
  criteria: z.array(CriterionScore),
  method: z.enum(["model", "heuristic"]),
  disclaimer: z.string(),
});
export type Evaluation = z.infer<typeof Evaluation>;

export const Improvement = z.object({
  category: z.enum(["clarity", "context", "constraints", "deliverable", "structure", "model-fit"]),
  description: z.string(),
});
export type Improvement = z.infer<typeof Improvement>;

export const ValidationIssue = z.object({
  code: z.string(),
  severity: z.enum(["hard", "soft"]),
  message: z.string(),
});
export type ValidationIssue = z.infer<typeof ValidationIssue>;

/** Deterministic checks on an AI-written prompt: names, numbers, currencies, units, constraints, language. */
export const ValidationReport = z.object({
  status: z.enum(["passed", "repaired", "failed", "skipped"]),
  issues: z.array(ValidationIssue),
  repair_attempted: z.boolean(),
  fixed: z.array(z.string()).optional(),
  checked: z.array(z.string()),
});
export type ValidationReport = z.infer<typeof ValidationReport>;

export const OptimizeResponse = z.object({
  id: z.string(),
  engine_mode: z.enum(["ai", "local"]),
  mode: z.string().optional(),
  resolved_mode: ResolvedMode.optional(),
  original: z.string(),
  optimized: z.string(),
  intent: Intent,
  context: ContextReport,
  skills: z.array(ActivatedSkill),
  evaluation: Evaluation,
  improvements: z.array(Improvement),
  clarifying_questions: z.array(z.string()),
  refinement_rounds: z.number().int().min(0),
  warnings: z.array(z.string()),
  provider: z.string().nullish(),
  model: z.string().nullable(),
  evaluator_model: z.string().nullish(),
  validation: ValidationReport.nullish(),
  usage: z
    .object({
      input_tokens: z.number().int(),
      output_tokens: z.number().int(),
      calls: z.number().int().optional(),
      provider_ms: z.number().int().optional(),
    })
    .nullable(),
  latency_ms: z.number().int(),
  saved: z.boolean(),
});
export type OptimizeResponse = z.infer<typeof OptimizeResponse>;

export const SkillSummary = z.object({
  id: z.string(),
  name: z.string(),
  category: z.string(),
  description: z.string(),
  version: z.string(),
});
export type SkillSummary = z.infer<typeof SkillSummary>;

export const ApiError = z.object({
  error: z.object({ code: z.string(), message: z.string() }),
});
export type ApiError = z.infer<typeof ApiError>;
