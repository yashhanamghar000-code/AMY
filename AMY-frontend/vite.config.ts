/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");

  // Dev server proxies API + WebSocket to the backend so the browser
  // talks to one origin. Override with VITE_API_PROXY_TARGET.
  const target = env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000";

  return {
    plugins: [react()],

    server: {
      host: "127.0.0.1",
      port: 5173,

      proxy: {
        "/api": {
          target,
          changeOrigin: true,
        },
        "/ws": {
          target: target.replace(/^http/, "ws"),
          ws: true,
        },
      },
    },

    test: {
      environment: "jsdom",
      include: ["src/**/*.test.{ts,tsx}"],
      setupFiles: ["src/tests/setup.ts"],
      restoreMocks: true,
    },
  };
});
