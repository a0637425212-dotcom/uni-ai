"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { OptimizationMode, OptimizeResponse, PlatformId } from "@uni/shared";
import { MAX_PROMPT_CHARS, MODE_LABELS, normalizeMode, OPTIMIZATION_MODES } from "@uni/shared";
import { Button, cn, EngineIcon, OptimizationResult, Panel } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { uni, type Profile } from "@/lib/api";

const PLATFORMS: { id: PlatformId; label: string }[] = [
  { id: "generic", label: "Any assistant" },
  { id: "chatgpt", label: "ChatGPT" },
  { id: "claude", label: "Claude" },
  { id: "gemini", label: "Gemini" },
  { id: "perplexity", label: "Perplexity" },
  { id: "grok", label: "Grok" },
  { id: "deepseek", label: "DeepSeek" },
  { id: "mistral", label: "Le Chat (Mistral)" },
  { id: "nano_banana", label: "Nano Banana (images)" },
  { id: "kling", label: "Kling (video)" },
  { id: "higgsfield", label: "Higgsfield (image and video)" },
  { id: "elevenlabs", label: "ElevenLabs (voice and audio)" },
];

const MODES = OPTIMIZATION_MODES.map((id) => ({ id, ...MODE_LABELS[id] }));

export default function StudioPage() {
  const qc = useQueryClient();
  const profile = useQuery({ queryKey: ["profile"], queryFn: () => uni<Profile>("me/profile") });
  const [prompt, setPrompt] = useState("");
  const [platform, setPlatform] = useState<PlatformId>("generic");
  const [mode, setMode] = useState<OptimizationMode | null>(null);
  const [save, setSave] = useState(false);
  const [copied, setCopied] = useState(false);
  const activeMode: OptimizationMode = mode ?? normalizeMode(profile.data?.default_mode);

  const run = useMutation({
    mutationFn: () =>
      uni<OptimizeResponse>("optimize", {
        method: "POST",
        body: { prompt, platform, mode: activeMode, save_to_history: save },
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["usage"] });
      if (save) void qc.invalidateQueries({ queryKey: ["history"] });
    },
  });

  return (
    <>
      <PageHeader
        title="Prompt Studio"
        description="Optimize a prompt here, then copy it into any assistant. Your skill preferences and custom instructions apply."
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            setCopied(false);
            run.mutate();
          }}
        >
          <label className="flex flex-col gap-1.5">
            <span className="text-[13px] font-medium">Your prompt</span>
            <textarea
              className="field min-h-[240px] font-sans"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              maxLength={MAX_PROMPT_CHARS}
              placeholder="Write the prompt you'd normally send…"
              required
            />
            <span className="self-end font-mono text-[11px] text-fg-subtle">
              {prompt.length.toLocaleString()} / {MAX_PROMPT_CHARS.toLocaleString()}
            </span>
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5">
              <span className="text-[13px] font-medium">Optimize for</span>
              <select className="field" value={platform} onChange={(e) => setPlatform(e.target.value as PlatformId)}>
                {PLATFORMS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex flex-col gap-1.5">
              <span className="text-[13px] font-medium" id="mode-label">
                Mode
              </span>
              <div className="flex h-10 rounded-md border border-border-strong p-0.5" role="radiogroup" aria-labelledby="mode-label">
                {MODES.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    role="radio"
                    aria-checked={activeMode === m.id}
                    title={m.hint}
                    onClick={() => setMode(m.id)}
                    className={cn(
                      "flex-1 rounded-sm text-[13px] font-medium transition-colors",
                      activeMode === m.id ? "bg-surface-raised text-fg" : "text-fg-muted hover:text-fg",
                    )}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
              <p className="text-[12px] text-fg-subtle">{MODE_LABELS[activeMode].hint}</p>
            </div>
          </div>

          <label className="flex items-start gap-2.5 text-[13px] text-fg-muted">
            <input type="checkbox" className="mt-0.5 accent-[var(--uni-accent)]" checked={save} onChange={(e) => setSave(e.target.checked)} />
            <span>
              Save to history{" "}
              {profile.data && !profile.data.sync_prompt_history ? (
                <span className="text-fg-subtle">
                  (history sync is off — turn it on in{" "}
                  <a className="text-accent hover:underline" href="/settings">
                    Settings
                  </a>{" "}
                  first)
                </span>
              ) : null}
            </span>
          </label>

          <Button type="submit" loading={run.isPending} disabled={!prompt.trim()} leading={<EngineIcon size={16} />}>
            Optimize prompt
          </Button>
          {run.isError ? <ErrorNote error={run.error} /> : null}
        </form>

        <Panel className="min-h-[320px] p-5">
          {run.data ? (
            <div className="flex flex-col gap-3">
              {copied ? <p className="text-[13px] text-success">Copied. Paste it into your assistant.</p> : null}
              <OptimizationResult
                result={run.data}
                onCopy={async (text) => {
                  await navigator.clipboard.writeText(text);
                  setCopied(true);
                }}
              />
            </div>
          ) : run.isPending ? (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-[14px] text-fg-muted" aria-live="polite">
              <EngineIcon size={28} className="animate-pulse text-accent" />
              UNI Engine running: intent, context, skills, compile, evaluate
            </div>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
              <EngineIcon size={28} className="text-fg-subtle" />
              <p className="text-[14px] text-fg-muted">The optimized prompt, its score and the skills used appear here.</p>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
