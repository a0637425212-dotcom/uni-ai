import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

export const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://uni-ai.site";
/**
 * UNI.AI v0.1.0 is a Community Preview that runs on the visitor's own computer: there is no hosted account to
 * sign in to and no Chrome Web Store listing. The site's calls to action point at the public repository instead.
 * Set NEXT_PUBLIC_REPO_URL at build time if the repository moves.
 */
export const REPO_URL = (process.env.NEXT_PUBLIC_REPO_URL ?? "https://github.com/a0637425212-dotcom/uni-ai").replace(/\/$/, "");
export const VERSION = "0.1.0";
export const LINKS = {
  repo: REPO_URL,
  // A pre-release is never "latest" on GitHub, so link the version itself.
  download: `${REPO_URL}/releases/tag/v${VERSION}`,
  install: `${REPO_URL}/blob/main/docs/install.md`,
  troubleshooting: `${REPO_URL}/blob/main/docs/troubleshooting.md`,
};

export interface SkillInfo {
  id: string;
  name: string;
  category: string;
  description: string;
  keywords: string[];
}

const CATEGORY_LABEL: Record<string, string> = {
  core: "Core",
  data: "Data",
  marketing: "Marketing",
  business: "Business",
  development: "Development",
  creative: "Creative",
  research: "Research",
};

/** The four domains the website presents, built from the real skill categories. */
export const DOMAINS: { id: string; name: string; categories: string[]; line: string }[] = [
  { id: "data", name: "Data & AI", categories: ["data"], line: "DAX measures, Power BI semantic models and SQL, without invented table or column names." },
  { id: "creative", name: "Creative", categories: ["creative"], line: "Image, video, motion and voice prompts written for the tool that will render them." },
  { id: "development", name: "Development", categories: ["development"], line: "Builds, debugging and architecture, asking for complete, runnable code." },
  { id: "business", name: "Business", categories: ["business", "marketing", "research"], line: "Copy, ads, brand, audiences and research, with no invented claims or figures." },
];

/**
 * Reads the real skill registry (repo /skills) at build time, so the page can
 * never claim a skill count or name that doesn't exist.
 */
export function loadSkills(): SkillInfo[] {
  const root = resolve(process.cwd(), "../../skills");
  const out: SkillInfo[] = [];
  for (const cat of readdirSync(root)) {
    const dir = join(root, cat);
    if (!statSync(dir).isDirectory()) continue;
    for (const slug of readdirSync(dir)) {
      const file = join(dir, slug, "SKILL.md");
      let text: string;
      try {
        text = readFileSync(file, "utf8");
      } catch {
        continue;
      }
      const field = (k: string) => text.match(new RegExp(`^${k}:\\s*(.+)$`, "m"))?.[1]?.trim().replace(/^["']|["']$/g, "") ?? "";
      const kw = text.match(/^\s+keywords:\s*\[(.*)\]\s*$/m)?.[1] ?? "";
      out.push({
        id: field("id"),
        name: field("name"),
        category: field("category") || cat,
        description: field("description"),
        keywords: kw.split(",").map((k) => k.trim()).filter(Boolean),
      });
    }
  }
  return out.sort((a, b) => a.name.localeCompare(b.name));
}

export function groupSkills(skills: SkillInfo[]) {
  const order = Object.keys(CATEGORY_LABEL);
  const groups = new Map<string, SkillInfo[]>();
  for (const s of skills) groups.set(s.category, [...(groups.get(s.category) ?? []), s]);
  return [...groups.entries()]
    .sort(([a], [b]) => order.indexOf(a) - order.indexOf(b))
    .map(([category, items]) => ({ category, label: CATEGORY_LABEL[category] ?? category, items }));
}
