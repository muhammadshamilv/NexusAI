import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // shared/taxonomy.json lives outside client/, and the website reads it.
    fs: { allow: ['..'] },
    // So the website also works on port 5173 on its own. Nginx (8080) does the same job.
    proxy: { '/api': 'http://localhost:8000' },
  },
})
