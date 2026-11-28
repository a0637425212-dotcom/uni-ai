import { StrictMode, useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { createRoot, type Root } from "react-dom/client";
import { EngineIcon, Wordmark } from "@uni/ui";
import css from "../styles.css?inline";
import type { PageInfo, TabRequest } from "../shared/messages";
import { sendToBackground } from "../shared/messages";
import { getSettings } from "../shared/storage";
import { OptimizePanel } from "../ui/OptimizePanel";
import { adapterFor, type PlatformAdapter } from "./adapters";
import { anchorRect, describe, findComposer, isChallengePage } from "./adapters/detect";
import {
  buttonAllowedOn,
  clamp,
  defaultFloating,
  inlinePosition,
  onScreen,
  type Point,
  type Size,
} from "./placement";

/**
 * Content script: puts a discreet UNI button next to the prompt box and an optimization panel, both inside a
 * closed shadow root so neither the page's CSS nor its scripts can reach our UI, and ours can't break the page.
 *
 * Built to survive the host page changing under it:
 *   - the composer is found by `findComposer` (visible + editable, known selectors then a heuristic);
 *   - the search re-runs on DOM changes (throttled), resize, scroll, focus, SPA navigation and a 1 s poll;
 *   - if the page removes our host element, it is put back (same node, so the UI keeps its state);
 *   - when no usable composer is on screen for a moment, a small draggable floating button takes over.
 * The current state is on the host element for diagnostics: `document.getElementById("uni-ai-host").dataset`.
 */

const adapter = adapterFor(location);
const FALLBACK_DELAY_MS = 1200;
const POLL_MS = 1000;
const MUTATION_THROTTLE_MS = 120;

type Mode = "searching" | "inline" | "floating" | "hidden";

interface ComposerState {
  el: HTMLElement | null;
  via: string;
  anchor: DOMRect | null;
  visible: boolean;
  path: string;
  /** A bot-check page is showing instead of the chat. */
  challenge: boolean;
}

const view = (): Size => ({ width: window.innerWidth, height: window.innerHeight });

function useComposer(a: PlatformAdapter): ComposerState {
  const [state, setState] = useState<ComposerState>({
    el: null,
    via: "none",
    anchor: null,
    visible: false,
    path: location.pathname,
    challenge: false,
  });

  useEffect(() => {
    const ids = new WeakMap<HTMLElement, number>();
    let nextId = 1;
    let lastKey = "";
    let frame = 0;
    let timer = 0;
    let observed: HTMLElement | null = null;

    const scan = () => {
      frame = 0;
      const found = findComposer(document, a.selectors);
      const el = found?.el ?? null;
      if (el !== observed) {
        ro?.disconnect();
        observed = el;
        if (el) ro?.observe(el);
      }
      const anchor = el ? anchorRect(el) : null;
      const visible = !!anchor && onScreen(anchor, view());
      const challenge = !el && isChallengePage(document);
      if (el && !ids.has(el)) ids.set(el, nextId++);
      const r = anchor ? [anchor.top, anchor.left, anchor.right, anchor.bottom].map(Math.round).join(",") : "";
      const key = `${el ? ids.get(el) : 0}|${found?.via}|${r}|${visible}|${challenge}|${location.pathname}|${window.innerWidth}x${window.innerHeight}`;
      if (key === lastKey) return;
      lastKey = key;
      setState({ el, via: found?.via ?? "none", anchor, visible, path: location.pathname, challenge });
    };
    /** Next frame: for scroll and resize, where the button must follow the box without lag. */
    const now = () => {
      if (!frame) frame = requestAnimationFrame(scan);
    };
    /** Throttled: for DOM mutations, which chat sites produce constantly while streaming. */
    const soon = () => {
      if (timer) return;
      timer = window.setTimeout(() => {
        timer = 0;
        now();
      }, MUTATION_THROTTLE_MS);
    };

    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(now) : null;
    const mo = new MutationObserver(soon);
    mo.observe(document.documentElement, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["hidden", "aria-hidden", "inert", "contenteditable", "disabled", "readonly"],
    });
    const poll = window.setInterval(now, POLL_MS);
    window.addEventListener("resize", now);
    window.addEventListener("scroll", now, true);
    window.addEventListener("focusin", now, true);
    window.addEventListener("popstate", now);
    window.addEventListener("hashchange", now);
    now();

    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      clearInterval(poll);
      mo.disconnect();
      ro?.disconnect();
      window.removeEventListener("resize", now);
      window.removeEventListener("scroll", now, true);
      window.removeEventListener("focusin", now, true);
      window.removeEventListener("popstate", now);
      window.removeEventListener("hashchange", now);
    };
  }, [a]);

  return state;
}

