import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      "/api/v1/knowledge": {
        target: "http://127.0.0.1:9000",
        changeOrigin: true
      },
      "/api/v1/procurement": {
        target: "http://127.0.0.1:9002",
        changeOrigin: true
      },
      "/api/v1/n8n": {
        target: "http://127.0.0.1:9002",
        changeOrigin: true
      },
      "/api/v1/finance": {
        target: "http://127.0.0.1:9003",
        changeOrigin: true
      },
      "/health": {
        target: "http://127.0.0.1:9000",
        changeOrigin: true
      }
    }
  }
});
