"use client";

import { useEffect } from "react";

/**
 * Section heads, and the block right after them, rise in once when they enter the viewport. Everything is visible
 * in the HTML; this only hides what is still below the fold, after hydration, and only when motion is allowed.
 * Renders nothing.
 */
export function Reveal() {
  useEffect(() => {
    if (!window.matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
    if (typeof IntersectionObserver !== "function") return;
    const items: HTMLElement[] = [];
    document.querySelectorAll<HTMLElement>(".sec .sec-head").forEach((head) => {
      head.dataset.reveal = "1";
      items.push(head);
      const next = head.nextElementSibling as HTMLElement | null;
      if (next) {
        next.dataset.reveal = "2";
        items.push(next);
      }
    });
    // what is already on screen (a reload halfway down, a #link) is shown at once, never hidden
    for (const el of items) if (el.getBoundingClientRect().top < window.innerHeight) el.dataset.in = "";
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          (e.target as HTMLElement).dataset.in = "";
          io.unobserve(e.target);
        }
      },
      { rootMargin: "0px 0px -12% 0px" },
    );
    items.forEach((el) => el.dataset.in === undefined && io.observe(el));
    document.documentElement.classList.add("reveal-on");
    return () => {
      io.disconnect();
      document.documentElement.classList.remove("reveal-on");
    };
  }, []);
  return null;
}
