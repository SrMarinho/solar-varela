import { api, ApiError } from '@/api/client'

import type {
  MatchTransport,
  TransportContext,
  TransportHandlers,
  TransportStatus,
} from './transport'

export interface PollingOptions {
  intervalMs?: number
  maxBackoffMs?: number
  /** Failures before reporting ``reconnecting`` (one blip is not worth a banner). */
  toleratedFailures?: number
  fetchView?: typeof api.view
  isHidden?: () => boolean
}

/** ``GET /view?since=version`` every second; HTTP 204 = nothing new. Paused in hidden tabs. */
export class PollingTransport implements MatchTransport {
  readonly kind = 'polling'
  private timer: ReturnType<typeof setTimeout> | null = null
  private running = false
  private failures = 0
  private resumed = false
  private status: TransportStatus = 'offline'
  private context: TransportContext | null = null
  private handlers: TransportHandlers | null = null
  private readonly opts: Required<PollingOptions>

  constructor(options: PollingOptions = {}) {
    this.opts = {
      intervalMs: options.intervalMs ?? 1000,
      maxBackoffMs: options.maxBackoffMs ?? 8000,
      toleratedFailures: options.toleratedFailures ?? 1,
      fetchView: options.fetchView ?? api.view.bind(api),
      isHidden: options.isHidden ?? (() => typeof document !== 'undefined' && document.hidden),
    }
  }

  start(context: TransportContext, handlers: TransportHandlers): void {
    this.stop()
    this.context = context
    this.handlers = handlers
    this.running = true
    this.failures = 0
    this.setStatus('connecting')
    document.addEventListener('visibilitychange', this.onVisibility)
    void this.tick()
  }

  stop(): void {
    this.running = false
    if (this.timer) clearTimeout(this.timer)
    this.timer = null
    document.removeEventListener('visibilitychange', this.onVisibility)
    this.setStatus('offline')
  }

  private readonly onVisibility = () => {
    if (!this.running || this.opts.isHidden()) return
    if (this.timer) clearTimeout(this.timer)
    void this.tick()
  }

  private async tick(): Promise<void> {
    this.timer = null
    const context = this.context
    if (!this.running || !context) return
    if (this.opts.isHidden()) return // resumes on visibilitychange
    try {
      const update = await this.opts.fetchView(context.matchId, context.since())
      if (!this.running) return
      this.failures = 0
      this.setStatus('online')
      if (update) {
        this.handlers?.onUpdate(update, { resumed: this.resumed })
        this.resumed = false
      }
    } catch (error) {
      if (!this.running) return
      if (error instanceof ApiError && (error.isAuth || error.status === 404)) {
        this.running = false
        this.handlers?.onFatal(error)
        return
      }
      this.failures += 1
      if (this.failures > this.opts.toleratedFailures) {
        this.resumed = true
        this.setStatus('reconnecting')
      }
    }
    if (!this.running) return
    const delay =
      this.failures === 0
        ? this.opts.intervalMs
        : Math.min(this.opts.intervalMs * 2 ** this.failures, this.opts.maxBackoffMs)
    this.timer = setTimeout(() => void this.tick(), delay)
  }

  private setStatus(status: TransportStatus) {
    if (status === this.status) return
    this.status = status
    this.handlers?.onStatus(status)
  }
}
