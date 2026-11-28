import { useEffect, useState } from "react";
import { MODE_LABELS, OPTIMIZATION_MODES, type OptimizeResponse, type PlatformId } from "@uni/shared";
import { Button, cn, EngineIcon, MonoLabel, OptimizationResult } from "@uni/ui";
import { sendToBackground } from "../shared/messages";
import { getSettings, updateSettings } from "../shared/storage";
import { usePanel } from "./store";

/**
 * The optimization workflow, shared by the in-page panel and the side panel.
 * The host provides read/apply, which differ between the two surfaces.
 */
export interface OptimizePanelProps {
  platform: PlatformId;
  readPrompt: () => Promise<string | null>;
  applyPrompt?: (text: string) => Promise<boolean>;
  compact?: boolean;
}

const MODES = OPTIMIZATION_MODES.map((id) => ({ id, ...MODE_LABELS[id] }));

const STAGES = {
  quick: ["Intent", "Skills", "Compile", "Validate"],
  deep: ["Intent", "Skills", "Compile", "Validate", "Review"],
  auto: ["Intent", "Skills", "Compile", "Validate"],
};

export function OptimizePanel({ platform, readPrompt, applyPrompt, compact }: OptimizePanelProps) {
  const { phase, mode, setMode, start, succeed, fail, markApplied, reset } = usePanel();
  const [consent, setConsent] = useState<boolean | null>(null);
  const [applyError, setApplyError] = useState<string | null>(null);

  useEffect(() => {
    void getSettings().then((s) => {
      setConsent(s.consentReadPrompt);
      setMode(s.mode);
    });
  }, [setMode]);

  async function run() {
    setApplyError(null);
    const prompt = (await readPrompt())?.trim();
    if (!prompt) {
      fail("empty_prompt", "Write your prompt in the chat box first, then click Optimize.");
      return;
    }
    start(prompt);
    const res = await sendToBackground<OptimizeResponse>({ type: "optimize", prompt, platform, mode });
    if (res.ok) succeed(res.data);
    else fail(res.error.code, res.error.message);
  }

  async function apply(text: string) {
    if (!applyPrompt) return;
    const ok = await applyPrompt(text);
    if (ok) markApplied();
    else setApplyError("Couldn't insert the prompt automatically. It's been copied, so paste it into the chat box.");
    if (!ok) await navigator.clipboard.writeText(text).catch(() => undefined);
  }

  if (consent === null) return null;

  if (!consent) {
    return (
      <div className="flex flex-col gap-4 p-1">
        <MonoLabel>Before you start</MonoLabel>
        <p className="text-[14px] leading-relaxed text-fg">
          When you click <strong>Optimize</strong>, UNI.AI reads the text in this page's prompt box and sends it to the UNI
          Engine to be improved. It never reads your conversation, and it never sends a message for you.
        </p>
        <p className="text-[13px] text-fg-muted">
          With the AI engine on, your prompt is sent to the AI model provider UNI uses to write the optimized version.
          Prompts are only stored in your account if you turn on history sync.
        </p>
        <Button
          onClick={async () => {
            await updateSettings({ consentReadPrompt: true });
            setConsent(true);
          }}
        >
          I understand, continue
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center gap-1 rounded-sm border border-border p-0.5" role="radiogroup" aria-label="Optimization mode">
          {MODES.map((m) => (
            <button
              key={m.id}
              role="radio"
              aria-checked={mode === m.id}
              title={m.hint}
              onClick={() => {
                setMode(m.id);
                void updateSettings({ mode: m.id });
              }}
              className={cn(
                "h-7 flex-1 rounded-xs text-[12px] font-medium transition-colors",
                mode === m.id ? "bg-surface-raised text-fg" : "text-fg-muted hover:text-fg",
              )}
            >
              {m.label}
            </button>
          ))}
        </div>
        <p className="text-[11.5px] text-fg-subtle">{MODE_LABELS[mode].hint}</p>
      </div>

      {phase.kind === "idle" ? (
        <div className="flex flex-col gap-3">
          <p className="text-[13px] text-fg-muted">
            UNI reads your current prompt, works out what you're asking for, activates the relevant skills and compiles a
            better-specified version. You review it before anything changes.
          </p>
          <Button onClick={run} leading={<EngineIcon size={16} />}>
            Optimize prompt
          </Button>
        </div>
      ) : null}

      {phase.kind === "running" ? (
        <div className="flex flex-col gap-3" aria-live="polite">
          <div className="flex items-center gap-2">
            <EngineIcon size={16} className="text-accent [&_[data-anim=core]]:animate-pulse" />
            <span className="font-mono text-[12px] text-fg">UNI Engine running</span>
          </div>
          {mode !== "quick" ? (
            <p className="text-[12px] text-fg-subtle">
              {mode === "deep" ? "Deep uses a stronger model and a second review. It can take up to 30 seconds." : "Complex prompts switch to Deep and take longer."}
            </p>
          ) : null}
          <ol className="flex flex-wrap gap-1.5">
            {STAGES[mode].map((s) => (
              <li key={s} className="rounded-xs border border-border px-2 py-1 font-mono text-[11px] text-fg-subtle">
                {s}
              </li>
            ))}
          </ol>
          <pre className="max-h-28 overflow-hidden whitespace-pre-wrap rounded-sm border border-border bg-bg-subtle p-2 font-mono text-[12px] text-fg-muted">
            {phase.prompt}
          </pre>
        </div>
      ) : null}

      {phase.kind === "error" ? (
        <div className="flex flex-col gap-3" role="alert">
          <p className="rounded-sm border border-danger/30 bg-danger/5 p-3 text-[13px] text-fg">{phase.message}</p>
          {phase.code === "network_error" && /localhost|127\.0\.0\.1/.test(phase.message) ? (
            <p className="text-[12px] text-fg-muted">
              Check that the UNI API is running. In development, start it with <code className="font-mono">npm run dev:api</code>.
            </p>
          ) : null}
          <Button variant="secondary" onClick={reset}>
            Try again
          </Button>
        </div>
      ) : null}

      {phase.kind === "done" ? (
        <div className="flex flex-col gap-3">
          {phase.applied ? (
            <p className="rounded-sm border border-success/30 bg-success/5 p-2.5 text-[13px] text-success">
              Applied. Review it in the chat box, then press Send when you're ready.
            </p>
          ) : null}
          {applyError ? <p className="text-[13px] text-warning">{applyError}</p> : null}
          <OptimizationResult
            result={phase.result}
            onApply={applyPrompt ? apply : undefined}
            applyLabel="Apply to chat box"
            compact={compact}
          />
          <button className="self-start text-[12px] text-fg-muted hover:text-fg" onClick={reset}>
            ← Optimize again
          </button>
        </div>
      ) : null}
    </div>
  );
}
