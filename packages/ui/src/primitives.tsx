import { forwardRef, type ButtonHTMLAttributes, type HTMLAttributes, type ReactNode } from "react";
import { cn } from "./cn";

/* ------------------------------------------------------------------ */
/* Wordmark — typographic, no logo (spec §2).                          */
/* ------------------------------------------------------------------ */

export function Wordmark({ className, size = "md" }: { className?: string; size?: "sm" | "md" | "lg" }) {
  const sizes = { sm: "text-[15px]", md: "text-[18px]", lg: "text-[28px]" } as const;
  return (
    <span
      className={cn("inline-flex items-baseline font-sans font-semibold tracking-[-0.04em] text-fg select-none", sizes[size], className)}
      aria-label="UNI.AI"
    >
      UNI<span className="text-accent">.</span>AI
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Button                                                              */
/* ------------------------------------------------------------------ */

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leading?: ReactNode;
}

const variantClass: Record<ButtonVariant, string> = {
  primary:
    "bg-accent text-accent-fg hover:bg-accent-hover active:bg-accent-active shadow-[inset_0_1px_0_rgba(255,255,255,0.25)]",
  secondary:
    "bg-surface text-fg border border-border-strong hover:bg-surface-raised hover:border-fg-subtle",
  ghost: "text-fg-muted hover:text-fg hover:bg-surface",
  danger: "bg-transparent text-danger border border-danger/40 hover:bg-danger/10",
};
const sizeClass: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-[13px] gap-1.5",
  md: "h-10 px-4 text-[14px] gap-2",
  lg: "h-12 px-5 text-[15px] gap-2",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading, leading, className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center rounded-md font-medium whitespace-nowrap",
        "transition-[background-color,border-color,color,transform] duration-[var(--uni-dur-fast)] ease-out",
        "active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        "disabled:pointer-events-none disabled:opacity-50",
        variantClass[variant],
        sizeClass[size],
        className,
      )}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <Spinner /> : leading}
      {children}
    </button>
  );
});

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={cn("inline-block size-3.5 rounded-full border-2 border-current border-r-transparent animate-spin motion-reduce:animate-none", className)}
    />
  );
}

/* ------------------------------------------------------------------ */
/* Text helpers                                                        */
/* ------------------------------------------------------------------ */

/** Monospace technical label — section numbers, states, metrics. */
export function MonoLabel({ className, children, ...rest }: HTMLAttributes<HTMLSpanElement>) {
  return (
    <span className={cn("font-mono text-mono-label uppercase text-fg-subtle", className)} {...rest}>
      {children}
    </span>
  );
}

export function Kbd({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <kbd
      className={cn(
        "inline-flex h-5 min-w-5 items-center justify-center rounded-xs border border-border-strong px-1",
        "font-mono text-[11px] text-fg-muted",
        className,
      )}
    >
      {children}
    </kbd>
  );
}

/* ------------------------------------------------------------------ */
/* Badge & status                                                      */
/* ------------------------------------------------------------------ */

type Tone = "neutral" | "accent" | "success" | "info" | "warning" | "danger";
const toneClass: Record<Tone, string> = {
  neutral: "text-fg-muted border-border-strong",
  accent: "text-accent border-accent/30 bg-accent/5",
  success: "text-success border-success/30 bg-success/5",
  info: "text-info border-info/30 bg-info/5",
  warning: "text-warning border-warning/30 bg-warning/5",
  danger: "text-danger border-danger/30 bg-danger/5",
};

export function Badge({ tone = "neutral", className, children }: { tone?: Tone; className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-sm border px-2 font-mono text-[11px] uppercase tracking-[0.04em]",
        toneClass[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusDot({ tone = "neutral", pulse }: { tone?: Tone; pulse?: boolean }) {
  const color = {
    neutral: "bg-fg-subtle",
    accent: "bg-accent",
    success: "bg-success",
    info: "bg-info",
    warning: "bg-warning",
    danger: "bg-danger",
  }[tone];
  return (
    <span className="relative inline-flex size-2" aria-hidden>
      {pulse ? <span className={cn("absolute inset-0 rounded-full opacity-60 animate-ping motion-reduce:hidden", color)} /> : null}
      <span className={cn("relative inline-flex size-2 rounded-full", color)} />
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Surfaces                                                            */
/* ------------------------------------------------------------------ */

export function Panel({ className, children, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("rounded-md border border-border bg-bg-subtle", className)} {...rest}>
      {children}
    </div>
  );
}

export function PanelHeader({ title, meta, className }: { title: ReactNode; meta?: ReactNode; className?: string }) {
  return (
    <div className={cn("flex items-center justify-between gap-3 border-b border-border px-4 py-3", className)}>
      <div className="text-[13px] font-medium text-fg">{title}</div>
      {meta ? <div className="flex items-center gap-2">{meta}</div> : null}
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-md border border-dashed border-border-strong p-8">
      <MonoLabel>Empty</MonoLabel>
      <p className="text-[15px] font-medium text-fg">{title}</p>
      <p className="max-w-prose text-[14px] text-fg-muted">{body}</p>
      {action}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-sm bg-surface motion-reduce:animate-none", className)} aria-hidden />;
}
