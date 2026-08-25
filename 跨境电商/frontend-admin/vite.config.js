import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
//  vite 开发代理配置
//
//  网关引入后的架构变化：
//  之前：前端 → vite proxy → 直连各后端 / 直连 n8n（Cookie 管理在 vite 层）
//  现在：前端 → vite proxy → 网关 (9004) → 各后端 / n8n（Cookie 管理在网关层）
//
//  vite proxy 只负责把请求透传给网关，不再做任何 Cookie 捕获/注入/HTML 改写。
//  所有 n8n 认证逻辑由网关层的 n8n_session.py 统一处理。
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export default defineConfig({
  plugins: [vue()],
  server: {
    host: "127.0.0.1",
    port: 5177,
    proxy: {
      // ── 网关路由（最高优先级）──
      // 所有 /gateway/* 请求 → 网关 Agent (9004)
      // 包含：n8n 状态检测、n8n iframe 代理、工作流操作、服务健康聚合
      "/gateway": {
        target: "http://127.0.0.1:9004",
        changeOrigin: true
      },

      // ── n8n REST API 代理（iframe 内 SPA 发的绝对路径请求）──
      // n8n 的 JS 代码用 /rest/... 调 API，在 iframe 里会发到 vite，需透传到 n8n
      "/rest": {
        target: "http://127.0.0.1:5678",
        changeOrigin: true
      },

      // ── 业务 API 直连（保留兼容，后续可全部切换到网关）──
      "/api/v1/knowledge": {
        target: "http://127.0.0.1:9000",
        changeOrigin: true,
        // SSE 流式响应：禁用缓冲
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes) => {
            // 删除 content-length 以便流式传输
            delete proxyRes.headers['content-length'];
          });
        }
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
      },
    }
  }
});
