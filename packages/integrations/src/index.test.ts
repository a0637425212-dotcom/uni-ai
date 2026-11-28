import { describe, expect, it } from "vitest";
import { providers, supports } from "./index";

describe("capability registry", () => {
  it("never claims consumer billing sync", () => {
    for (const p of providers) {
      expect(p.capabilities.subscriptionBillingSync.status, p.id).not.toBe("supported");
    }
  });

  it("only claims in-page optimization for adapters that exist", () => {
    const inPage = providers.filter((p) => supports(p.id, "promptOptimizationInPage")).map((p) => p.id);
    expect(inPage.sort()).toEqual(["chatgpt", "claude"]);
  });

  it("has unique ids", () => {
    const ids = providers.map((p) => p.id);
    expect(new Set(ids).size).toBe(ids.length);
  });
});
