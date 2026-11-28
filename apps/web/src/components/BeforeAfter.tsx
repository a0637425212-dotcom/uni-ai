"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { ENGINE_BADGE, EXAMPLES } from "@/lib/examples";

/**
 * Before/after demo. Runs entirely in the browser from saved engine outputs (lib/examples.ts): no API call.
 * Tabs follow the WAI-ARIA tabs pattern: arrow keys, Home and End move between examples.
 */
export function BeforeAfter() {
  const [active, setActive] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const ex = EXAMPLES[active] ?? EXAMPLES[0]!;
  const [copied, setCopied] = useState(false);
  useEffect(() => setCopied(false), [active]);
  const copy = () => {
    navigator.clipboard?.writeText(ex.upgraded).then(
      () => {
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1600);
      },
      () => setCopied(false),
    );
  };

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const last = EXAMPLES.length - 1;
    const next =
      e.key === "ArrowRight" || e.key === "ArrowDown"
        ? active === last
          ? 0
          : active + 1
        : e.key === "ArrowLeft" || e.key === "ArrowUp"
          ? active === 0
            ? last
            : active - 1
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? last
              : null;
    if (next === null) return;
    e.preventDefault();
    setActive(next);
    tabs.current[next]?.focus();
  };

  return (
    <div className="ba">
      <div role="tablist" aria-label="Examples" aria-orientation="horizontal" className="ba-tabs" onKeyDown={onKey}>
        {EXAMPLES.map((x, i) => (
          <button
            key={x.id}
            ref={(el) => {
              tabs.current[i] = el;
            }}
            role="tab"
            id={`ba-tab-${x.id}`}
            aria-selected={i === active}
            aria-controls={`ba-panel-${x.id}`}
            tabIndex={i === active ? 0 : -1}
            className="ba-tab"
            onClick={() => setActive(i)}
          >
            <span className="font-mono text-[11px] text-fg-subtle">0{i + 1}</span>
            {x.tab}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`ba-panel-${ex.id}`} aria-labelledby={`ba-tab-${ex.id}`} tabIndex={0} className="ba-panel" key={ex.id}>
        <div className="ba-grid">
          <div className="ba-col">
            <div className="ba-head">
              <span className="uni-eyebrow">Original request</span>
              <span className="uni-tag">{ex.domain}</span>
            </div>
            <p className="ba-quote">{ex.request}</p>
          </div>
          <div className="ba-col ba-after">
            <div className="ba-head">
              <span className="uni-eyebrow !text-accent-soft">Upgraded request</span>
              <span className="flex items-center gap-2">
                <span className="uni-tag" data-tone={ex.engine === "ai" ? "accent" : undefined}>
                  {ENGINE_BADGE[ex.engine]}
                </span>
                <button type="button" className="ba-copy" onClick={copy} aria-label="Copy the upgraded request">
                  {copied ? "Copied" : "Copy"}
                </button>
                <span className="sr-only" aria-live="polite">
                  {copied ? "Upgraded request copied" : ""}
                </span>
              </span>
            </div>
            <pre className="ba-pre">{ex.upgraded}</pre>
          </div>
        </div>

        <dl className="ba-meta">
          <div>
            <dt className="uni-eyebrow">Target AI</dt>
            <dd className="flex items-center gap-2 text-[14px] text-fg">
              {ex.target.icon ? (
                <img src={ex.target.icon} alt="" width={16} height={16} className={ex.target.ink ? "ic-ink" : undefined} />
              ) : (
                <span aria-hidden className="size-1.5 bg-accent" />
              )}
              {ex.target.name}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="uni-eyebrow">Activated skills</dt>
            <dd className="flex flex-wrap gap-1.5">
              {ex.skills.map((s) => (
                <span key={s} className="uni-tag">
                  {s}
                </span>
              ))}
            </dd>
          </div>
          <div>
            <dt className="uni-eyebrow">Engine</dt>
            <dd className="font-mono text-[12px] leading-[18px] text-fg-muted">{ex.engineLabel}</dd>
          </div>
        </dl>

        <div className="ba-foot">
          {ex.questions.length > 0 ? (
            <p className="text-[14px] text-fg">
              <span className="uni-eyebrow mr-2">Asked back</span>
              {ex.questions.join(" ")}
            </p>
          ) : null}
          {ex.note ? <p className="text-[14px] text-fg-muted">{ex.note}</p> : null}
          <p className="font-mono text-[11px] text-fg-subtle">Source: {ex.source}. Shown verbatim.</p>
        </div>
      </div>
    </div>
  );
}
