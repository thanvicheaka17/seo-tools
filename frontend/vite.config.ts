import type { IncomingMessage } from "node:http";
import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

// The gateway sets this header when it wants the "Page not found" screen.
const skipForNotFound = (req: IncomingMessage) =>
  req.headers["x-not-found"] ? req.url : undefined;

export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: {
    tsconfigPaths: true,
  },
  server: {
    proxy: {
      "/preview/": {
        target: process.env.VITE_API_PROXY_TARGET ?? "http://localhost:9000",
        changeOrigin: false, // the API builds short URLs from the Host header
        bypass: skipForNotFound,
        rewrite: (path) =>
          path.startsWith("/preview/amp/")
            ? path.replace(/^\/preview\/amp/, "/amp/preview")
            : path.replace(/^\/preview/, "/clone/preview"),
      },
      "^/((clone|cloaking|amp|qr|users|auth|subscriptions|ip|stats)/.+|(ip|all|stats|shorten|plans|health)(\\?.*)?$)": {
        target: process.env.VITE_API_PROXY_TARGET ?? "http://localhost:9000",
        changeOrigin: false, // the API builds short URLs from the Host header
        bypass: skipForNotFound,
      },
    },
    allowedHosts: [
      'amended-illustrated-contacts-promotes.trycloudflare.com'
    ]
  },
});
