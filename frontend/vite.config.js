import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on :5173. The React app calls the FastAPI backend directly
// (VITE_API_BASE, default http://localhost:8000/api/v1). CORS is open in dev.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, open: true },
});
