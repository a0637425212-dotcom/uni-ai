import { describe, expect, it } from "vitest";
import { buttonAllowedOn, clamp, defaultFloating, inlinePosition, onScreen } from "./placement";

const view = { width: 1366, height: 860 };
const btn = { width: 60, height: 28 };
const box = (top: number, left: number, width: number, height: number) => ({ top, left, width, height, right: left + width, bottom: top + height });

describe("inline button placement", () => {
  it("sits above the composer's top-right corner", () => {
    // Live ChatGPT, signed out, 1366x860: composer form at about (436,400) 718x68.
    const p = inlinePosition(box(400, 436, 718, 68), btn, view);
    expect(p).toEqual({ x: 436 + 718 - 60 - 8, y: 400 - 28 - 6 });
  });

  it("goes below when there is no room above, inside when there is no room below either", () => {
    expect(inlinePosition(box(10, 100, 600, 40), btn, view).y).toBe(10 + 40 + 6);
    expect(inlinePosition(box(4, 100, 600, 850), btn, view).y).toBe(8 + 2); // inside, then clamped to the edge
  });

  it("never leaves the window", () => {
    const p = inlinePosition(box(300, -50, 40, 40), btn, view);
    expect(p.x).toBeGreaterThanOrEqual(8);
    const q = inlinePosition(box(300, 1300, 400, 40), btn, view);
    expect(q.x).toBeLessThanOrEqual(view.width - btn.width - 8);
  });
});

describe("floating button placement", () => {
  it("defaults to bottom-right and clamps a saved spot into a smaller window", () => {
    const d = defaultFloating(btn, view);
    expect(d.x).toBe(view.width - 60 - 20);
    expect(clamp({ x: 5000, y: -40 }, btn, { width: 375, height: 700 })).toEqual({ x: 375 - 60 - 8, y: 8 });
  });

  it("knows when a box is off screen", () => {
    expect(onScreen(box(900, 0, 100, 40), view)).toBe(false);
    expect(onScreen(box(-60, 0, 100, 40), view)).toBe(false);
    expect(onScreen(box(600, 0, 100, 40), view)).toBe(true);
  });

  it("stays off sign-in pages", () => {
    expect(buttonAllowedOn("/login")).toBe(false);
    expect(buttonAllowedOn("/auth/callback")).toBe(false);
    expect(buttonAllowedOn("/")).toBe(true);
    expect(buttonAllowedOn("/c/68a1")).toBe(true);
    expect(buttonAllowedOn("/new")).toBe(true);
    expect(buttonAllowedOn("/loginless-chat")).toBe(true);
  });
});
