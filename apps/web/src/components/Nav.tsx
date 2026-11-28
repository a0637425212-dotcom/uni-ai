"use client";

import { useEffect, useRef, useState } from "react";

const LINKS = [
  { href: "/#demo", label: "Demo" },
  { href: "/#pipeline", label: "How it works" },
  { href: "/#domains", label: "Domains" },
  { href: "/#extension", label: "Extension" },
  { href: "/#security", label: "Security" },
];

export function Wordmark() {
  return (
    <span className="font-sans text-[17px] font-semibold tracking-[-0.045em] text-fg">
      UNI<span className="text-accent">.</span>AI
    </span>
  );
}

export function Nav({ repoUrl, downloadUrl }: { repoUrl: string; downloadUrl: string }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState<string | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);

  // the section in the middle band of the screen is marked in the desktop nav
  useEffect(() => {
    if (typeof IntersectionObserver !== "function") return;
    const ids = LINKS.map((l) => l.href.slice(2));
    const sections = ids.map((id) => document.getElementById(id)).filter((s): s is HTMLElement => !!s);
    if (!sections.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) setCurrent(e.target.id);
          else setCurrent((c) => (c === e.target.id ? null : c));
        }
      },
      { rootMargin: "-45% 0px -50% 0px" },
    );
    sections.forEach((s) => io.observe(s));
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!open) return;
    document.body.style.overflow = "hidden";
    const items = () => Array.from(menu.current?.querySelectorAll<HTMLElement>("a, button") ?? []);
    items()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        button.current?.focus();
        return;
      }
      if (e.key !== "Tab") return;
      // keep focus inside the menu and its toggle while it is open
      const list = [button.current!, ...items()];
      const i = list.indexOf(document.activeElement as HTMLElement);
      const next = e.shiftKey ? (i <= 0 ? list.length - 1 : i - 1) : i === list.length - 1 ? 0 : i + 1;
      e.preventDefault();
      list[next]?.focus();
    };
    const onWide = () => window.innerWidth >= 1024 && setOpen(false);
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", onWide);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", onWide);
    };
  }, [open]);

  return (
    <>
      <header className="nav">
        <a href="#main" className="skip">
          Skip to content
        </a>
        <div className="wrap flex h-16 items-center justify-between gap-6">
          <a href="/" className="flex min-h-11 items-center" aria-label="UNI.AI home">
            <Wordmark />
          </a>
          <nav aria-label="Main" className="hidden items-center gap-7 text-[14px] text-fg-muted lg:flex">
            {LINKS.map((l) => (
              <a
                key={l.href}
                href={l.href}
                className="link"
                aria-current={current === l.href.slice(2) ? "location" : undefined}
              >
                {l.label}
              </a>
            ))}
          </nav>
          <div className="hidden items-center gap-2 lg:flex">
            <a href={repoUrl} className="btn btn-ghost min-h-10 px-3 text-[14px]">
              View on GitHub
            </a>
            <a href={downloadUrl} className="btn btn-primary min-h-10 px-4 text-[14px]">
              Download Community Preview
            </a>
          </div>
          <button
            ref={button}
            type="button"
            className="flex size-11 items-center justify-center rounded-[4px] text-fg lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((o) => !o)}
          >
            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              aria-hidden
            >
              {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 9h16M4 15h16" />}
            </svg>
          </button>
        </div>
      </header>
      {open ? (
        <div id="mobile-menu" ref={menu} className="mobile-menu lg:hidden">
          <nav aria-label="Mobile" className="flex flex-col">
            {LINKS.map((l, i) => (
              <a key={l.href} href={l.href} onClick={() => setOpen(false)} className="mobile-link">
                <span className="font-mono text-[12px] text-fg-subtle">0{i + 1}</span>
                {l.label}
              </a>
            ))}
          </nav>
          <div className="mt-8 flex flex-col gap-3">
            <a href={downloadUrl} className="btn btn-primary w-full">
              Download Community Preview
            </a>
            <a href={repoUrl} className="btn btn-secondary w-full">
              View on GitHub
            </a>
          </div>
        </div>
      ) : null}
    </>
  );
}
