import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";

/**
 * 1) Inlines the small production stylesheet (~7 KB gzip) directly into index.html
 *    to eliminate the render-blocking CSS network round-trip (improves FCP & LCP).
 * 2) Injects a tiny route-aware modulepreload hint for public entry routes
 *    (/, /login, /reservar, /whatsapp-sim) so the active lazy route chunk and
 *    icons-vendor download in parallel during Round-Trip 1 (eliminates JS waterfall).
 */
function inlineCssAndPreloadRoutesPlugin(): Plugin {
  return {
    name: "inline-css-and-preload-routes",
    apply: "build",
    enforce: "post",
    generateBundle(_options, bundle) {
      const htmlAsset = bundle["index.html"];
      if (!htmlAsset || htmlAsset.type !== "asset" || typeof htmlAsset.source !== "string") {
        return;
      }
      let html = htmlAsset.source;
      const routeChunks: Record<string, string[]> = {};
      let iconsChunk = "";
      let appShellChunk = "";
      const namedChunks: Record<string, string> = {};

      for (const [fileName, chunk] of Object.entries(bundle)) {
        if (fileName.endsWith(".css") && chunk.type === "asset" && typeof chunk.source === "string") {
          const escaped = fileName.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
          const linkRe = new RegExp(
            `<link[^>]+rel=["']stylesheet["'][^>]+href=["']/?${escaped}["'][^>]*>`,
            "i"
          );
          if (linkRe.test(html)) {
            html = html.replace(linkRe, `<style>${chunk.source}</style>`);
            delete bundle[fileName];
          }
        } else if (chunk.type === "chunk") {
          namedChunks[chunk.name] = `/${fileName}`;
          if (chunk.name === "icons-vendor") iconsChunk = `/${fileName}`;
          else if (chunk.name === "AppShell") appShellChunk = `/${fileName}`;
        }
      }

      if (namedChunks.AuthPage) routeChunks["/login"] = [namedChunks.AuthPage];
      if (namedChunks.PublicBookingPage) routeChunks["/reservar"] = [namedChunks.PublicBookingPage];
      if (namedChunks.WhatsAppSimulatorPage)
        routeChunks["/whatsapp-sim"] = [namedChunks.WhatsAppSimulatorPage];
      if (namedChunks.AdminMetricsDashboardView)
        routeChunks["/admin/metricas"] = [appShellChunk, namedChunks.AdminMetricsDashboardView].filter(Boolean);
      if (namedChunks.ReceptionAgendaView) {
        const agendaChunks = [appShellChunk, namedChunks.ReceptionAgendaView].filter(Boolean);
        routeChunks["/recepcion/agenda"] = agendaChunks;
        routeChunks["/medico/agenda"] = agendaChunks;
      }

      if (Object.keys(routeChunks).length > 0) {
        const preloadScript = `<script>(function(){var p=location.pathname;var m=${JSON.stringify(
          routeChunks
        )};var list=m[p]||(p==="/"?m["/login"]:null);if(!list)return;var h=document.head;var add=function(u){if(!u)return;var l=document.createElement("link");l.rel="modulepreload";l.crossOrigin="";l.href=u;h.appendChild(l);};for(var i=0;i<list.length;i++)add(list[i]);add(${JSON.stringify(
          iconsChunk
        )});})();</script>`;
        html = html.replace("</head>", `${preloadScript}\n  </head>`);
      }

      htmlAsset.source = html;
    },
  };
}

export default defineConfig({
  plugins: [react(), inlineCssAndPreloadRoutesPlugin()],
  build: {
    target: "es2022",
    cssCodeSplit: true,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules")) {
            if (
              id.includes("/react/") ||
              id.includes("/react-dom/") ||
              id.includes("/react-router") ||
              id.includes("/scheduler/")
            ) {
              return "react-vendor";
            }
            if (id.includes("/lucide-react/")) {
              return "icons-vendor";
            }
          }
          return undefined;
        },
      },
    },
  },
  server: {
    port: 5173,
    host: true,
    watch: {
      usePolling: true,
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: false,
  },
});
