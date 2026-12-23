
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  devtools: {
    // Enable DevTools only during development.
    apply: 'serve',
  },
  plugins: [
    react(),
    tailwindcss(),
  ],
})
