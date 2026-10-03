import { FallbackTransport } from './fallbackTransport'
import { PollingTransport } from './pollingTransport'
import type { MatchTransport } from './transport'
import { WebSocketTransport } from './webSocketTransport'

export type TransportKind = 'auto' | 'websocket' | 'polling'

export function transportKind(value = import.meta.env.VITE_SYNC_TRANSPORT): TransportKind {
  return value === 'websocket' || value === 'polling' ? value : 'auto'
}

/** The single place that knows which transport the app uses. */
export function createTransport(kind: TransportKind = transportKind()): MatchTransport {
  switch (kind) {
    case 'polling':
      return new PollingTransport()
    case 'websocket':
      return new WebSocketTransport()
    default:
      return new FallbackTransport(new WebSocketTransport(), new PollingTransport())
  }
}

export type { MatchTransport, TransportStatus } from './transport'
