/**
 * Build for the public website (aamy.online): static files in dist-website/,
 * no backend needed. `npm run website:dev` / `npm run website:build`.
 * Sign-in links go to VITE_APP_URL (default https://app.aamy.online).
 */
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const here = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig({
  root: `${here}website`,
  envDir: here,
  publicDir: `${here}website/public`,
  server: { host: "127.0.0.1", port: 5174, fs: { allow: [here] } },
  build: { outDir: `${here}dist-website`, emptyOutDir: true },
});
