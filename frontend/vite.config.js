import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import fs from "node:fs";
import path from "node:path";

function flaskTemplatePlugin() {
  return {
    name: "flask-template-sync",
    closeBundle() {
      const outDir = path.resolve(__dirname, "../static");
      const builtHtml = path.join(outDir, "index.html");
      const templateHtml = path.resolve(__dirname, "../templates/index.html");
      if (fs.existsSync(builtHtml)) {
        fs.mkdirSync(path.dirname(templateHtml), { recursive: true });
        fs.copyFileSync(builtHtml, templateHtml);
        fs.unlinkSync(builtHtml);
      }
    },
  };
}

export default defineConfig({
  base: "/static/",
  plugins: [react(), tailwindcss(), flaskTemplatePlugin()],
  build: {
    outDir: "../static",
    emptyOutDir: true,
    assetsDir: "assets",
  },
  server: {
    port: 5173,
    proxy: {
      "/process": "http://127.0.0.1:5000",
      "/export": "http://127.0.0.1:5000",
      "/media": "http://127.0.0.1:5000",
      "/apidocs": "http://127.0.0.1:5000",
      "/flasgger_static": "http://127.0.0.1:5000",
      "/apispec_1.json": "http://127.0.0.1:5000",
    },
  },
});
