import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/auth": "http://localhost:8000",
      "/systems": "http://localhost:8000",
      "/admin": "http://localhost:8000",
      "/status": "http://localhost:8000"
    }
  }
});
