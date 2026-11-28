"use client";

import { useQuery } from "@tanstack/react-query";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { cn, CompileIcon, ContextIcon, EngineIcon, McpIcon, SkillIcon, UsageIcon, Wordmark } from "@uni/ui";
import { authAction, uni, type Me } from "@/lib/api";

const NAV = [
  { href: "/", label: "Overview", icon: UsageIcon },
  { href: "/subscriptions", label: "Subscriptions", icon: CardIcon },
  { href: "/studio", label: "Prompt Studio", icon: EngineIcon },
  { href: "/history", label: "History", icon: ContextIcon },
  { href: "/skills", label: "Skills", icon: SkillIcon },
  { href: "/mcp", label: "MCP Hub", icon: McpIcon },
  { href: "/devices", label: "Devices", icon: CompileIcon },
  { href: "/settings", label: "Settings", icon: GearIcon },
];

function CardIcon({ size = 18, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className={className} aria-hidden>
      <rect x="3" y="5.5" width="18" height="13" rx="2" />
      <path d="M3 10h18M7 15h4" />
    </svg>
  );
}

function GearIcon({ size = 18, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className={className} aria-hidden>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
    </svg>
  );
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => uni<Me>("auth/me") });
}

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const me = useMe();

  useEffect(() => {
    try {
      setCollapsed(localStorage.getItem("uni.sidebar") === "collapsed");
    } catch {
      /* storage unavailable */
    }
  }, []);
  useEffect(() => setMobileOpen(false), [pathname]);

  const toggle = () => {
    setCollapsed((c) => {
      try {
        localStorage.setItem("uni.sidebar", c ? "open" : "collapsed");
      } catch {
        /* storage unavailable */
      }
      return !c;
    });
  };

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  const nav = (
    <nav aria-label="Dashboard" className="flex flex-col gap-0.5">
      {NAV.map(({ href, label, icon: Icon }) => (
        <a
          key={href}
          href={href}
          aria-current={isActive(href) ? "page" : undefined}
          title={collapsed ? label : undefined}
          className={cn(
            "flex h-9 items-center gap-3 rounded-[4px] px-2.5 text-[14px] transition-colors",
            isActive(href)
              ? "bg-surface text-fg shadow-[inset_2px_0_0_var(--uni-accent)]"
              : "text-fg-muted hover:bg-surface/60 hover:text-fg",
          )}
        >
          <Icon size={18} className={isActive(href) ? "text-accent" : undefined} />
          <span className={cn(collapsed && "lg:sr-only")}>{label}</span>
        </a>
      ))}
    </nav>
  );

  const account = (
    <div className={cn("flex flex-col gap-2 border-t border-border pt-4", collapsed && "lg:items-center")}>
      <span className={cn("truncate text-[13px] text-fg-muted", collapsed && "lg:sr-only")}>{me.data?.email ?? "…"}</span>
      <button
        className={cn("self-start text-[13px] text-fg-subtle hover:text-fg", collapsed && "lg:self-center")}
        onClick={async () => {
          await authAction("logout").catch(() => undefined);
          window.location.href = "/login";
        }}
      >
        Sign out
      </button>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      {/* desktop sidebar */}
      <aside
        className={cn(
          "sticky top-0 hidden h-screen shrink-0 flex-col justify-between border-r border-border bg-bg-subtle p-4 transition-[width] duration-200 lg:flex",
          collapsed ? "w-[68px]" : "w-[240px]",
        )}
      >
        <div className="flex flex-col gap-6">
          <div className={cn("flex h-9 items-center justify-between", collapsed && "justify-center")}>
            {collapsed ? <span className="font-semibold">U<span className="text-accent">.</span></span> : <Wordmark size="sm" />}
          </div>
          {nav}
        </div>
        <div className="flex flex-col gap-4">
          <button
            onClick={toggle}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!collapsed}
            className={cn("flex h-8 items-center gap-2 rounded-md px-2.5 text-[12px] text-fg-subtle hover:bg-surface hover:text-fg", collapsed && "justify-center")}
          >
            <span aria-hidden>{collapsed ? "»" : "«"}</span>
            <span className={cn(collapsed && "sr-only")}>Collapse</span>
          </button>
          {account}
        </div>
      </aside>

      {/* mobile top bar */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-bg/90 px-4 backdrop-blur lg:hidden">
          <Wordmark size="sm" />
          <button
            className="flex size-10 items-center justify-center rounded-md"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((o) => !o)}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden>
              {mobileOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 8h16M4 16h16" />}
            </svg>
          </button>
        </header>
        {mobileOpen ? (
          <div className="fixed inset-0 top-14 z-20 flex flex-col justify-between bg-bg p-4 lg:hidden">
            {nav}
            {account}
          </div>
        ) : null}
        <main className="mx-auto w-full max-w-[1120px] px-4 py-8 sm:px-8 lg:py-12 2xl:max-w-[1280px]">{children}</main>
      </div>
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: React.ReactNode; actions?: React.ReactNode }) {
  const pathname = usePathname();
  // Same eyebrow pattern as the website's sections: a mono index in the accent, a rule, the area name.
  const i = NAV.findIndex((n) => (n.href === "/" ? pathname === "/" : pathname.startsWith(n.href)));
  return (
    <div className="mb-8 flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="flex flex-col gap-2">
        <p className="uni-eyebrow flex items-center gap-3">
          {i >= 0 ? <span className="text-accent-soft">{String(i + 1).padStart(2, "0")}</span> : null}
          <span className="h-px w-8 bg-border-strong" aria-hidden />
          UNI.AI · Dashboard
        </p>
        <h1 className="uni-display text-[40px]">{title}</h1>
        {description ? <p className="max-w-prose text-[14px] text-fg-muted">{description}</p> : null}
      </div>
      {actions ? <div className="flex gap-2">{actions}</div> : null}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  const msg = error instanceof Error ? error.message : "Something went wrong.";
  return (
    <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 p-3 text-[13px] text-fg">
      {msg}
    </p>
  );
}