/** Reads a stored value without throwing when the extension was reloaded under this page. */
async function storageGet<T>(key: string): Promise<T | undefined> {
  try {
    const got = await chrome.storage.local.get(key);
    return got[key] as T | undefined;
  } catch {
    return undefined;
  }
}
function storageSet(key: string, value: unknown): void {
  try {
    void chrome.storage.local.set({ [key]: value }).catch(() => undefined);
  } catch {
    /* extension context gone */
  }
}

function useSize(ref: RefObject<HTMLElement | null>, fallback: Size): Size {
  const [size, setSize] = useState<Size>(fallback);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const w = el.offsetWidth || fallback.width;
    const h = el.offsetHeight || fallback.height;
    if (w !== size.width || h !== size.height) setSize({ width: w, height: h });
  });
  return size;
}

function InlineButton({ anchor, open, applied, onToggle }: { anchor: DOMRect; open: boolean; applied: boolean; onToggle: () => void }) {
  const ref = useRef<HTMLButtonElement>(null);
  const size = useSize(ref, { width: 60, height: 28 });
  const p = inlinePosition(anchor, size, view());
  return (
    <button
      ref={ref}
      type="button"
      data-uni="inline"
      aria-label="Optimize prompt with UNI.AI"
      aria-expanded={open}
      onClick={onToggle}
      className={`fixed z-[2147483646] flex h-7 items-center gap-1.5 rounded-sm border bg-bg/90 px-2 text-[12px] font-medium shadow-[0_4px_16px_rgba(0,0,0,0.35)] backdrop-blur transition-[border-color,transform] duration-150 hover:border-accent focus-visible:border-accent focus-visible:outline-none active:scale-95 ${applied ? "border-success/60 text-success" : "border-border-strong text-fg"}`}
      style={{ top: p.y, left: p.x }}
    >
      <EngineIcon size={14} className={applied ? "text-success" : "text-accent"} />
      {applied ? "Applied" : "UNI"}
    </button>
  );
}

/**
 * Fallback when the composer can't be found or is off screen. Small, semi-transparent, bottom-right by default.
 * Drag it anywhere (pointer or touch), or focus it and use Alt+arrow keys; the spot is remembered per site as an
 * offset from the bottom-right corner, so it stays in place when the window is resized.
 */
function FloatingButton({ open, applied, onToggle }: { open: boolean; applied: boolean; onToggle: () => void }) {
  const ref = useRef<HTMLButtonElement>(null);
  const size = useSize(ref, { width: 64, height: 32 });
  const storeKey = `uniFloatingOffset:${location.hostname}`;
  const [offset, setOffset] = useState<Point | null>(null);
  const [, setViewTick] = useState(0);
  const drag = useRef<{ sx: number; sy: number; ox: number; oy: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);

  useEffect(() => {
    let alive = true;
    void storageGet<Point>(storeKey).then((saved) => {
      if (!alive) return;
      const v = view();
      const d = defaultFloating(size, v);
      setOffset(saved && Number.isFinite(saved.x) && Number.isFinite(saved.y) ? saved : { x: v.width - d.x, y: v.height - d.y });
    });
    const onResize = () => setViewTick((t) => t + 1);
    window.addEventListener("resize", onResize);
    return () => {
      alive = false;
      window.removeEventListener("resize", onResize);
    };
  }, [storeKey]);

  if (!offset) return null;
  const v = view();
  const pos = clamp({ x: v.width - offset.x, y: v.height - offset.y }, size, v);
  const place = (p: Point, save: boolean) => {
    const c = clamp(p, size, view());
    const o = { x: view().width - c.x, y: view().height - c.y };
    setOffset(o);
    if (save) storageSet(storeKey, o);
  };

  return (
    <button
      ref={ref}
      type="button"
      data-uni="floating"
      aria-label="Open UNI.AI prompt optimizer. Drag, or press Alt and an arrow key, to move it."
      title="UNI.AI: optimize your prompt (drag to move)"
      aria-expanded={open}
      className="fixed z-[2147483646] flex h-8 cursor-grab touch-none select-none items-center gap-1.5 rounded-sm border border-border-strong bg-bg/90 px-2.5 text-[12px] font-medium text-fg opacity-80 shadow-[0_4px_16px_rgba(0,0,0,0.35)] backdrop-blur transition-[opacity,border-color] duration-150 hover:border-accent hover:opacity-100 focus-visible:border-accent focus-visible:opacity-100 focus-visible:outline-none active:cursor-grabbing"
      style={{ top: pos.y, left: pos.x }}
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        drag.current = { sx: e.clientX, sy: e.clientY, ox: pos.x, oy: pos.y, moved: false };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        const d = drag.current;
        if (!d) return;
        const dx = e.clientX - d.sx;
        const dy = e.clientY - d.sy;
        if (!d.moved && Math.hypot(dx, dy) < 5) return;
        d.moved = true;
        place({ x: d.ox + dx, y: d.oy + dy }, false);
      }}
      onPointerUp={(e) => {
        const d = drag.current;
        drag.current = null;
        if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
        if (d?.moved) {
          suppressClick.current = true;
          place({ x: d.ox + e.clientX - d.sx, y: d.oy + e.clientY - d.sy }, true);
        }
      }}
      onPointerCancel={() => {
        drag.current = null;
      }}
      onClick={() => {
        if (suppressClick.current) {
          suppressClick.current = false;
          return;
        }
        onToggle();
      }}
      onKeyDown={(e) => {
        if (!e.altKey) return;
        const step = e.shiftKey ? 64 : 16;
        const moves: Record<string, Point> = {
          ArrowLeft: { x: -step, y: 0 },
          ArrowRight: { x: step, y: 0 },
          ArrowUp: { x: 0, y: -step },
          ArrowDown: { x: 0, y: step },
        };
        const m = moves[e.key];
        if (!m) return;
        e.preventDefault();
        place({ x: pos.x + m.x, y: pos.y + m.y }, true);
      }}
    >
      <EngineIcon size={14} className={applied ? "text-success" : "text-accent"} />
      {applied ? "Applied" : "UNI"}
    </button>
  );
}

