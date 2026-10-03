import { fileURLToPath, URL } from 'node:url'

import { defineConfig, loadEnv, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

/**
 * Content-Security-Policy for production builds (dev needs inline HMR scripts).
 * `frame-ancestors` only works as an HTTP header: set it on the static host.
 */
function contentSecurityPolicy(apiOrigin: string): Plugin {
  // The WebSocket lives on the API origin too; 'self' does not cover ws(s):// everywhere.
  const socketOrigin = apiOrigin.replace(/^http/, 'ws')
  const connect = ["'self'", apiOrigin, socketOrigin].filter(Boolean).join(' ')
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data: blob:",
    `connect-src ${connect}`,
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
  ].join('; ')
  return {
    name: 'solar-varela-csp',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace(
        '<meta charset="UTF-8" />',
        `<meta charset="UTF-8" />\n    <meta http-equiv="Content-Security-Policy" content="${policy}" />`,
      )
    },
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const apiTarget = env.VITE_API_PROXY ?? 'http://127.0.0.1:8000'
  // `ws: true` forwards the realtime socket (/api/matches/{id}/ws) through the same proxy,
  // so one tunnel (e.g. `ngrok http 5173`) serves page, API and WebSocket.
  const apiProxy = { '/api': { target: apiTarget, changeOrigin: false, ws: true } }
  const allowedHosts = (env.VITE_ALLOWED_HOSTS ?? '')
    .split(',')
    .map((host) => host.trim())
    .filter(Boolean)
  return {
    plugins: [vue(), mode === 'development' ? vueDevTools() : null, contentSecurityPolicy(env.VITE_API_BASE ?? '')],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      port: 5173,
      strictPort: true,
      allowedHosts,
      proxy: apiProxy,
    },
    preview: {
      port: 4173,
      allowedHosts,
      proxy: apiProxy,
    },
    build: {
      target: 'es2022',
      chunkSizeWarningLimit: 900,
    },
  }
})
