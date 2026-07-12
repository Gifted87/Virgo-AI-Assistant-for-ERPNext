import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../ai_assistant/public',
    emptyOutDir: false,
    rollupOptions: {
      output: {
        format: 'iife',
        entryFileNames: 'js/virgo_app.js',
        assetFileNames: (assetInfo) => {
          if (assetInfo.name && assetInfo.name.endsWith('.css')) {
            return 'css/ai_assistant.css';
          }
          return '[name].[ext]';
        }
      }
    }
  },
  server: {
    port: 5173,
    host: '0.0.0.0'
  }
})