function App({ a, host }: { a: PlatformAdapter; host: HTMLElement }) {
  const composer = useComposer(a);
  const [open, setOpen] = useState(false);
  const [showSetting, setShowSetting] = useState(true);
  const [fallback, setFallback] = useState(false);
  const elRef = useRef<HTMLElement | null>(null);
  elRef.current = composer.el;

  useEffect(() => {
    void getSettings()
      .then((s) => setShowSetting(s.showInlineButton))
      .catch(() => undefined);
    const onStorage = (changes: Record<string, chrome.storage.StorageChange>, area: string) => {
      const next = changes.settings?.newValue as { showInlineButton?: boolean } | undefined;
      if (area === "local" && next && typeof next.showInlineButton === "boolean") setShowSetting(next.showInlineButton);
    };
    try {
      chrome.storage.onChanged.addListener(onStorage);
    } catch {
      /* extension context gone */
    }
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      try {
        chrome.storage.onChanged.removeListener(onStorage);
      } catch {
        /* ignore */
      }
    };
  }, []);

  // Give the page a moment to render its composer before falling back to the floating button.
  useEffect(() => {
    if (composer.visible) {
      setFallback(false);
      return;
    }
    const t = window.setTimeout(() => setFallback(true), FALLBACK_DELAY_MS);
    return () => clearTimeout(t);
  }, [composer.visible]);

  const allowed = showSetting && buttonAllowedOn(composer.path) && !composer.challenge;
  const mode: Mode = !allowed ? "hidden" : composer.visible ? "inline" : fallback ? "floating" : "searching";

  useEffect(() => {
    host.dataset.uniState = mode;
    host.dataset.uniComposer = composer.el ? `${describe(composer.el)} via ${composer.via}` : "none";
    host.dataset.uniPlatform = a.id;
  }, [host, mode, composer.el, composer.via, a.id]);

  const readPrompt = useCallback(async () => (elRef.current ? a.read(elRef.current) : null), [a]);
  // After a successful Apply the panel steps aside so the prompt box can be reviewed; the button says "Applied" for a
  // moment. Nothing is sent: the person presses Send.
  const [applied, setApplied] = useState(false);
  const timers = useRef<number[]>([]);
  useEffect(() => () => timers.current.forEach((t) => window.clearTimeout(t)), []);
  const applyPrompt = useCallback(
    async (text: string) => {
      const ok = elRef.current?.isConnected ? await a.write(elRef.current, text) : false;
      if (ok) {
        setApplied(true);
        timers.current.forEach((t) => window.clearTimeout(t));
        timers.current = [
          window.setTimeout(() => {
            setOpen(false);
            elRef.current?.focus({ preventScroll: true });
          }, 1400),
          window.setTimeout(() => setApplied(false), 4500),
        ];
      }
      return ok;
    },
    [a],
  );
  const toggle = useCallback(() => setOpen((o) => !o), []);

  return (
    <div className="uni-root" data-theme="dark">
      {mode === "inline" && composer.anchor ? (
        <InlineButton anchor={composer.anchor} open={open} applied={applied} onToggle={toggle} />
      ) : null}
      {mode === "floating" ? <FloatingButton open={open} applied={applied} onToggle={toggle} /> : null}
      <span className="sr-only" aria-live="polite">
        {applied ? "Prompt applied to the chat box. Nothing was sent." : ""}
      </span>

      {open ? (
        <aside
          role="dialog"
          aria-label="UNI.AI prompt optimizer"
          className="fixed right-4 top-16 z-[2147483647] flex max-h-[calc(100vh-5rem)] w-[400px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-md border border-border-strong bg-bg shadow-[0_24px_64px_rgba(0,0,0,0.5)]"
        >
          <header className="flex items-center justify-between border-b border-border px-4 py-3">
            <div className="flex items-center gap-2">
              <Wordmark size="sm" />
              <span className="font-mono text-[11px] uppercase text-fg-subtle">· {a.name}</span>
            </div>
            <div className="flex items-center gap-1">
              <button
                className="rounded-xs px-2 py-1 text-[12px] text-fg-muted hover:bg-surface hover:text-fg"
                onClick={() => void sendToBackground({ type: "panel:open" })}
                title="Open in side panel"
              >
                Side panel
              </button>
              <button
                aria-label="Close"
                className="rounded-xs px-2 py-1 text-[14px] text-fg-muted hover:bg-surface hover:text-fg"
                onClick={() => setOpen(false)}
              >
                ✕
              </button>
            </div>
          </header>
          <div className="overflow-y-auto p-4">
            {composer.el ? (
              <OptimizePanel platform={a.id} readPrompt={readPrompt} applyPrompt={applyPrompt} compact />
            ) : (
              <p className="text-[13px] text-fg-muted">
                Can't find the prompt box on this page. Open a chat, or use the side panel to optimize a prompt by hand.
              </p>
            )}
          </div>
        </aside>
      ) : null}
    </div>
  );
}

