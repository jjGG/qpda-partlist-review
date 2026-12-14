import { defineConfig } from 'vite'
import { resolve } from 'node:path'

// `npm run dev` serves the viewer at /qpdac/; `qpdac view` serves the export and the guides,
// which the dev server forwards.
const QPDA_VIEW = 'http://127.0.0.1:8102'

export default defineConfig({
  base: './',
  build: {
    outDir: 'dist',
    manifest: true,
    assetsInlineLimit: 0,
    rolldownOptions: {
      input: {
        qpdac: resolve(import.meta.dirname, 'qpdac/index.html')
      }
    }
  },
  server: {
    proxy: {
      '/qpdac/data': { target: QPDA_VIEW, rewrite: path => path.replace(/^\/qpdac/, '') },
      '/qpdac/docs': { target: QPDA_VIEW, rewrite: path => path.replace(/^\/qpdac/, '') }
    }
  }
})
