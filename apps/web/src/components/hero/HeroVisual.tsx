"use client";

import { useEffect, useRef, useState } from "react";
import { EDGES, EDGES_V, NODES, NODES_V, PLATFORMS, VIEW, VIEW_V, pathD, pathDV, type GraphNode } from "./graph";

/**
 * Hero visual. The static SVG is always rendered (server HTML, no layout shift: the box has a fixed aspect
 * ratio). On a desktop with a fine pointer, WebGL and motion allowed, the three.js scene is imported after
 * the page has loaded and fades in over the same layout. Phones, reduced motion and missing WebGL keep the SVG.
 */

const EDGE_OPACITY = { intent: 0.4, core: 0.24, domain: 0.07, platform: 0.07 } as const;

/** Creating a WebGL context is slow (GPU process start-up), so this only runs when the scene is about to start, never
 * during hydration, and the probe context is released at once. */
function hasWebGL() {
  try {
    const c = document.createElement("canvas");
    const gl = c.getContext("webgl2") || c.getContext("webgl");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    return !!gl;
  } catch {
    return false;
  }
}

function Node({ n, glow }: { n: GraphNode; glow: string }) {
  if (n.kind === "core") {
    return (
      <g>
        <circle cx={n.x} cy={n.y} r={78} fill={`url(#${glow})`} />
        <circle cx={n.x} cy={n.y} r={64} fill="none" stroke="rgba(255,255,255,0.14)" />
        <circle cx={n.x} cy={n.y} r={48} fill="none" stroke="rgba(255,128,31,0.5)" strokeDasharray="2 6" />
        <polygon
          points={[0, 1, 2, 3, 4, 5].map((i) => `${n.x + 30 * Math.cos((Math.PI / 3) * i + Math.PI / 6)},${n.y + 30 * Math.sin((Math.PI / 3) * i + Math.PI / 6)}`).join(" ")}
          fill="none"
          stroke="#ff801f"
          strokeWidth={1.25}
        />
        <circle cx={n.x} cy={n.y} r={7} fill="#ff801f" />
      </g>
    );
  }
  if (n.kind === "domain") {
    return (
      <g>
        <rect x={n.x - 7} y={n.y - 7} width={14} height={14} transform={`rotate(45 ${n.x} ${n.y})`} fill="#050505" stroke="rgba(240,240,240,0.85)" />
        <circle cx={n.x} cy={n.y} r={2.5} fill="#ff801f" />
      </g>
    );
  }
  if (n.kind === "intent") {
    return (
      <g>
        <circle cx={n.x} cy={n.y} r={11} fill="#050505" stroke="rgba(240,240,240,0.9)" />
        <circle cx={n.x} cy={n.y} r={3.5} fill="#f0f0f0" />
      </g>
    );
  }
  return <circle cx={n.x} cy={n.y} r={6} fill="#050505" stroke="rgba(240,240,240,0.7)" />;
}

function edgeOpacity(fromKind: GraphNode["kind"]) {
  return EDGE_OPACITY[fromKind];
}

function StaticGraph({ vertical }: { vertical?: boolean }) {
  const view = vertical ? VIEW_V : VIEW;
  const nodes = vertical ? NODES_V : NODES;
  const edges = vertical ? EDGES_V : EDGES;
  const get = (id: string) => nodes.find((n) => n.id === id)!;
  const d = vertical ? pathDV : pathD;
  const glowId = vertical ? "hv-glow-v" : "hv-glow";
  const lit = vertical ? ["intent>core", "core>d0", "d0>target"] : ["intent>core", "core>d0", "d0>p1"];
  return (
    <svg viewBox={`0 0 ${view.w} ${view.h}`} className="hv-svg" aria-hidden focusable="false">
      <defs>
        <radialGradient id={glowId}>
          <stop offset="0" stopColor="#ff801f" stopOpacity="0.28" />
          <stop offset="1" stopColor="#ff801f" stopOpacity="0" />
        </radialGradient>
      </defs>
      {edges.map((e) => {
        const a = get(e.from);
        const b = get(e.to);
        const on = lit.includes(`${e.from}>${e.to}`);
        return (
          <path
            key={`${e.from}>${e.to}`}
            d={d(a, b)}
            fill="none"
            stroke={on ? "#ff801f" : "#ffffff"}
            strokeOpacity={on ? 0.85 : edgeOpacity(a.kind) * (vertical ? 2.2 : 1)}
            strokeWidth={on ? 1.25 : 1}
          />
        );
      })}
      {nodes.map((n) => (
        <Node key={n.id} n={n} glow={glowId} />
      ))}
    </svg>
  );
}