function mount(a: PlatformAdapter) {
  // A copy left by an earlier instance of this script (extension reloaded under the page) is dead: replace it.
  document.getElementById("uni-ai-host")?.remove();
  document.querySelectorAll("style[data-uni='properties']").forEach((s) => s.remove());

  // Tailwind v4 registers custom properties with @property, which only works at document level.
  const props = css.match(/@property[^{]+\{[^}]*\}/g);
  const global = props ? document.createElement("style") : null;
  if (global && props) {
    global.dataset.uni = "properties";
    global.textContent = props.join("\n");
    (document.head ?? document.documentElement).appendChild(global);
  }
  const host = document.createElement("div");
  host.id = "uni-ai-host";
  host.style.all = "initial";
  host.dataset.uniVersion = chrome.runtime.getManifest().version;
  document.documentElement.appendChild(host);
  const shadow = host.attachShadow({ mode: "closed" });
  const style = document.createElement("style");
  style.textContent = css;
  shadow.appendChild(style);
  const container = document.createElement("div");
  shadow.appendChild(container);
  const root: Root = createRoot(container);
  root.render(
    <StrictMode>
      <App a={a} host={host} />
    </StrictMode>,
  );

  // Watchdog: some pages re-render <html>/<body> children or strip unknown nodes. Put ours back.
  let watch: MutationObserver | null = null;
  let poll = 0;
  const teardown = () => {
    watch?.disconnect();
    clearInterval(poll);
    root.unmount();
    host.remove();
    global?.remove();
  };
  const ensureAttached = () => {
    if (!chrome.runtime?.id) {
      teardown(); // extension reloaded or removed: this copy can no longer talk to it
      return;
    }
    if (!host.isConnected) document.documentElement.appendChild(host);
    if (global && !global.isConnected) (document.head ?? document.documentElement).appendChild(global);
  };
  watch = new MutationObserver(ensureAttached);
  watch.observe(document.documentElement, { childList: true });
  if (document.head) watch.observe(document.head, { childList: true });
  poll = window.setInterval(ensureAttached, POLL_MS);
  console.info(`[UNI.AI] content script ${host.dataset.uniVersion} active on ${location.hostname}`);
}

// Side panel ↔ page bridge: read/apply the prompt for the side-panel fallback.
chrome.runtime.onMessage.addListener((msg: TabRequest, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) return false;
  const el = adapter?.findInput() ?? null;
  if (msg.type === "page:info") {
    sendResponse({ platform: adapter?.id ?? null, hasInput: !!el } satisfies PageInfo);
  } else if (msg.type === "page:getPrompt") {
    sendResponse(el && adapter ? adapter.read(el) : null);
  } else if (msg.type === "page:setPrompt") {
    if (!el || !adapter) sendResponse(false);
    else void adapter.write(el, msg.text).then(sendResponse);
    return true;
  }
  return false;
});

if (adapter && window.top === window) mount(adapter);
