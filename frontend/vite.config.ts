import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: {
    tsconfigPaths: true,
  },
  server: {
    proxy: {
      "/preview/": {
        target: process.env.VITE_API_PROXY_TARGET ?? "http://localhost:9000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/preview/, "/clone/preview"),
      },
      "^/((clone|cloaking|amp|qr|users|auth|subscriptions|ip)/.+|(ip|all|stats|shorten|plans|health)(\\?.*)?$)": {
        target: process.env.VITE_API_PROXY_TARGET ?? "http://localhost:9000",
        changeOrigin: true,
      },
    },
  },
});
