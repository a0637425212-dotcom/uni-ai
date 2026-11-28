import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

/** Open Graph image, rendered once at build time (static export). Fonts come from the local geist package. */
export const dynamic = "force-static";
export const alt = "UNI.AI · Same idea. Better prompt. Better result.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** The geist package lives in the workspace's node_modules (hoisted to the repo root by npm workspaces). */
const FONT_DIRS = ["node_modules/geist/dist/fonts", "../../node_modules/geist/dist/fonts"].map((d) => join(process.cwd(), d));
const font = (file: string) => {
  const dir = FONT_DIRS.find((d) => existsSync(join(d, file)));
  if (!dir) throw new Error(`Geist font not found: ${file}`);
  return readFile(join(dir, file));
};

export default async function OpengraphImage() {
  const [regular, semibold, mono] = await Promise.all([
    font("geist-sans/Geist-Regular.ttf"),
    font("geist-sans/Geist-SemiBold.ttf"),
    font("geist-mono/GeistMono-Regular.ttf"),
  ]);
  const line = "rgba(255,255,255,0.06)";
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "72px 80px",
          background: "#050505",
          backgroundImage: `linear-gradient(to right, ${line} 1px, transparent 1px), linear-gradient(to bottom, ${line} 1px, transparent 1px)`,
          backgroundSize: "64px 64px",
          color: "#f0f0f0",
          fontFamily: "Geist",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", fontSize: 34, fontWeight: 600, letterSpacing: "-0.04em" }}>
            UNI<span style={{ color: "#ff801f" }}>.</span>AI
          </div>
          <div style={{ display: "flex", fontFamily: "Geist Mono", fontSize: 20, color: "#7a7a7a", letterSpacing: "0.06em" }}>
            V1 · DEVELOPER PREVIEW
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
          <div style={{ display: "flex", flexDirection: "column", fontSize: 92, lineHeight: 1, letterSpacing: "-0.045em", fontWeight: 600 }}>
            <span>Same idea.</span>
            <span>Better prompt.</span>
            <span style={{ color: "#ff801f" }}>Better result.</span>
          </div>
          <div style={{ display: "flex", fontSize: 30, color: "#a1a1a1", letterSpacing: "-0.01em" }}>
            The independent intelligence layer that makes your favorite AI work better.
          </div>
        </div>
        <div style={{ display: "flex", gap: 28, fontFamily: "Geist Mono", fontSize: 19, color: "#7a7a7a" }}>
          <span>INTENTION</span>
          <span style={{ color: "#ff801f" }}>→</span>
          <span>ENGINE</span>
          <span style={{ color: "#ff801f" }}>→</span>
          <span>EXPERTISE</span>
          <span style={{ color: "#ff801f" }}>→</span>
          <span>YOUR AI</span>
        </div>
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Geist", data: regular, weight: 400, style: "normal" },
        { name: "Geist", data: semibold, weight: 600, style: "normal" },
        { name: "Geist Mono", data: mono, weight: 400, style: "normal" },
      ],
    },
  );
}
