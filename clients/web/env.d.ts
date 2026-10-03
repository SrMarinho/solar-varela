/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API origin when it is not served behind the same origin (empty = same origin). */
  readonly VITE_API_BASE?: string
  /** Dev/preview proxy target for ``/api`` (default http://127.0.0.1:8000). */
  readonly VITE_API_PROXY?: string
  /** ``auto`` (WebSocket with polling fallback) | ``websocket`` | ``polling``. */
  readonly VITE_SYNC_TRANSPORT?: string
  /** Comma-separated extra dev hosts, e.g. ``.ngrok-free.app`` for a tunnel. */
  readonly VITE_ALLOWED_HOSTS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
