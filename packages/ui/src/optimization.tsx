"use client";

import { useEffect, useId, useState } from "react";
import type { OptimizeResponse } from "@uni/shared";
import { cn } from "./cn";
import { SkillIcon } from "./icons";
import { Badge, Button, MonoLabel } from "./primitives";

/**
 * Shared result view for an optimization — used by the extension panel,
 * the side panel and the dashboard Prompt Studio, so all three look and
 * behave identically.
 */

export interface OptimizationResultProps {
  result: OptimizeResponse;
  /** Called with the (possibly edited) prompt. Omit to hide the Apply button. */
  onApply?: (text: string) => void;
  onCopy?: (text: string) => void;
  applyLabel?: string;
  compact?: boolean;
}

type View = "optimized" | "compare";

export function OptimizationResult({ result, onApply, onCopy, applyLabel = "Apply", compact }: OptimizationResultProps) {
  const [draft, setDraft] = useState(result.optimized);
  const [view, setView] = useState<View>("optimized");
  const [copied, setCopied] = useState(false);
  const editorId = useId();

  useEffect(() => setDraft(result.optimized), [result.optimized]);

  const edited = draft !== result.optimized;
  const failed = result.validation?.status === "failed";
  // Validation problems get their own panel; the rest stay in the warnings list.
  const issueMessages = new Set(result.validation?.issues.map((i) => i.message) ?? []);
  const warnings = result.warnings.filter((w) => !issueMessages.has(w));

  async function copy() {
    if (onCopy) onCopy(draft);
    else await navigator.clipboard.writeText(draft);
    setCopied(true);
    setTimeout(() => setCopied(false), 1400);
  }

  return (
    <div className="flex flex-col gap-4">
      <RunSummary result={result} />

      <ValidationView result={result} />

      {warnings.length > 0 ? (
        <ul className="rounded-sm border border-warning/30 bg-warning/5 px-3 py-2 text-[13px] text-warning">
          {warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      ) : null}

      <SkillList skills={result.skills} />

      <div className="flex items-center gap-1 rounded-sm border border-border p-0.5 self-start" role="tablist" aria-label="Prompt view">
        {(["optimized", "compare"] as const).map((v) => (
          <button
            key={v}
            role="tab"
            aria-selected={view === v}
            onClick={() => setView(v)}
            className={cn(
              "h-7 rounded-xs px-3 text-[12px] font-medium capitalize transition-colors",
              view === v ? "bg-surface-raised text-fg" : "text-fg-muted hover:text-fg",
            )}
          >
            {v === "compare" ? "Before / After" : "Optimized"}
          </button>
        ))}
      </div>

      {view === "optimized" ? (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={editorId} className="flex items-center justify-between">
            <MonoLabel>Optimized prompt{edited ? " · edited" : ""}</MonoLabel>
            {edited ? (
              <button className="text-[12px] text-info hover:underline" onClick={() => setDraft(result.optimized)}>
                Reset
              </button>
            ) : null}
          </label>
          <textarea
            id={editorId}
            dir="auto"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            spellCheck={false}
            className={cn(
              "w-full resize-y rounded-sm border border-border bg-bg p-3 font-mono text-[12.5px] leading-relaxed text-fg",
              "focus:border-info",
              compact ? "min-h-48" : "min-h-72",
            )}
          />
        </div>
      ) : (
        <div className={cn("grid gap-3", compact ? "grid-cols-1" : "md:grid-cols-2")}>
          <ComparePane label="Before" text={result.original} muted />
          <ComparePane label="After" text={draft} />
        </div>
      )}

      {result.improvements.length > 0 ? (
        <div className="flex flex-col gap-2">
          <MonoLabel>What changed</MonoLabel>
          <ul className="flex flex-col gap-1.5">
            {result.improvements.map((imp, i) => (
              <li key={i} className="flex gap-2 text-[13px] text-fg-muted">
                <span className="mt-0.5 shrink-0 font-mono text-[10px] uppercase text-accent">{imp.category}</span>
                <span>{imp.description}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.clarifying_questions.length > 0 ? (
        <div className="flex flex-col gap-2 rounded-sm border border-info/25 bg-info/5 p-3">
          <MonoLabel className="text-info">Worth answering for a better result</MonoLabel>
          <ul className="list-disc pl-4 text-[13px] text-fg">
            {result.clarifying_questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <EvaluationView evaluation={result.evaluation} />

      <div className="sticky bottom-0 flex gap-2 bg-gradient-to-t from-bg via-bg to-transparent pt-3">
        {onApply ? (
          <Button onClick={() => onApply(draft)} className="flex-1" variant={failed && !edited ? "secondary" : "primary"}>
            {failed && !edited ? `${applyLabel} anyway` : applyLabel}
          </Button>
        ) : null}
        <Button variant="secondary" onClick={copy} className={onApply ? undefined : "flex-1"}>
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
    </div>
  );
}

export function EngineModeBadge({ mode }: { mode: OptimizeResponse["engine_mode"] }) {
  return mode === "ai" ? (
    <Badge tone="success">AI engine</Badge>
  ) : (
    <Badge tone="warning" >Local engine · no AI call</Badge>
  );
}

const MODE_NAME = { quick: "Quick", deep: "Deep" } as const;

function seconds(ms: number): string {
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
}

/** Model ids are "vendor/name"; the name is enough on a small screen. */
function shortModel(id: string): string {
  return id.split("/").pop() ?? id;
}

/** Mode, validation status, duration, and which model wrote and which one scored the prompt. */
export function RunSummary({ result }: { result: OptimizeResponse }) {
  const resolved = result.resolved_mode;
  const calls = result.usage?.calls;
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <EngineModeBadge mode={result.engine_mode} />
        {resolved ? (
          <Badge tone={resolved === "deep" ? "info" : "neutral"}>
            {result.mode === "auto" ? `Auto · ${MODE_NAME[resolved]}` : MODE_NAME[resolved]}
          </Badge>
        ) : null}
        {result.validation ? <ValidationBadge status={result.validation.status} /> : null}
        {result.refinement_rounds > 0 ? <Badge>refined ×{result.refinement_rounds}</Badge> : null}
        <span className="ml-auto font-mono text-[11px] text-fg-subtle" title="Total optimization time">
          {seconds(result.latency_ms)}
        </span>
      </div>
      {result.model ? (
        <p className="font-mono text-[11px] text-fg-subtle">
          <span title={result.model}>{shortModel(result.model)}</span>
          {result.evaluator_model && result.evaluator_model !== result.model ? (
            <>
              {" "}· reviewed by <span title={result.evaluator_model}>{shortModel(result.evaluator_model)}</span>
            </>
          ) : null}
          {calls ? ` · ${calls} model call${calls === 1 ? "" : "s"}` : null}
        </p>
      ) : null}
    </div>
  );
}

const VALIDATION_BADGE = {
  passed: { tone: "success", label: "Checks passed" },
  repaired: { tone: "success", label: "Checks passed after repair" },
  failed: { tone: "danger", label: "Checks failed" },
  skipped: { tone: "neutral", label: "Checks skipped" },
} as const;

export function ValidationBadge({ status }: { status: NonNullable<OptimizeResponse["validation"]>["status"] }) {
  const b = VALIDATION_BADGE[status];
  return <Badge tone={b.tone}>{b.label}</Badge>;
}

/**
 * The deterministic checks: names, numbers, currencies, units, constraints, language.
 * A failed result is shown as failed, with what went wrong, never as a success.
 */
export function ValidationView({ result }: { result: OptimizeResponse }) {
  const v = result.validation;
  if (!v || v.status === "skipped") return null;
  const hard = v.issues.filter((i) => i.severity === "hard");
  const soft = v.issues.filter((i) => i.severity === "soft");
  if (v.status === "failed") {
    return (
      <div className="flex flex-col gap-2 rounded-sm border border-danger/35 bg-danger/5 p-3" role="alert">
        <MonoLabel className="text-danger">Failed validation · review before using</MonoLabel>
        <ul className="list-disc pl-4 text-[13px] text-fg">
          {hard.map((i) => (
            <li key={i.code + i.message}>{i.message}</li>
          ))}
        </ul>
        {soft.length > 0 ? (
          <ul className="list-disc pl-4 text-[12px] text-fg-muted">
            {soft.map((i) => (
              <li key={i.code + i.message}>{i.message}</li>
            ))}
          </ul>
        ) : null}
        <p className="text-[12px] text-fg-muted">
          {v.repair_attempted ? "UNI tried one automatic repair and it didn't fix this." : "The automatic repair couldn't run in the time available."}{" "}
          Edit the prompt below, or optimize again.
        </p>
      </div>
    );
  }
  return (
    <details className="rounded-sm border border-border">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2">
        <MonoLabel>{v.status === "repaired" ? "Validated after one repair" : "Validated"}</MonoLabel>
        <span className="text-[12px] text-fg-subtle">{v.checked.length} checks</span>
      </summary>
      <div className="flex flex-col gap-2 border-t border-border px-3 py-2.5 text-[12px] text-fg-muted">
        <p>Checked by rules, not by the model: {v.checked.join(", ")}.</p>
        {soft.length > 0 ? (
          <ul className="list-disc pl-4 text-warning">
            {soft.map((i) => (
              <li key={i.code + i.message}>{i.message}</li>
            ))}
          </ul>
        ) : null}
      </div>
    </details>
  );
}

function SkillList({ skills }: { skills: OptimizeResponse["skills"] }) {
  if (skills.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <MonoLabel>Activated skills · {skills.length}</MonoLabel>
      <ul className="flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <li
            key={s.id}
            title={s.reason}
            className="inline-flex h-7 items-center gap-1.5 rounded-sm border border-border-strong bg-surface px-2 text-[12px] text-fg"
          >
            <SkillIcon size={13} className="text-accent" />
            {s.name}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ComparePane({ label, text, muted }: { label: string; text: string; muted?: boolean }) {
  return (
    <div className="flex flex-col gap-1.5">
      <MonoLabel>{label}</MonoLabel>
      <pre
        dir="auto"
        className={cn(
          "max-h-80 overflow-auto whitespace-pre-wrap rounded-sm border border-border p-3 font-mono text-[12.5px] leading-relaxed",
          muted ? "bg-bg-subtle text-fg-muted" : "bg-bg text-fg",
        )}
      >
        {text}
      </pre>
    </div>
  );
}

export function EvaluationView({ evaluation }: { evaluation: OptimizeResponse["evaluation"] }) {
  return (
    <details className="group rounded-sm border border-border">
      <summary className="flex cursor-pointer list-none items-center justify-between px-3 py-2.5">
        <MonoLabel>Quality score · {evaluation.method === "model" ? "model review" : "rule-based"}</MonoLabel>
        <span className="font-mono text-[13px] text-fg">{evaluation.overall.toFixed(1)}<span className="text-fg-subtle">/10</span></span>
      </summary>
      <div className="flex flex-col gap-2.5 border-t border-border px-3 py-3">
        {evaluation.criteria.map((c) => (
          <div key={c.key} className="flex flex-col gap-1">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-fg">{c.label}</span>
              <span className="font-mono text-fg-muted">{c.score.toFixed(1)}</span>
            </div>
            <div className="h-1 overflow-hidden rounded-full bg-surface" aria-hidden>
              <div
                className={cn("h-full rounded-full", c.score >= 7 ? "bg-success" : c.score >= 4 ? "bg-warning" : "bg-danger")}
                style={{ width: `${c.score * 10}%` }}
              />
            </div>
            <p className="text-[12px] text-fg-subtle">{c.explanation}</p>
          </div>
        ))}
        <p className="pt-1 text-[11px] text-fg-subtle">{evaluation.disclaimer}</p>
      </div>
    </details>
  );
}
