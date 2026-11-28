import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/**
 * Each build asks only for the API it can talk to. A store build (VITE_UNI_API_TARGET=production) drops the
 * localhost permission; every other build (development and the local Community Preview) drops the hosted API's,
 * since no hosted UNI API exists yet. The manifest copied from public/ lists both and is rewritten here.
 */
function productionManifest(): Plugin {
  let outDir = resolve(import.meta.dirname, "dist");
  return {
    name: "uni-production-manifest",
    apply: "build",
    configResolved(config) {
      outDir = resolve(config.root, config.build.outDir);
    },
    closeBundle() {
      const hosted = process.env.VITE_UNI_API_TARGET === "production";
      const drop = hosted ? /^https?:\/\/(localhost|127\.0\.0\.1)/ : /^https:\/\/api\.uni-ai\.site\//;
      const file = resolve(outDir, "manifest.json");
      const manifest = JSON.parse(readFileSync(file, "utf8")) as { host_permissions?: string[] };
      manifest.host_permissions = (manifest.host_permissions ?? []).filter((h) => !drop.test(h));
      writeFileSync(file, `${JSON.stringify(manifest, null, 2)}\n`);
    },
  };
}

/**
 * Build 1 of 2: extension pages (side panel, popup) and the background service
 * worker (ES module). The content script is built separately as a classic IIFE
 * (vite.content.config.ts) because content scripts can't be ES modules.
 */
export default defineConfig({
  plugins: [react(), tailwindcss(), productionManifest()],
  publicDir: "public",
  build: {
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: true,
    rollupOptions: {
      input: {
        sidepanel: resolve(import.meta.dirname, "sidepanel.html"),
        popup: resolve(import.meta.dirname, "popup.html"),
        background: resolve(import.meta.dirname, "src/background/index.ts"),
      },
      output: {
        entryFileNames: (chunk) => (chunk.name === "background" ? "background.js" : "assets/[name]-[hash].js"),
      },
    },
  },
});
