import type { ApiError } from '@/api/client'
import type { ViewUpdate } from '@/api/types'

/**
 * How the client learns about match changes. Commands always go over HTTP POST;
 * a transport only *reads*. Swap implementations via ``VITE_SYNC_TRANSPORT``
 * (``auto`` | ``websocket`` | ``polling``) without touching stores or screens.
 */
export type TransportStatus = 'connecting' | 'online' | 'reconnecting' | 'offline'

export interface UpdateInfo {
  /** First update after the link dropped: apply as a snapshot (no animation replay). */
  resumed: boolean
}

export interface TransportHandlers {
  onUpdate(update: ViewUpdate, info: UpdateInfo): void
  onStatus(status: TransportStatus): void
  /** Credentials no longer valid (left the match, match gone). Do not retry. */
  onFatal(error: ApiError): void
}

export interface TransportContext {
  matchId: string
  /** Latest version the client already has (commands also advance it). */
  since(): number
  token(): string | null
}

export interface MatchTransport {
  readonly kind: string
  start(context: TransportContext, handlers: TransportHandlers): void
  stop(): void
}

/** Exponential backoff with "equal jitter": half fixed, half random. */
export function backoffDelay(
  attempt: number,
  { base = 500, max = 15_000, random = Math.random } = {},
): number {
  const ceiling = Math.min(max, base * 2 ** attempt)
  return Math.round(ceiling / 2 + random() * (ceiling / 2))
}
