import { LINKS, VERSION } from "@/lib/site";
import { Wordmark } from "./Nav";

/** Technical footer: links, what the site is made of, and the font and icon credits their licences ask for. */
export function Footer({ skills }: { skills?: number }) {
  const built = new Date().toISOString().slice(0, 10);
  return (
    <footer className="footer">
      <div className="wrap flex flex-col gap-12">
        <div className="grid gap-10 lg:grid-cols-12">
          <div className="flex flex-col gap-4 lg:col-span-4">
            <Wordmark />
            <p className="max-w-[34ch] text-[14px] leading-[22px] text-fg-muted">
              The independent intelligence layer that makes your favorite AI work better.
            </p>
          </div>
          <nav aria-label="Footer" className="grid grid-cols-2 gap-8 text-[14px] sm:grid-cols-3 lg:col-span-8">
            <div className="flex flex-col">
              <span className="uni-eyebrow pb-3">Product</span>
              <a href="/#demo" className="link self-start text-fg-muted">Demo</a>
              <a href="/#pipeline" className="link self-start text-fg-muted">How it works</a>
              <a href="/#modes" className="link self-start text-fg-muted">Modes</a>
              <a href="/#install" className="link self-start text-fg-muted">Install guide</a>
            </div>
            <div className="flex flex-col">
              <span className="uni-eyebrow pb-3">Project</span>
              <a href={LINKS.download} className="link self-start text-fg-muted">Download</a>
              <a href={LINKS.repo} className="link self-start text-fg-muted">GitHub</a>
              <a href={LINKS.install} className="link self-start text-fg-muted">Installation guide</a>
              <a href={LINKS.troubleshooting} className="link self-start text-fg-muted">Troubleshooting</a>
            </div>
            <div className="flex flex-col">
              <span className="uni-eyebrow pb-3">Trust</span>
              <a href="/#security" className="link self-start text-fg-muted">Security</a>
              <a href="/privacy/" className="link self-start text-fg-muted">Privacy</a>
            </div>
          </nav>
        </div>

        <dl className="tech">
          <div>
            <dt>Status</dt>
            <dd>v{VERSION} Community Preview · runs on your computer · not on the Chrome Web Store</dd>
          </div>
          <div>
            <dt>Engine</dt>
            <dd>Quick · Deep · Auto{skills ? ` · ${skills} skills` : ""} · labelled local fallback</dd>
          </div>
          <div>
            <dt>This site</dt>
            <dd>Static Next.js export · no cookies · no analytics · built {built}</dd>
          </div>
        </dl>

        <div className="flex flex-col gap-3 border-t border-border pt-6 text-[12px] leading-[19px] text-fg-subtle">
          <p>
            Fonts: Instrument Serif by Rodrigo Fuenzalida and Jordan Egstad; Geist and Geist Mono by Vercel. All three under
            the SIL Open Font License 1.1. Brand icons from SVG Logos by Gil Barbara (CC0 1.0). Hero scene drawn with three.js
            (MIT).
          </p>
          <p>
            ChatGPT, Claude, Gemini, Perplexity, Grok, DeepSeek, Le Chat, Nano Banana, Kling, Higgsfield, ElevenLabs, Power BI
            and Chrome are trademarks of their owners. UNI.AI is independent and not affiliated with or endorsed by them.
          </p>
          <p>© {new Date().getFullYear()} UNI.AI</p>
        </div>
      </div>
    </footer>
  );
}
