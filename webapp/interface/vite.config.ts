import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En developpement (npm run dev), l'interface tourne sur le port 5173 et
// renvoie /api, /ws et /maillages vers le serveur Python (port 8770).
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 2000 },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8770",
      "/maillages": "http://127.0.0.1:8770",
      "/ws": { target: "ws://127.0.0.1:8770", ws: true },
    },
  },
});
