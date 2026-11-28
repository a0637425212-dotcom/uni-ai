import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ENGINE_BADGE, EXAMPLES } from "./examples";

const RUN = fileURLToPath(new URL("../../../../evaluations/results/ab-2026-11-27T09-05-00Z-live/run.json", import.meta.url));

interface Row {
  id: string;
  request: string;
  upgrade: { engine: string; model: string; optimized: string };
}

describe("website before/after examples", () => {
  it("covers the five required domains", () => {
    expect(EXAMPLES.map((e) => e.id)).toEqual(["dax", "sql", "image", "video", "react"]);
  });

  it("copies AI-engine examples verbatim from the live A/B run", () => {
    const rows = (JSON.parse(readFileSync(RUN, "utf8")) as { rows: Row[] }).rows;
    for (const ex of EXAMPLES.filter((e) => e.engine === "ai")) {
      const id = ex.source.match(/case (\S+)/)?.[1];
      const row = rows.find((r) => r.id === id);
      expect(row, `no A/B row for ${ex.id}`).toBeDefined();
      expect(row!.upgrade.engine).toBe("ai");
      expect(ex.request).toBe(row!.request);
      expect(ex.upgraded).toBe(row!.upgrade.optimized);
      expect(ex.engineLabel).toContain(row!.upgrade.model.replace("nvidia/", ""));
    }
  });

  it("labels every example with the engine that produced it", () => {
    for (const ex of EXAMPLES) {
      expect(ENGINE_BADGE[ex.engine]).toBeTruthy();
      if (ex.engine === "local") expect(ex.engineLabel).toMatch(/^Local engine · no AI call/);
      if (ex.engine === "ai") expect(ex.engineLabel).toMatch(/^AI engine · NVIDIA/);
      expect(ex.skills.length).toBeGreaterThan(0);
    }
  });
});
