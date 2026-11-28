import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

/** Marketing site: fully static, exported to `out/` (no server needed). */
const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  transpilePackages: ["@uni/ui", "@uni/design-tokens", "@uni/integrations"],
  poweredByHeader: false,
  turbopack: { root: repoRoot },
};

export default config;
