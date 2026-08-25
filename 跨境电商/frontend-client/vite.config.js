import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5176,
    headers: {
      'Cache-Control': 'no-store, no-cache, must-revalidate',
      'Pragma': 'no-cache'
    },
    proxy: {
      "/api/v1/knowledge": {
        target: "http://127.0.0.1:9000",
        changeOrigin: true
      },
      "/health": {
        target: "http://127.0.0.1:9000",
        changeOrigin: true
      }
    }
  }
});
