import type { SVGProps } from "react";

/**
 * UNI-specific concept icons. 24×24 grid, 1.5px stroke, round caps/joins —
 * matched to Lucide so they sit beside it without visual mismatch.
 * Elements with `data-anim` are hooks for meaningful animation (e.g. the
 * engine core pulses only while processing).
 */

type IconProps = SVGProps<SVGSVGElement> & { size?: number; title?: string };

function Base({ size = 20, title, children, ...rest }: IconProps & { children: React.ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      {...rest}
    >
      {title ? <title>{title}</title> : null}
      {children}
    </svg>
  );
}

/** UNI Engine: a core with four ports — input in, structured intelligence out. */
export function EngineIcon(props: IconProps) {
  return (
    <Base {...props}>
      <rect x="7" y="7" width="10" height="10" rx="2" />
      <rect data-anim="core" x="10" y="10" width="4" height="4" rx="1" fill="currentColor" stroke="none" />
      <path d="M12 2v5M12 17v5M2 12h5M17 12h5" />
    </Base>
  );
}

/** Skill activation: a node lighting up on a rail. */
export function SkillIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M3 12h4M17 12h4" />
      <circle cx="12" cy="12" r="5" />
      <path data-anim="spark" d="M12 9.5v5M9.5 12h5" />
    </Base>
  );
}

/** Prompt compilation: loose lines assembled into a structured block. */
export function CompileIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M3 6h5M3 10h3M3 14h6" />
      <path d="M10.5 10l2 2-2 2" />
      <rect x="14" y="4" width="7" height="16" rx="1.5" />
      <path d="M16.5 8h2M16.5 12h2M16.5 16h2" />
    </Base>
  );
}

/** Context processing: layered frames being read. */
export function ContextIcon(props: IconProps) {
  return (
    <Base {...props}>
      <rect x="4" y="4" width="12" height="12" rx="1.5" />
      <path d="M8 20h10.5A1.5 1.5 0 0 0 20 18.5V8" />
      <path d="M7.5 8.5h5M7.5 11.5h3" />
    </Base>
  );
}

/** MCP connection: two endpoints joined through a protocol bridge. */
export function McpIcon(props: IconProps) {
  return (
    <Base {...props}>
      <circle cx="5" cy="12" r="2.5" />
      <circle cx="19" cy="12" r="2.5" />
      <path d="M7.5 12h2.5M14 12h2.5" />
      <rect x="10" y="9" width="4" height="6" rx="1" />
    </Base>
  );
}

/** AI routing: one input fanning out to the right destination. */
export function RoutingIcon(props: IconProps) {
  return (
    <Base {...props}>
      <circle cx="4.5" cy="12" r="1.5" />
      <path d="M6 12h4c2 0 3-1.5 4-3.5S16 5 18 5h1.5" />
      <path d="M10 12h9.5" />
      <path d="M10 12c2 0 3 1.5 4 3.5s2 3.5 4 3.5h1.5" opacity="0.45" />
    </Base>
  );
}

/** Optimization: a rough line straightened into a precise one. */
export function OptimizeIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M3 9c2-3 4 3 6 0s4 3 6 0" opacity="0.45" />
      <path d="M3 16h12" />
      <path d="M18 13l3 3-3 3" />
    </Base>
  );
}

/** Usage monitoring: measured bars under a baseline. */
export function UsageIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M3 20h18" />
      <path d="M6 16v-4M10 16V8M14 16v-6M18 16V5" />
    </Base>
  );
}
