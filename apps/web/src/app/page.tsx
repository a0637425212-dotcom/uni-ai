import { providers } from "@uni/integrations";
import { BeforeAfter } from "@/components/BeforeAfter";
import { ExtensionDemo } from "@/components/ExtensionDemo";
import { Footer } from "@/components/Footer";
import { HeroVisual } from "@/components/hero/HeroVisual";
import { Nav } from "@/components/Nav";
import { Reveal } from "@/components/Reveal";
import { SectionHead } from "@/components/SectionHead";
import { DOMAINS, LINKS, VERSION, loadSkills } from "@/lib/site";

/*
 * V1 product page. Sections in order: hero, platforms, demo, pipeline, domains, data, extension, modes,
 * security, final CTA + footer. Everything shown is built and real; anything planned says so.
 * Motion: hero entrance, the lazy WebGL scene, and section heads that rise in once (Reveal); everything else
 * answers the pointer or keyboard.
 */

const CHAT_TARGETS = [
  { id: "chatgpt", name: "ChatGPT", icon: "/icons/openai.svg", ink: true },
  { id: "claude", name: "Claude", icon: "/icons/claude.svg" },
  { id: "gemini", name: "Gemini", icon: "/icons/gemini.svg" },
  { id: "perplexity", name: "Perplexity", icon: "/icons/perplexity.svg" },
  { id: "grok", name: "Grok", icon: "/icons/grok.svg", ink: true },
  { id: "deepseek", name: "DeepSeek", icon: "/icons/deepseek.svg" },
  { id: "mistral", name: "Le Chat", icon: "/icons/mistral.svg" },
];
const MEDIA_TARGETS = [
  ["Nano Banana", "Image"],
  ["Kling", "Video"],
  ["Higgsfield", "Video"],
  ["ElevenLabs", "Voice"],
];

const ISSUES: [string, string, string][] = [
  ["entity_missing", "hard", "A name or DAX reference you wrote did not come back exactly."],
  ["constraint_changed", "hard", "A value you set (duration, ratio, count) was changed."],
  ["claim_invented", "hard", "A price, statistic or award you never gave was added."],
  ["value_suggested", "soft", "An expert value for something you left open. Shown to you."],
];

const MODES = [
  {
    name: "Quick",
    calls: "1 model call · 2 on a failed check",
    body: "One call to a fast model, deterministic validation, and a single repair call only when a hard check fails.",
    budget: "10 s limit",
  },
  {
    name: "Deep",
    calls: "2 or more model calls",
    body: "A stronger model writes, validation runs, then a different model reviews the draft and it is refined if needed.",
    budget: "30 s limit",
  },
  {
    name: "Auto",
    calls: "Default",
    body: "Deep for prompts the analysis rates as high complexity, Quick for everything else.",
    budget: "Picks for you",
  },
];

const SECURITY: [string, string][] = [
  ["UNI never presses Send", "Apply only writes into the prompt box. There is no code path that submits a message."],
  ["No AI account access", "UNI never asks for your ChatGPT or Claude password or session cookies."],
  ["Reads only on request", "The prompt box is read when you click Optimize, not your conversation."],
  ["Your key stays on your computer", "No key is needed. If you add your own, it lives in Windows Credential Manager, read only by the local API."],
  ["Local by default", "History is kept on your device. Account sync stays off until you turn it on."],
  ["Export or delete", "Download everything as JSON or delete your account and its data from the dashboard."],
];

