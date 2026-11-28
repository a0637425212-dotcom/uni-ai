# Design system

Source of truth: `packages/design-tokens` (TS in `src/index.ts`, CSS in `src/tokens.css`, Tailwind 4 theme in `src/theme.css`; `tokens.test.ts` keeps them in sync). Components: `packages/ui`.

## Direction

A near-black canvas, a single warm orange accent, generous type, hairline borders and a faint 64 px architectural grid. The brand is a typographic wordmark, **UNI.AI**; there is no logo yet. Purple is not used anywhere in the brand.

## Colour (dark, the default)

| Token | Value | Use |
|---|---|---|
| `--uni-bg` | `#050505` (`palette.canvas`) | Page |
| `--uni-bg-subtle` | `#0a0a0a` | Alternate sections |
| `--uni-surface` / `--uni-surface-raised` | `#141414` / `#1c1c1c` | Panels, popovers |
| `--uni-border` / `--uni-border-strong` | white 8% / 16% | Hairlines, inputs |
| `--uni-fg` / `--uni-fg-muted` / `--uni-fg-subtle` | `#f0f0f0` / `#a1a1a1` / `#7a7a7a` | Text |
| `--uni-accent` | `#ff801f` | Primary buttons, focus, highlights (text on it: black) |
| `--uni-accent-glow` / `--uni-accent-soft` | `#ff5900` / `#ffa057` | Glows, hover |
| `--uni-success` / `--uni-info` / `--uni-warning` / `--uni-danger` | `#22ff99` / `#3b9eff` / `#ffc53d` / `#ff4d4d` | Status only |

A light theme is defined under `[data-theme="light"]`; the products ship dark.

## Type

- **Instrument Serif**: display headings (website hero and section titles, dashboard page titles).
- **Geist**: interface and body text.
- **Geist Mono**: labels, code, numbers, prompts.

All three are under the SIL Open Font License. The website and dashboard load them via the `geist` package and `next/font/google`; the extension bundles no web fonts and falls back to system fonts inside its shadow root.

## Brand primitives (`@uni/design-tokens/brand.css`)

Plain CSS shared by the website, the dashboard and the extension: `.uni-display` (Instrument Serif headline), `.uni-eyebrow` (mono uppercase label), `.uni-hairline`, `.uni-grid-bg` (64 px grid, `--uni-grid-line`), `.uni-tag` (tones `accent`, `success`) and `.uni-focus`. The focus ring is the accent everywhere (`--uni-focus-ring`). The dashboard uses these with no decorative animation.

## Components (`@uni/ui`)

Wordmark (sm/md/lg), Button (primary, secondary, ghost, danger; sm/md/lg; loading state), Panel and PanelHeader, Badge (tones), Skeleton, EmptyState, icons, and the product pieces `OptimizePanel` (mode picker, platform, optimize, result) and `OptimizationResult` (Optimized / Before-After tabs, activated skills, score, questions, engine label, Copy and Use). Focus is always visible (accent ring); motion respects `prefers-reduced-motion`.

## Website

`apps/web` is a technical product page: numbered sections with crosshair marks on the grid, a hero entrance, live HTML mocks of the real product UI instead of screenshots, saved real engine outputs labelled with the engine that made them, and real CC0 brand icons (SVG Logos, credited in the footer). The one piece of WebGL is the hero graph (`components/hero/`): three.js loads lazily on desktop with a fine pointer, after the first interaction or 3 s; phones, tablets, reduced motion and missing WebGL keep the static SVG of the same layout. No other animation library is used. The old "liquid type" moment was removed.

## Figma

Not used to produce files in Phase 1. The Figma connection was checked (Starter plan, capped MCP calls), but the design system was built and verified directly in code, so pushing a duplicate into Figma was skipped. It can be pushed later with the Figma `generate-library` flow if the team wants a Figma copy.
