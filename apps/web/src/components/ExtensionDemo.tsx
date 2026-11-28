"use client";

import { useState } from "react";
import { EXTENSION_EXAMPLE as X } from "@/lib/examples";

/**
 * The extension flow as a live HTML mock, driven by the visitor (no autoplay): type, click UNI, review, apply.
 * The text is a real local-engine output. Send is never pressed by UNI; the mock shows that too.
 */

const STEPS = [
  ["Type", "Write your prompt on chatgpt.com or claude.ai as usual."],
  ["Click UNI", "The UNI button sits on the prompt box. Pick Quick, Deep or Auto."],
  ["Review", "Read the upgraded prompt, the activated skills and the checks."],
  ["Apply", "UNI puts it in the box. You press Send, or edit it first."],
] as const;

export function ExtensionDemo() {
  const [step, setStep] = useState(0);
  const text = step === 3 ? X.upgraded : X.request;

  return (
    <div className="xd">
      <ol className="xd-steps" aria-label="Extension steps">
        {STEPS.map(([t, b], i) => (
          <li key={t}>
            <button
              type="button"
              className="xd-step"
              aria-current={i === step ? "step" : undefined}
              onClick={() => setStep(i)}
            >
              <span className="font-mono text-[11px] text-fg-subtle">0{i + 1}</span>
              <span className="flex flex-col items-start gap-0.5 text-left">
                <span className="text-[15px] font-medium text-fg">{t}</span>
                <span className="text-[13px] leading-[20px] text-fg-muted">{b}</span>
              </span>
            </button>
          </li>
        ))}
      </ol>

      <div className="xd-stage" role="group" aria-label={`Mock of step ${step + 1}: ${STEPS[step]?.[0] ?? ""}`}>
        <div className="xd-browser">
          <div className="xd-bar">
            <span className="xd-dots" aria-hidden>
              <i />
              <i />
              <i />
            </span>
            <span className="xd-url">chatgpt.com</span>
            <span className="font-mono text-[11px] text-fg-subtle">mock</span>
          </div>
          <div className="xd-page">
            <div className="xd-composer" data-step={step}>
              <span className="xd-uni" data-on={step === 1 || undefined}>
                <span aria-hidden className="size-1.5 bg-accent" />
                UNI
              </span>
              <p className="xd-text">
                {text}
                {step === 0 ? <span className="caret" aria-hidden /> : null}
              </p>
              <div className="flex items-center justify-between pt-3">
                <span className="font-mono text-[11px] text-fg-muted">{step === 3 ? "Applied · not sent" : "Prompt box"}</span>
                <span className="xd-send" aria-hidden>
                  ↑
                </span>
              </div>
            </div>

            {step === 1 || step === 2 ? (
              <div className="xd-drawer">
                <div className="flex items-center justify-between border-b border-border pb-3">
                  <span className="text-[14px] font-semibold tracking-[-0.03em]">
                    UNI<span className="text-accent">.</span>AI
                  </span>
                  <span className="font-mono text-[11px] text-fg-subtle">{X.engineLabel}</span>
                </div>
                {step === 1 ? (
                  <div className="flex flex-col gap-3 pt-3">
                    <span className="uni-eyebrow">Mode</span>
                    <div className="grid grid-cols-3 gap-1.5">
                      {["Quick", "Deep", "Auto"].map((m) => (
                        <span key={m} className="xd-mode" data-on={m === "Quick" || undefined}>
                          {m}
                        </span>
                      ))}
                    </div>
                    <span className="flex h-9 items-center justify-center rounded-[4px] bg-accent text-[13px] font-medium text-accent-fg">
                      Optimize
                    </span>
                  </div>
                ) : (
                  <div className="flex flex-col gap-3 pt-3">
                    <span className="uni-eyebrow">Upgraded prompt</span>
                    <p className="max-h-[132px] overflow-auto font-mono text-[11.5px] leading-[18px] text-fg">{X.upgraded}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {X.skills.map((s) => (
                        <span key={s} className="uni-tag !min-h-5 !text-[11px]">
                          {s}
                        </span>
                      ))}
                    </div>
                    <div className="grid grid-cols-2 gap-1.5">
                      <span className="xd-mode">Copy</span>
                      <span className="xd-mode" data-on>
                        Use this prompt
                      </span>
                    </div>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
        <div className="flex items-center justify-between gap-3 pt-4">
          <button type="button" className="btn btn-secondary min-h-10 px-4 text-[14px]" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>
            Back
          </button>
          <span className="font-mono text-[12px] text-fg-subtle" aria-live="polite">
            Step {step + 1} of {STEPS.length}
          </span>
          <button type="button" className="btn btn-primary min-h-10 px-4 text-[14px]" onClick={() => setStep((s) => (s + 1) % STEPS.length)}>
            {step === STEPS.length - 1 ? "Start over" : "Next"}
          </button>
        </div>
      </div>
    </div>
  );
}
