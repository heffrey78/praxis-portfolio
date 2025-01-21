import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  },
  define: {
    // Ensure process.env is available in client code
    'process.env.NODE_ENV': JSON.stringify(mode === 'test' ? 'test' : process.env.NODE_ENV),
    'process.env.VITE_ENABLE_MSW': JSON.stringify(process.env.VITE_ENABLE_MSW)
  },
  // Load environment files based on mode
  envDir: '.',
  mode: mode === 'test' ? 'test' : 'development'
}))
