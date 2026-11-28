import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { palette, semantic, spacing } from "./index";

const css = readFileSync(fileURLToPath(new URL("./tokens.css", import.meta.url)), "utf8");

function block(selector: string): string {
  const start = css.indexOf(selector);
  expect(start, `selector ${selector} missing`).toBeGreaterThan(-1);
  return css.slice(start, css.indexOf("}", start));
}

describe("design tokens", () => {
  it("keeps CSS variables in sync with the TS source for both themes", () => {
    const themes = { dark: block('[data-theme="dark"]'), light: block('[data-theme="light"] {') };
    for (const [theme, body] of Object.entries(themes)) {
      for (const [key, value] of Object.entries(semantic[theme as "dark" | "light"])) {
        expect(body, `${theme} --uni-${key}`).toContain(`--uni-${key}: ${value};`);
      }
    }
  });

  it("uses the official brand palette", () => {
    expect(palette.primaryOrange).toBe("#ff801f");
    expect(palette.voidBlack).toBe("#000000");
    expect(palette.canvas).toBe("#050505");
    expect(Object.values(palette).every((c) => /^#[0-9a-f]{6}$/.test(c))).toBe(true);
  });

  it("includes every spacing step from the spec", () => {
    for (const step of [1, 2, 4, 5, 6, 7, 8, 10, 12, 16, 20, 24, 30, 32, 40]) {
      expect(spacing).toContain(step);
    }
  });

  it("derives hover/active states with color-mix", () => {
    expect(css).toContain("color-mix(in oklab, var(--uni-accent), white 10%)");
    expect(css).toContain("color-mix(in oklab, var(--uni-accent), black 12%)");
  });
});
