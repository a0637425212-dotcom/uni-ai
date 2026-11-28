import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: "packages",
          include: ["packages/**/*.test.ts", "packages/**/*.test.tsx"],
          environment: "node",
        },
      },
      {
        test: {
          name: "web",
          include: ["apps/web/src/**/*.test.ts"],
          environment: "node",
        },
      },
      {
        test: {
          name: "extension",
          include: ["apps/extension/src/**/*.test.ts", "apps/extension/src/**/*.test.tsx"],
          environment: "jsdom",
        },
      },
    ],
  },
});