export default function Home() {
  const skills = loadSkills();
  const inPage = new Set(
    providers.filter((p) => p.capabilities.promptOptimizationInPage.status === "supported").map((p) => p.id),
  );
  const core = skills.filter((s) => s.category === "core");

  return (
    <>
      <Nav repoUrl={LINKS.repo} downloadUrl={LINKS.download} />
      <main id="main">
        {/* ------------------------------------------------------------ 1 hero */}
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero-grid uni-grid-bg" aria-hidden />
          <div className="wrap hero-inner">
            <div className="hero-copy enter-seq">
              <p className="uni-eyebrow flex items-center gap-2">
                <span className="size-1.5 bg-accent" aria-hidden />
                v{VERSION} · Community Preview
              </p>
              <h1 id="hero-title" className="h1">
                <span>Same idea.</span> <span>Better prompt.</span> <em>Better result.</em>
              </h1>
              <p className="lead">The independent intelligence layer that makes your favorite AI work better.</p>
              <div className="flex flex-col gap-3 sm:flex-row">
                <a href={LINKS.download} className="btn btn-primary">
                  Download Community Preview <span className="arrow" aria-hidden>→</span>
                </a>
                <a href={LINKS.repo} className="btn btn-secondary">
                  View on GitHub
                </a>
              </div>
              <p className="font-mono text-[12px] leading-[18px] text-fg-subtle">
                Free · runs on your computer · Windows · no key needed ·{" "}
                <a href="#install" className="link whitespace-nowrap text-fg-muted">
                  Installation guide
                </a>
              </p>
            </div>
            <div className="hero-visual enter-one">
              <HeroVisual />
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ 2 platforms */}
        <section id="platforms" className="sec" aria-labelledby="platforms-title">
          <div className="wrap">
            <SectionHead
              index="01"
              eyebrow="Supported AI platforms"
              id="platforms-title"
              title="Written for the AI you already use"
              lead="Pick the AI you will send it to. Where the vendor documents how it reads prompts, the upgrade follows those docs; where it doesn't, UNI assumes nothing."
            />
            <ul className="plat-grid">
              {CHAT_TARGETS.map((t) => (
                <li key={t.id} className="plat">
                  <img src={t.icon} alt="" width={28} height={28} className={t.ink ? "ic-ink" : undefined} loading="lazy" />
                  <span className="text-[16px] text-fg">{t.name}</span>
                  <span className="uni-tag" data-tone={inPage.has(t.id) ? "success" : undefined}>
                    {inPage.has(t.id) ? "Extension + Studio" : "Studio"}
                  </span>
                </li>
              ))}
              {MEDIA_TARGETS.map(([name, kind]) => (
                <li key={name} className="plat">
                  <span className="plat-mono" aria-hidden>
                    {kind}
                  </span>
                  <span className="text-[16px] text-fg">{name}</span>
                  <span className="uni-tag">Studio</span>
                </li>
              ))}
              <li className="plat">
                <span className="plat-mono" aria-hidden>
                  Any
                </span>
                <span className="text-[16px] text-fg">Any other AI</span>
                <span className="uni-tag">Generic · no claims</span>
              </li>
            </ul>
            <p className="note">
              <span className="uni-tag" data-tone="success">Extension + Studio</span> the in-page UNI button works on chatgpt.com
              and claude.ai. <span className="uni-tag">Studio</span> pick the target in the dashboard&apos;s Prompt Studio and copy
              the result. Product names and logos belong to their owners; UNI.AI is independent and not affiliated with them.
            </p>
          </div>
        </section>

        {/* ------------------------------------------------------------ 3 demo */}
        <section id="demo" className="sec sec-subtle" aria-labelledby="demo-title">
          <div className="wrap">
            <SectionHead
              index="02"
              eyebrow="Before / after"
              id="demo-title"
              title="Your words in. A request an expert would write, out."
              lead="Five real engine outputs, shown verbatim and labelled with the engine that produced them. This demo runs in your browser: nothing is sent anywhere."
            />
            <BeforeAfter />
          </div>
        </section>

        {/* ------------------------------------------------------------ 4 pipeline */}
        <section id="pipeline" className="sec" aria-labelledby="pipeline-title">
          <div className="wrap">
            <SectionHead
              index="03"
              eyebrow="Pipeline"
              id="pipeline-title"
              title="Six steps between your idea and Send"
              lead="Most of the work is rules, not guesses. The model writes; deterministic checks make sure it kept what you said."
            />
            <ol className="pipe">
              {[
                ["Intent", "Reads what you want handed back, the domain, your language and what's missing. Rule-based, no AI call."],
                ["Skills", `Routes the request to the few expert skills that match, out of ${skills.length}.`],
                ["Compile", "Writes the upgraded prompt for your target, keeping your idea and every detail you gave."],
                ["Validate", "Checks names, numbers, units, negations, language and DAX references against your words. No model call."],
                ["Repair or review", "Quick repairs once on a hard failure. Deep adds a review by a different model."],
                ["You decide", "Copy it, edit it or put it in the prompt box. A failed check is shown as failed, never as a success."],
              ].map(([t, b], i) => (
                <li key={t} className="pipe-step">
                  <span className="pipe-dot" aria-hidden />
                  <span className="font-mono text-[12px] text-accent-soft">{String(i + 1).padStart(2, "0")}</span>
                  <span className="text-[17px] font-medium text-fg">{t}</span>
                  <span className="text-[14px] leading-[22px] text-fg-muted">{b}</span>
                </li>
              ))}
            </ol>
            <div className="panel mt-12">
              <div className="panel-head">
                <span className="uni-eyebrow">Validation issue codes</span>
                <span className="font-mono text-[11px] text-fg-subtle">apps/api/app/engine/validation.py</span>
              </div>
              <ul>
                {ISSUES.map(([code, sev, text]) => (
                  <li key={code} className="issue">
                    <code className="font-mono text-[13px] text-fg">{code}</code>
                    <span className="uni-tag" data-tone={sev === "hard" ? "accent" : undefined}>
                      {sev}
                    </span>
                    <span className="text-[14px] text-fg-muted">{text}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ 5 domains */}
        <section id="domains" className="sec sec-subtle" aria-labelledby="domains-title">
          <div className="wrap">
            <SectionHead
              index="04"
              eyebrow="Professional expertise"
              id="domains-title"
              title={`${skills.length} expert skills across four domains`}
              lead="Each skill is a reviewed file with its own rules for when it applies. The router activates only the ones your request needs."
            />
            <div className="dom-grid">
              {DOMAINS.map((d, i) => {
                const items = skills.filter((s) => d.categories.includes(s.category));
                return (
                  <article key={d.id} className="dom">
                    <div className="flex items-baseline justify-between">
                      <span className="font-mono text-[12px] text-fg-subtle">D{i + 1}</span>
                      <span className="font-mono text-[12px] text-fg-subtle">{items.length} skills</span>
                    </div>
                    <h3 className="uni-display text-[34px]">{d.name}</h3>
                    <p className="text-[14px] leading-[22px] text-fg-muted">{d.line}</p>
                    <ul className="mt-auto flex flex-wrap gap-1.5 pt-4">
                      {items.map((s) => (
                        <li key={s.id} className="uni-tag">
                          {s.name}
                        </li>
                      ))}
                    </ul>
                  </article>
                );
              })}
            </div>
            <p className="note">
              <span className="uni-eyebrow mr-2">Core, used across domains</span>
              {core.map((s) => s.name).join(" · ")}
            </p>
          </div>
        </section>

        {/* ------------------------------------------------------------ 6 data */}
        <section id="data" className="sec" aria-labelledby="data-title">
          <div className="wrap">
            <SectionHead
              index="05"
              eyebrow="Power BI · DAX · SQL"
              id="data-title"
              title="Data requests, without a made-up schema"
              lead="A DAX measure or a SQL query is code. UNI keeps every table, column and measure name you wrote, and turns anything it doesn't know into a marked placeholder."
            />
            <div className="data-grid">
              <ul className="data-cases">
                {[
                  ["A measure with no model given", "“Write a DAX measure for monthly revenue growth.” The upgrade asks for placeholders listed after the code, and DIVIDE so a zero month returns blank."],
                  ["Time intelligence on your model", "'Date'[Date], Sales[Amount] and [Total Sales] must come back exactly. A changed reference is a hard issue, so Quick repairs it."],
                  ["A query you forgot to paste", "“Optimize this SQL query” with nothing pasted: UNI leaves [paste the query here] and asks you for it, instead of inventing one."],
                  ["Modeling only when you ask", "Star-schema advice is added when you ask how to shape a model, not to a measure in a model you already have."],
                ].map(([t, b], i) => (
                  <li key={t} className="data-case">
                    <span className="font-mono text-[12px] text-fg-subtle">{String(i + 1).padStart(2, "0")}</span>
                    <span className="flex flex-col gap-1">
                      <span className="text-[16px] font-medium text-fg">{t}</span>
                      <span className="text-[14px] leading-[22px] text-fg-muted">{b}</span>
                    </span>
                  </li>
                ))}
              </ul>
              <div className="panel code-panel" role="img" aria-label="Illustration: the validator compares the DAX references in your request with the upgraded prompt.">
                <div className="panel-head">
                  <span className="uni-eyebrow">Reference check</span>
                  <span className="uni-tag">Illustrative</span>
                </div>
                <pre className="font-mono text-[12.5px] leading-[22px] text-fg-muted">
                  <span className="text-fg-subtle">{"// in your request\n"}</span>
                  <span className="text-fg">{"'Date'[Date]   Sales[Amount]   [Total Sales]\n\n"}</span>
                  <span className="text-fg-subtle">{"// in the upgraded prompt\n"}</span>
                  <span className="text-fg">{"'Date'[Date]   Sales[Amount]   [Total Sales]\n\n"}</span>
                  <span className="text-fg-subtle">{"// result\n"}</span>
                  <span className="text-success">{"kept 3 of 3"}</span>
                  <span>{"  ·  a change → entity_missing (hard) → repair"}</span>
                </pre>
              </div>
            </div>
            <p className="note">
              UNI works on the text you write. It doesn&apos;t connect to Power BI or your database and doesn&apos;t run queries. No
              benchmark claims yet: the first small A/B runs (six data cases) showed no difference on requests that were already
              well specified.
            </p>
          </div>
        </section>

        {/* ------------------------------------------------------------ 7 extension */}
        <section id="extension" className="sec sec-subtle" aria-labelledby="extension-title">
          <div className="wrap">
            <SectionHead
              index="06"
              eyebrow="Chrome extension"
              id="extension-title"
              title="Works in the prompt box you already use"
              lead="A UNI button on chatgpt.com and claude.ai. Step through it below; it's a live mock with a real local-engine output."
            />
            <ExtensionDemo />
            <div id="install" className="install">
              <div className="flex flex-col gap-3">
                <span className="uni-eyebrow">Install · Community Preview v{VERSION}</span>
                <h3 className="uni-display text-[32px] sm:text-[40px]">Run UNI.AI on your computer</h3>
                <p className="max-w-[46ch] text-[15px] leading-[24px] text-fg-muted">
                  The API, the dashboard and your data stay on your machine. The local engine needs no key; you can add your
                  own NVIDIA or Anthropic key later. The extension loads in Chrome&apos;s developer mode: it isn&apos;t on the
                  Chrome Web Store.
                </p>
                <div className="flex flex-wrap gap-3 pt-2">
                  <a href={LINKS.download} className="btn btn-primary">
                    Download Community Preview <span className="arrow" aria-hidden>→</span>
                  </a>
                  <a href={LINKS.install} className="btn btn-secondary">
                    Installation guide
                  </a>
                </div>
              </div>
              <ol className="install-steps">
                {[
                  ["Install", "setup.bat · needs Node.js 20.19+ and uv"],
                  ["Start", "start.bat → dashboard on localhost:3001"],
                  ["Load the extension", "chrome://extensions → Developer mode → Load unpacked → extension"],
                  ["Pair and use it", "Devices → pairing code, then UNI on chatgpt.com or claude.ai"],
                ].map(([t, code], i) => (
                  <li key={t} className="install-step">
                    <span className="font-mono text-[12px] text-fg-subtle">{String(i + 1).padStart(2, "0")}</span>
                    <span className="flex min-w-0 flex-col gap-1.5">
                      <span className="text-[15px] font-medium text-fg">{t}</span>
                      <code className="code-chip">{code}</code>
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ 8 modes */}
        <section id="modes" className="sec" aria-labelledby="modes-title">
          <div className="wrap">
            <SectionHead
              index="07"
              eyebrow="Modes"
              id="modes-title"
              title="Quick, Deep or Auto"
              lead="Choose how much work goes into each upgrade. Every run reports the mode, the skills, the model and whether the checks passed."
            />
            <div className="mode-grid">
              {MODES.map((m) => (
                <article key={m.name} className="mode">
                  <div className="flex items-center justify-between">
                    <h3 className="uni-display text-[40px]">{m.name}</h3>
                    <span className="font-mono text-[12px] text-fg-subtle">{m.budget}</span>
                  </div>
                  <span className="font-mono text-[12px] text-accent-soft">{m.calls}</span>
                  <p className="text-[15px] leading-[24px] text-fg-muted">{m.body}</p>
                </article>
              ))}
            </div>
            <div className="local-strip">
              <span className="uni-tag">Local engine · no AI call</span>
              <p className="text-[14px] leading-[22px] text-fg-muted">
                When no AI provider is configured or it fails, a rule-based local engine answers instead, and the result is
                labelled that way. It is never presented as an AI result.
              </p>
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ 9 security */}
        <section id="security" className="sec sec-subtle" aria-labelledby="security-title">
          <div className="wrap">
            <SectionHead
              index="08"
              eyebrow="Security · privacy · control"
              id="security-title"
              title="You stay in control of every message"
              lead="UNI improves the prompt. What you send, and whether you send it, stays your decision."
            />
            <div className="sec-grid">
              <ul className="trust">
                {SECURITY.map(([t, b]) => (
                  <li key={t} className="trust-item">
                    <span className="text-[16px] font-medium text-fg">{t}</span>
                    <span className="text-[14px] leading-[22px] text-fg-muted">{b}</span>
                  </li>
                ))}
              </ul>
              <div className="panel">
                <div className="panel-head">
                  <span className="uni-eyebrow">Chrome permissions</span>
                  <span className="font-mono text-[11px] text-fg-subtle">manifest.json</span>
                </div>
                <dl className="perm">
                  {[
                    ["storage", "Your settings and local history"],
                    ["sidePanel", "The UNI side panel"],
                    ["chatgpt.com", "The UNI button on the prompt box"],
                    ["claude.ai", "The UNI button on the prompt box"],
                    ["UNI API", "Sending the prompt you chose to optimize"],
                  ].map(([k, v]) => (
                    <div key={k} className="perm-row">
                      <dt className="font-mono text-[13px] text-fg">{k}</dt>
                      <dd className="text-[13px] text-fg-muted">{v}</dd>
                    </div>
                  ))}
                </dl>
                <a href="/privacy/" className="link mt-2 self-start text-[14px] text-fg-muted">
                  Read the privacy details →
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ 10 final CTA */}
        <section className="final" aria-labelledby="final-title">
          <div className="final-grid uni-grid-bg" aria-hidden />
          <div className="wrap flex flex-col items-start gap-8">
            <span className="uni-eyebrow">UNI.AI · v{VERSION} Community Preview</span>
            <h2 id="final-title" className="final-title">
              Same idea. <em>Better prompt.</em>
            </h2>
            <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row">
              <a href={LINKS.download} className="btn btn-primary">
                Download Community Preview <span className="arrow" aria-hidden>→</span>
              </a>
              <a href={LINKS.install} className="btn btn-secondary">
                Installation guide
              </a>
            </div>
          </div>
        </section>
      </main>
      <Footer skills={skills.length} />
      <Reveal />
    </>
  );
}
