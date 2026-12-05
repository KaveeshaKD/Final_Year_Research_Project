import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Built files are served by the FastAPI backend at http://localhost:8000/web/
export default defineConfig({
  base: "/web/",
  plugins: [react()],
  server: { port: 5173 },
});
