import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // three.js is loaded on demand (see Viewport.tsx); its chunk is larger than the default warning size
  build: { chunkSizeWarningLimit: 900 },
  server: {
    port: 5173,
    // forward API calls to the Python API (make api-dev)
    proxy: { "/api": "http://localhost:8000" },
  },
});
