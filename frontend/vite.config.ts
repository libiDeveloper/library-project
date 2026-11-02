import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// ב-dev כל בקשה ל-/api/... מופנית לשרת ה-FastAPI (proxy), כך שאין בעיות CORS.
// ב-build השרת של FastAPI מגיש את frontend/dist ואת ה-API מאותו מקור.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // אם הפורט תפוס — נכשלים בבירור במקום לעבור בשקט לפורט אחר
    strictPort: true,
    proxy: {
      '/api': process.env.API_TARGET ?? 'http://127.0.0.1:8000',
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
