import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const frontendHost = '127.0.0.1'
const frontendPort = 5173
const backendHTTP = 'http://127.0.0.1:8080'
const backendWS = 'ws://127.0.0.1:8080'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: frontendHost,
    port: frontendPort,
    strictPort: true,
    proxy: {
      '/api': backendHTTP,
      '/ws': {
        target: backendWS,
        ws: true,
      },
    },
  },
})
