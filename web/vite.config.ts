import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // `npm run dev` talks to a running `odpedit edit deck.odp --no-open`.
  server: { proxy: { "/api": "http://127.0.0.1:8790" } },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    testTimeout: 20_000,
  },
});
