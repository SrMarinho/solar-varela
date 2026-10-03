import type {
  MatchTransport,
  TransportContext,
  TransportHandlers,
  TransportStatus,
} from './transport'

/**
 * Runs ``primary`` and turns ``secondary`` on only while the primary is not online
 * (e.g. WebSocket blocked by a proxy, or reconnecting). Both feed the same handlers;
 * the store already ignores older versions, so overlap is harmless.
 */
export class FallbackTransport implements MatchTransport {
  readonly kind: string
  private primaryStatus: TransportStatus = 'offline'
  private secondaryStatus: TransportStatus = 'offline'
  private secondaryOn = false
  private graceTimer: ReturnType<typeof setTimeout> | null = null
  private context: TransportContext | null = null
  private handlers: TransportHandlers | null = null
  private status: TransportStatus = 'offline'

  constructor(
    private readonly primary: MatchTransport,
    private readonly secondary: MatchTransport,
    /** How long the primary may take to come online before the fallback kicks in. */
    private readonly graceMs = 3000,
  ) {
    this.kind = `${primary.kind}+${secondary.kind}`
  }

  start(context: TransportContext, handlers: TransportHandlers): void {
    this.stop()
    this.context = context
    this.handlers = handlers
    this.primary.start(context, {
      onUpdate: (update, info) => handlers.onUpdate(update, info),
      onFatal: (error) => this.fatal(error),
      onStatus: (status) => {
        this.primaryStatus = status
        if (status === 'online') this.stopSecondary()
        else if (status === 'reconnecting') this.startSecondary()
        this.publish()
      },
    })
    // Slow handshake (or a proxy that silently eats upgrades): poll in the meantime.
    this.graceTimer = setTimeout(() => {
      if (this.primaryStatus !== 'online') this.startSecondary()
    }, this.graceMs)
  }

  stop(): void {
    if (this.graceTimer) clearTimeout(this.graceTimer)
    this.graceTimer = null
    this.primary.stop()
    this.stopSecondary()
    this.primaryStatus = 'offline'
    this.publish()
  }

  private startSecondary(): void {
    if (this.secondaryOn || !this.context || !this.handlers) return
    const handlers = this.handlers
    this.secondaryOn = true
    this.secondary.start(this.context, {
      onUpdate: (update, info) => handlers.onUpdate(update, info),
      onFatal: (error) => this.fatal(error),
      onStatus: (status) => {
        this.secondaryStatus = status
        this.publish()
      },
    })
  }

  private stopSecondary(): void {
    if (!this.secondaryOn) return
    this.secondaryOn = false
    this.secondary.stop()
    this.secondaryStatus = 'offline'
  }

  private fatal(error: Parameters<TransportHandlers['onFatal']>[0]): void {
    const handlers = this.handlers
    this.stop()
    handlers?.onFatal(error)
  }

  private publish(): void {
    const statuses = [this.primaryStatus, this.secondaryOn ? this.secondaryStatus : 'offline']
    const status: TransportStatus = statuses.includes('online')
      ? 'online'
      : statuses.includes('reconnecting')
        ? 'reconnecting'
        : statuses.includes('connecting')
          ? 'connecting'
          : 'offline'
    if (status === this.status) return
    this.status = status
    this.handlers?.onStatus(status)
  }
}
