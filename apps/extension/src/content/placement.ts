/** Pure placement maths for the inline and floating buttons, kept apart from React so it can be tested. */

export interface Box {
  top: number;
  left: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
}
export interface Size {
  width: number;
  height: number;
}
export interface Point {
  x: number;
  y: number;
}

const GAP = 6;
const EDGE = 8;

export function onScreen(r: Box, view: Size): boolean {
  return r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < view.height && r.left < view.width;
}

/**
 * Inline button: just above the composer's top-right corner. When there is no room above (composer at the
 * top of the window), just below it; when there is no room there either, inside its top-right corner.
 * Always kept inside the window.
 */
export function inlinePosition(anchor: Box, btn: Size, view: Size): Point {
  let y = anchor.top - btn.height - GAP;
  if (y < EDGE) y = anchor.bottom + GAP;
  if (y + btn.height > view.height - EDGE) y = anchor.top + GAP;
  const x = anchor.right - btn.width - EDGE;
  return clamp({ x, y }, btn, view);
}

export function clamp(p: Point, btn: Size, view: Size): Point {
  return {
    x: Math.round(Math.min(Math.max(EDGE, p.x), Math.max(EDGE, view.width - btn.width - EDGE))),
    y: Math.round(Math.min(Math.max(EDGE, p.y), Math.max(EDGE, view.height - btn.height - EDGE))),
  };
}

/** Default spot for the floating button: bottom-right, above where chat sites put their own controls. */
export function defaultFloating(btn: Size, view: Size): Point {
  return clamp({ x: view.width - btn.width - 20, y: view.height - btn.height - 120 }, btn, view);
}

/** Pages where no prompt box is expected, so not even the floating button is shown. */
const NO_BUTTON_PATHS = /^\/(login|logout|signup|sign-up|auth|oauth|magic-link|verify|onboarding)(\/|$)/i;

export function buttonAllowedOn(pathname: string): boolean {
  return !NO_BUTTON_PATHS.test(pathname);
}
