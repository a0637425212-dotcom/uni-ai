/**
 * UNI.AI design tokens — single source of truth for TS consumers.
 * `tokens.css` mirrors these values as CSS custom properties; the
 * `tokens.test.ts` suite fails if the two drift apart.
 */

export const palette = {
  voidBlack: "#000000",
  /** The canvas: near-black, a step above pure black so hairlines and the grid read. */
  canvas: "#050505",
  nearWhite: "#f0f0f0",
  pureWhite: "#ffffff",
  orangeGlow: "#ff5900",
  primaryOrange: "#ff801f",
  secondaryOrange: "#ffa057",
  successGreen: "#22ff99",
  successGlow: "#11ff99",
  blueGlow: "#0075ff",
  blueActive: "#0081fd",
  interactiveBlue: "#3b9eff",
  warningYellow: "#ffc53d",
} as const;

/** Neutral ramp used for surfaces, borders and text (dark-first). */
export const neutral = {
  50: "#fafafa",
  100: "#f0f0f0",
  200: "#e2e2e2",
  300: "#c7c7c7",
  400: "#a1a1a1",
  500: "#7a7a7a",
  600: "#5c5c5c",
  700: "#3d3d3d",
  800: "#262626",
  850: "#1c1c1c",
  900: "#141414",
  950: "#0a0a0a",
} as const;

/** 8px base unit; the scale from the spec plus editorial extensions. */
export const spacing = [0, 1, 2, 4, 5, 6, 7, 8, 10, 12, 16, 20, 24, 30, 32, 40, 48, 64, 80, 96, 128, 160] as const;

export const radius = { none: 0, xs: 4, sm: 6, md: 8, lg: 12, full: 9999 } as const;

export const fontFamily = {
  display: '"Instrument Serif", "Iowan Old Style", Georgia, serif',
  sans: '"Geist", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif',
  mono: '"Geist Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace',
} as const;

/**
 * Type scale: [font-size px, line-height, letter-spacing px].
 * Display tracking runs from -0.96px to -2.8px as size increases.
 */
export const typeScale = {
  "display-2xl": [96, 0.95, -2.8],
  "display-xl": [76, 1.0, -2.4],
  "display-lg": [60, 1.04, -1.8],
  "display-md": [48, 1.08, -1.44],
  "display-sm": [36, 1.12, -0.96],
  "heading-lg": [28, 1.2, -0.56],
  "heading-md": [22, 1.27, -0.33],
  "heading-sm": [18, 1.33, -0.18],
  "body-lg": [18, 1.56, 0],
  body: [16, 1.5, 0],
  "body-sm": [14, 1.43, 0],
  caption: [13, 1.38, 0],
  "mono-label": [12, 1.33, 0.6],
} as const satisfies Record<string, readonly [number, number, number]>;

export const motion = {
  /** Spring presets shared by Motion for React and CSS fallbacks. */
  spring: {
    snappy: { type: "spring", stiffness: 520, damping: 38, mass: 0.8 },
    smooth: { type: "spring", stiffness: 260, damping: 30, mass: 1 },
    gentle: { type: "spring", stiffness: 140, damping: 24, mass: 1 },
  },
  duration: { instant: 0.08, fast: 0.16, base: 0.24, slow: 0.4, reveal: 0.7 },
  ease: {
    out: [0.16, 1, 0.3, 1],
    inOut: [0.65, 0, 0.35, 1],
  },
} as const;

/** Semantic colour roles, per theme. Keys map 1:1 to `--uni-*` variables. */
export const semantic = {
  dark: {
    bg: palette.canvas,
    "bg-subtle": neutral[950],
    surface: neutral[900],
    "surface-raised": neutral[850],
    border: "rgba(255,255,255,0.08)",
    "border-strong": "rgba(255,255,255,0.16)",
    fg: palette.nearWhite,
    "fg-muted": neutral[400],
    "fg-subtle": neutral[500],
    "fg-disabled": neutral[600],
    accent: palette.primaryOrange,
    "accent-glow": palette.orangeGlow,
    "accent-soft": palette.secondaryOrange,
    "accent-fg": palette.voidBlack,
    success: palette.successGreen,
    info: palette.interactiveBlue,
    "info-active": palette.blueActive,
    warning: palette.warningYellow,
    danger: "#ff4d4d",
  },
  light: {
    bg: palette.pureWhite,
    "bg-subtle": neutral[50],
    surface: neutral[100],
    "surface-raised": palette.pureWhite,
    border: "rgba(0,0,0,0.08)",
    "border-strong": "rgba(0,0,0,0.16)",
    fg: neutral[950],
    "fg-muted": neutral[600],
    "fg-subtle": neutral[500],
    "fg-disabled": neutral[300],
    accent: palette.orangeGlow,
    "accent-glow": palette.orangeGlow,
    "accent-soft": palette.primaryOrange,
    "accent-fg": palette.pureWhite,
    success: "#0f9d63",
    info: palette.blueGlow,
    "info-active": palette.blueActive,
    warning: "#b37a00",
    danger: "#d92d20",
  },
} as const;

export type SemanticToken = keyof (typeof semantic)["dark"];
