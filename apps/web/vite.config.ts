import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The production policy (deploy/Caddyfile) also applies to `vite preview`, i.e. to the e2e tests.
// The image build copies apps/web only: no Caddyfile there, and no preview either.
const caddyfile = fileURLToPath(new URL("../../deploy/Caddyfile", import.meta.url));
const csp = existsSync(caddyfile)
  ? /Content-Security-Policy "([^"]+)"/.exec(readFileSync(caddyfile, "utf8"))?.[1]
  : undefined;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  preview: {
    proxy: { "/api": "http://127.0.0.1:8000" },
    headers: csp ? { "Content-Security-Policy": csp } : {},
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test-setup.ts"],
  },
});
