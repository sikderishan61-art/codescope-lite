import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, path.resolve(import.meta.dirname, ".."), "VITE_");
  const backendUrl = env["VITE_BACKEND_URL"] ?? "http://localhost:8000";

  return {
    // Shared env file lives at the repo root so backend and frontend use one .env.
    envDir: path.resolve(import.meta.dirname, ".."),
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
    server: {
      port: 5173,
      proxy: { "/api": { target: backendUrl, changeOrigin: true } },
    },
    test: {
      globals: true,
      environment: "jsdom",
      setupFiles: ["./src/test/setup.ts"],
      css: false,
    },
  };
});
