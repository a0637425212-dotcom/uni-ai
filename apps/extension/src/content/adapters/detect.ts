/**
 * Composer detection that survives redesigns.
 *
 * The old approach took the first element matching a selector list. That breaks two ways on a live site:
 * a selector stops matching after a redesign, or it matches an element that exists but is hidden (a mobile
 * composer kept in the DOM, a textarea fallback behind a rich editor), which gives a zero-size box and no
 * button. Here every candidate is checked for being editable and visible, then scored:
 *   - known selectors for the platform, earlier ones first;
 *   - any other visible editable element whose label or placeholder looks like a chat box;
 *   - bonuses for being in a form, near the bottom of the screen, wide, or focused.
 * The best visible one wins. If nothing qualifies the caller shows the floating button instead.
 */

export interface Composer {
  el: HTMLElement;
  /** How it was found, for diagnostics: the selector, or "heuristic". */
  via: string;
}

const HINT =
  /(ask|message|prompt|chat|reply|write|type here|send|help|demander|écri|envoyer|aide|اكتب|اسأل|رسالة|chatgpt|claude|anything)/i;
const MIN_WIDTH = 120;
const MIN_HEIGHT = 16;

export function isEditable(el: Element): el is HTMLElement {
  if (el instanceof HTMLTextAreaElement) return !el.disabled && !el.readOnly;
  if (el instanceof HTMLInputElement) return false; // single-line inputs are search boxes, not composers
  return el instanceof HTMLElement && (el.isContentEditable || el.getAttribute("contenteditable") === "true");
}

export function isVisible(el: HTMLElement): boolean {
  if (!el.isConnected) return false;
  if (el.closest("[hidden], [aria-hidden='true'], [inert]")) return false;
  const r = el.getBoundingClientRect();
  if (r.width < MIN_WIDTH || r.height < MIN_HEIGHT) return false;
  const view = el.ownerDocument.defaultView;
  const cs = view?.getComputedStyle(el);
  if (cs && (cs.display === "none" || cs.visibility === "hidden" || cs.visibility === "collapse" || cs.opacity === "0")) return false;
  return true;
}

function hintText(el: HTMLElement): string {
  const own = [el.getAttribute("placeholder"), el.getAttribute("aria-label"), el.getAttribute("data-placeholder"), el.id, el.getAttribute("name")];
  // ProseMirror / Lexical put the placeholder on the first paragraph.
  const p = el.querySelector("[data-placeholder]");
  own.push(p?.getAttribute("data-placeholder") ?? null);
  return own.filter(Boolean).join(" ");
}

function score(el: HTMLElement, rank: number | null): number {
  const r = el.getBoundingClientRect();
  const vh = el.ownerDocument.defaultView?.innerHeight || 800;
  let s = rank === null ? 0 : 100 - rank * 5;
  if (rank === null && HINT.test(hintText(el))) s += 40;
  if (el.closest("form")) s += 10;
  if (r.top > vh * 0.3) s += 8; // composers sit in the lower part of the screen
  if (r.width >= 300) s += 6;
  if (el.ownerDocument.activeElement === el || el.contains(el.ownerDocument.activeElement)) s += 15;
  return s;
}

/** Find the prompt box. `selectors` are the platform's known selectors, most specific first. */
export function findComposer(root: ParentNode, selectors: readonly string[]): Composer | null {
  const seen = new Set<HTMLElement>();
  let best: { c: Composer; s: number } | null = null;
  const consider = (el: Element, via: string, rank: number | null) => {
    if (!(el instanceof HTMLElement) || seen.has(el)) return;
    seen.add(el);
    if (!isEditable(el) || !isVisible(el)) return;
    // A generic match needs to look like a chat box, so a comment field or code editor elsewhere isn't picked.
    if (rank === null && !HINT.test(hintText(el)) && !el.closest("form")) return;
    const s = score(el, rank);
    if (!best || s > best.s) best = { c: { el, via }, s };
  };
  selectors.forEach((sel, i) => root.querySelectorAll(sel).forEach((el) => consider(el, sel, i)));
  root.querySelectorAll("textarea, [contenteditable='true'], [contenteditable=''], [role='textbox']").forEach((el) => consider(el, "heuristic", null));
  return (best as { c: Composer } | null)?.c ?? null;
}

/** Short description for diagnostics (no text content). */
export function describe(el: HTMLElement | null): string {
  if (!el) return "none";
  const id = el.id ? `#${el.id}` : "";
  const testid = el.getAttribute("data-testid");
  return `${el.tagName.toLowerCase()}${id}${testid ? `[data-testid=${testid}]` : ""}${el.isContentEditable ? "[contenteditable]" : ""}`;
}

/**
 * The box to place the button against: the composer's visual container (the rounded box around the input,
 * usually the form), not the input itself, which can be a one-line textarea inside a larger box.
 */
export function anchorRect(el: HTMLElement): DOMRect {
  const own = el.getBoundingClientRect();
  const form = el.closest("form");
  if (form) {
    const fr = form.getBoundingClientRect();
    if (fr.width >= own.width && fr.width <= own.width * 2.5 && fr.height <= Math.max(320, own.height * 4)) return fr;
  }
  let node: HTMLElement | null = el.parentElement;
  for (let i = 0; node && i < 4; i++, node = node.parentElement) {
    const r = node.getBoundingClientRect();
    if (r.height > own.height + 8 && r.width <= own.width * 1.6 && r.height <= Math.max(320, own.height * 4)) return r;
  }
  return own;
}

/**
 * Bot-check interstitials (Cloudflare "verify you are human") are served on the chat site's own URL. There is no
 * prompt box to help with there, so the button stays hidden; it never touches the check itself.
 */
export function isChallengePage(doc: Document): boolean {
  return !!doc.querySelector(
    "script[src*='challenges.cloudflare.com'], iframe[src*='challenges.cloudflare.com'], #challenge-error-text, #challenge-stage, .cf-turnstile",
  );
}
