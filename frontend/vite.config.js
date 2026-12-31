import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";

export default defineConfig(({ mode }) => {
  const { TRAFFIC_BACKEND } = loadEnv(mode, process.cwd(), "TRAFFIC_");
  const target = TRAFFIC_BACKEND || "http://127.0.0.1:8000";
  return {
    plugins: [react(), tailwind()],
    server: { host: "127.0.0.1", proxy: { "/api": { target, ws: true } } },
    test: { environment: "jsdom" }
  };
});
