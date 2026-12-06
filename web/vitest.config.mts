import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Default environment stays "node": lib/api.ts detects the browser through `window`.
// Component tests opt into jsdom with a `// @vitest-environment jsdom` docblock.
export default defineConfig({
  resolve: {
    alias: { "@": fileURLToPath(new URL("./", import.meta.url)) },
  },
  test: {
    environment: "node",
    testTimeout: 15000,
    include: ["lib/**/*.test.ts", "components/**/*.test.tsx"],
    setupFiles: ["./test/setup.ts"],
  },
});