export function HeroVisual() {
  const host = useRef<HTMLDivElement>(null);
  const canvasHost = useRef<HTMLDivElement>(null);
  const [live, setLive] = useState(false);

  useEffect(() => {
    const el = host.current;
    const target = canvasHost.current;
    if (!el || !target) return;
    const desktop = window.matchMedia("(min-width: 1024px) and (pointer: fine)");
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (!desktop.matches || reduce.matches) return;

    let dispose: (() => void) | undefined;
    let cancelled = false;
    const labels = new Map<string, HTMLElement>();
    el.querySelectorAll<HTMLElement>("[data-node]").forEach((l) => labels.set(l.dataset.node!, l));

    const start = () => {
      if (cancelled || !hasWebGL()) return;
      import("./scene")
        .then(({ mountScene }) => {
          if (cancelled) return;
          dispose = mountScene(target, labels, () => setLive(true));
        })
        .catch((err) => console.warn("UNI hero: WebGL scene not started, the static diagram stays.", err));
    };
    // The scene is decoration: it starts on the first sign of a person (pointer, scroll, key) or 3 s after load,
    // whichever comes first, so it never competes with the page becoming interactive.
    const INTENT = ["pointermove", "wheel", "scroll", "keydown", "touchstart"] as const;
    let timer = 0;
    let begun = false;
    const begin = () => {
      if (begun) return;
      begun = true;
      INTENT.forEach((ev) => window.removeEventListener(ev, begin));
      window.clearTimeout(timer);
      if (typeof window.requestIdleCallback === "function") window.requestIdleCallback(start, { timeout: 1000 });
      else window.setTimeout(start, 50);
    };
    const onLoad = () => {
      INTENT.forEach((ev) => window.addEventListener(ev, begin, { once: true, passive: true }));
      timer = window.setTimeout(begin, 3000);
    };
    if (document.readyState === "complete") onLoad();
    else window.addEventListener("load", onLoad, { once: true });

    const stop = () => {
      dispose?.();
      dispose = undefined;
      setLive(false);
    };
    const onReduce = () => reduce.matches && stop();
    reduce.addEventListener("change", onReduce);
    return () => {
      cancelled = true;
      window.removeEventListener("load", onLoad);
      INTENT.forEach((ev) => window.removeEventListener(ev, begin));
      window.clearTimeout(timer);
      reduce.removeEventListener("change", onReduce);
      stop();
    };
  }, []);

  return (
    <figure className="hv" data-live={live || undefined} aria-label="Diagram: your intention goes into the UNI.AI engine, which brings in professional expertise from four domains and writes for the AI you use.">
      <div ref={host} className="hv-wide">
        <StaticGraph />
        <div ref={canvasHost} className="hv-canvas" />
        {NODES.map((n) => (
          <span
            key={n.id}
            data-node={n.id}
            className="hv-label"
            data-kind={n.kind}
            style={{ left: `${(n.x / VIEW.w) * 100}%`, top: `${(n.y / VIEW.h) * 100}%` }}
          >
            <span>{n.label}</span>
          </span>
        ))}
        <span aria-hidden className="hv-col" style={{ left: `${(80 / VIEW.w) * 100}%` }}>
          01 Intention
        </span>
        <span aria-hidden className="hv-col" style={{ left: `${(420 / VIEW.w) * 100}%` }}>
          02 Engine
        </span>
        <span aria-hidden className="hv-col" style={{ left: `${(735 / VIEW.w) * 100}%` }}>
          03 Expertise
        </span>
        <span aria-hidden className="hv-col" style={{ left: `${(1030 / VIEW.w) * 100}%` }}>
          04 Target AI
        </span>
        <span aria-hidden className="hv-hint">
          Point at a domain or an AI to route a request
        </span>
      </div>
      <div className="hv-tall">
        <div className="relative">
          <StaticGraph vertical />
          {NODES_V.map((n) => (
            <span
              key={n.id}
              className="hv-label"
              data-kind={n.kind === "platform" ? "target" : n.kind}
              style={{ left: `${(n.x / VIEW_V.w) * 100}%`, top: `${(n.y / VIEW_V.h) * 100}%` }}
            >
              <span>{n.label}</span>
            </span>
          ))}
        </div>
        <p className="mt-3 text-center font-mono text-[11px] leading-[18px] text-fg-subtle">{PLATFORMS.join(" · ")}</p>
      </div>
    </figure>
  );
}
