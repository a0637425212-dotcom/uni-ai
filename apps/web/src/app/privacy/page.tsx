import type { Metadata } from "next";
import { Footer } from "@/components/Footer";
import { Nav } from "@/components/Nav";
import { LINKS } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What the UNI.AI extension, API and dashboard read, store and delete.",
  alternates: { canonical: "/privacy/" },
};

const SECTIONS: [string, string[]][] = [
  [
    "Where UNI.AI runs",
    [
      "The v0.1.0 Community Preview runs on your own computer: the UNI API, the dashboard and the database (a SQLite file in the UNI.AI folder). There is no UNI.AI server, so the UNI.AI project receives none of your prompts, accounts or settings.",
      "This website is a static page: no cookies, no analytics, no forms.",
    ],
  ],
  [
    "The extension",
    [
      "Chrome permissions: storage, the side panel, and access to chatgpt.com and claude.ai plus the UNI API on your computer (localhost:8000).",
      "It reads the prompt box only when you click Optimize, and only after you agree on first use.",
      "It never reads your conversation, never presses Send and never asks for your ChatGPT or Claude password or cookies.",
      "Settings and local history are stored in Chrome on this device. Clear them from the side panel at any time.",
    ],
  ],
  [
    "The engine and AI providers",
    [
      "By default the local engine answers: rule-based, inside the UNI API on your computer. Your prompt leaves your computer only when you send it yourself to ChatGPT or Claude.",
      "If you add your own NVIDIA or Anthropic key, the prompt you choose to optimize is sent from your computer to that provider, under that provider's terms and privacy policy. Anthropic usage is billed to your account.",
      "Your key is stored in Windows Credential Manager and read only by the local UNI API: never by the extension, the dashboard pages or this website. Paid providers are never used as a fallback.",
    ],
  ],
  [
    "Your local account",
    [
      "The account exists only in the database on your computer: your email, a password hash (Argon2id), your settings and your paired devices. No email is sent.",
      "Each optimization records the platform, mode, skills used, score and timing, without the prompt text, if activity tracking is on. Prompt text is stored only if you turn on history sync.",
      "Export everything as JSON, or delete the account and all its data, from dashboard settings. Deleting the UNI.AI folder removes the rest.",
      "Billing for ChatGPT, Claude or other services is never read, changed or cancelled by UNI.",
    ],
  ],
];

export default function PrivacyPage() {
  return (
    <>
      <Nav repoUrl={LINKS.repo} downloadUrl={LINKS.download} />
      <main id="main" className="wrap prose-page max-w-[760px]">
        <h1 className="h1 !text-[clamp(44px,6vw,72px)]">Privacy at UNI.AI</h1>
        <p className="lead mt-6">
          This page describes the UNI.AI v0.1.0 Community Preview as it is built today. It will change as the software
          changes, and the date below changes with it.
        </p>
        {SECTIONS.map(([title, items]) => (
          <section key={title} className="mt-14 flex flex-col gap-4">
            <h2 className="h2 !text-[36px]">{title}</h2>
            <ul className="flex flex-col gap-3 text-[16px] text-fg-muted">
              {items.map((i) => (
                <li key={i} className="border-b border-border pb-3">
                  {i}
                </li>
              ))}
            </ul>
          </section>
        ))}
        <p className="uni-eyebrow mt-14">Last updated 27 November 2026</p>
      </main>
      <Footer />
    </>
  );
}
