import { ApiError } from '@/api/client'
import { parseViewUpdate } from '@/api/validation'

import {
  backoffDelay,
  type MatchTransport,
  type TransportContext,
  type TransportHandlers,
  type TransportStatus,
} from './transport'

/** Close codes sent by the server (see backend ``api/routers/realtime.py``). */
export const CLOSE = {
  unauthorized: 4401,
  origin: 4403,
  notFound: 4404,
  authTimeout: 4408,
  replaced: 4409,
} as const

export interface WebSocketOptions {
  url?: (matchId: string) => string
  pingMs?: number
  /** No frame at all for this long → assume a dead link and reconnect. */
  watchdogMs?: number
  random?: () => number
  socketFactory?: (url: string) => WebSocket
}

export function defaultSocketUrl(matchId: string): string {
  const base = import.meta.env.VITE_API_BASE || window.location.origin
  const url = new URL(`/api/matches/${encodeURIComponent(matchId)}/ws`, base)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url.toString()
}

/**
 * Server push over WebSocket with automatic reconnection.
 *
 * - The token goes in the first frame (never in the URL → not in proxy/tunnel logs).
 * - Reconnects with exponential backoff + jitter (0.5 s → 15 s), immediately when the
 *   browser comes back online or the tab becomes visible; resumes with ``since``.
 * - Heartbeat ``ping`` every 5 s keeps proxies/tunnels (ngrok) from idling the link out.
 */
export class WebSocketTransport implements MatchTransport {
  readonly kind = 'websocket'
  private socket: WebSocket | null = null
  private context: TransportContext | null = null
  private handlers: TransportHandlers | null = null
  private running = false
  private attempt = 0
  private resumed = false
  private status: TransportStatus = 'offline'
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private pingTimer: ReturnType<typeof setInterval> | null = null
  private watchdogTimer: ReturnType<typeof setTimeout> | null = null
  private readonly opts: Required<WebSocketOptions>

  constructor(options: WebSocketOptions = {}) {
    this.opts = {
      url: options.url ?? defaultSocketUrl,
      pingMs: options.pingMs ?? 5000,
      watchdogMs: options.watchdogMs ?? 15_000,
      random: options.random ?? Math.random,
      socketFactory: options.socketFactory ?? ((url) => new WebSocket(url)),
    }
  }

  start(context: TransportContext, handlers: TransportHandlers): void {
    this.stop()
    this.context = context
    this.handlers = handlers
    this.running = true
    this.attempt = 0
    this.resumed = false
    window.addEventListener('online', this.reconnectNow)
    document.addEventListener('visibilitychange', this.onVisibility)
    this.setStatus('connecting')
    this.connect()
  }

  stop(): void {
    this.running = false
    window.removeEventListener('online', this.reconnectNow)
    document.removeEventListener('visibilitychange', this.onVisibility)
    this.clearTimers()
    this.dropSocket(1000, 'client stop')
    this.setStatus('offline')
  }

  private connect(): void {
    const context = this.context
    if (!this.running || !context) return
    let socket: WebSocket
    try {
      socket = this.opts.socketFactory(this.opts.url(context.matchId))
    } catch {
      this.scheduleReconnect()
      return
    }
    this.socket = socket
    socket.onopen = () => {
      if (socket !== this.socket) return
      const token = context.token()
      if (!token) {
        this.fatal(new ApiError(401, 'UNAUTHORIZED', 'Sessão expirada.'))
        return
      }
      socket.send(JSON.stringify({ type: 'auth', token, since: context.since() }))
      this.pingTimer = setInterval(() => this.send({ type: 'ping' }), this.opts.pingMs)
      this.armWatchdog()
    }
    socket.onmessage = (event: MessageEvent) => {
      if (socket !== this.socket) return
      this.armWatchdog()
      this.onFrame(event.data)
    }
    socket.onclose = (event: CloseEvent) => {
      if (socket !== this.socket) return
      this.onClosed(event.code)
    }
    // ``onerror`` is always followed by ``onclose``; reconnection is handled there.
    socket.onerror = () => undefined
  }

  private onFrame(raw: unknown): void {
    let message: { type?: string; data?: unknown; version?: number }
    try {
      message = JSON.parse(String(raw))
    } catch {
      return
    }
    if (message.type === 'update') {
      let update
      try {
        update = parseViewUpdate(message.data)
      } catch {
        return // malformed push: ignore, the next one (or a resync) recovers
      }
      this.attempt = 0
      this.setStatus('online')
      this.handlers?.onUpdate(update, { resumed: this.resumed })
      this.resumed = false
    } else if (message.type === 'pong' && this.context) {
      // The server pushed past what we hold (a lost frame): ask again from our version.
      if (typeof message.version === 'number' && message.version > this.context.since()) {
        this.send({ type: 'resync', since: this.context.since() })
      }
    }
  }

  private onClosed(code: number): void {
    this.clearTimers()
    this.socket = null
    if (!this.running) return
    if (code === CLOSE.unauthorized || code === CLOSE.notFound) {
      this.fatal(new ApiError(code === CLOSE.notFound ? 404 : 401, 'UNAUTHORIZED', 'Sessão encerrada.'))
      return
    }
    if (code === CLOSE.replaced) {
      // Another tab of this player took over the live link; stay quiet.
      this.running = false
      this.setStatus('offline')
      return
    }
    this.scheduleReconnect()
  }

  private scheduleReconnect(): void {
    if (!this.running || this.reconnectTimer) return
    this.resumed = true
    this.setStatus('reconnecting')
    const delay = backoffDelay(this.attempt, { random: this.opts.random })
    this.attempt += 1
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null
      this.connect()
    }, delay)
  }

  private readonly reconnectNow = () => {
    if (!this.running || this.socket) return
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer)
    this.reconnectTimer = null
    this.attempt = 0
    this.connect()
  }

  private readonly onVisibility = () => {
    if (!document.hidden) this.reconnectNow()
  }

  private armWatchdog(): void {
    if (this.watchdogTimer) clearTimeout(this.watchdogTimer)
    this.watchdogTimer = setTimeout(() => {
      // Silent dead link (sleep, NAT drop): force a fresh connection.
      const socket = this.socket
      this.dropSocket(4000, 'watchdog')
      if (socket) this.onClosed(4000)
    }, this.opts.watchdogMs)
  }

  private send(message: object): void {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message))
  }

  private dropSocket(code: number, reason: string): void {
    const socket = this.socket
    this.socket = null
    if (!socket) return
    socket.onopen = socket.onmessage = socket.onclose = socket.onerror = null
    try {
      socket.close(code, reason)
    } catch {
      // already closed
    }
  }

  private clearTimers(): void {
    if (this.pingTimer) clearInterval(this.pingTimer)
    if (this.watchdogTimer) clearTimeout(this.watchdogTimer)
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer)
    this.pingTimer = this.watchdogTimer = this.reconnectTimer = null
  }

  private fatal(error: ApiError): void {
    this.running = false
    this.clearTimers()
    this.dropSocket(1000, 'fatal')
    this.setStatus('offline')
    this.handlers?.onFatal(error)
  }

  private setStatus(status: TransportStatus) {
    if (status === this.status) return
    this.status = status
    this.handlers?.onStatus(status)
  }
}
