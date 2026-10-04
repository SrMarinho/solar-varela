import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, type api } from '@/api/client'
import type { ViewUpdate } from '@/api/types'

import { FallbackTransport } from '../fallbackTransport'
import { PollingTransport } from '../pollingTransport'
import {
  backoffDelay,
  type MatchTransport,
  type TransportContext,
  type TransportHandlers,
  type TransportStatus,
} from '../transport'
import { CLOSE, WebSocketTransport } from '../webSocketTransport'

function last<T>(items: T[]): T | undefined {
  return items[items.length - 1]
}

vi.mock('@/api/validation', () => ({ parseViewUpdate: (data: unknown) => data }))

function fakeUpdate(version: number): ViewUpdate {
  return { view: { version, match_id: 'm1' }, events: [] } as unknown as ViewUpdate
}

class FakeSocket {
  static instances: FakeSocket[] = []
  readyState = 0
  sent: unknown[] = []
  closedWith: number | null = null
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: ((e: { code: number }) => void) | null = null
  onerror: (() => void) | null = null

  constructor(readonly url: string) {
    FakeSocket.instances.push(this)
  }
  send(data: string) {
    this.sent.push(JSON.parse(data))
  }
  close(code: number) {
    this.closedWith = code
  }
  open() {
    this.readyState = 1
    this.onopen?.()
  }
  push(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
  drop(code: number) {
    this.readyState = 3
    this.onclose?.({ code })
  }
  static last(): FakeSocket {
    return last(FakeSocket.instances)!
  }
}

function recorder() {
  const updates: Array<{ version: number; resumed: boolean }> = []
  const statuses: TransportStatus[] = []
  const fatals: ApiError[] = []
  const handlers: TransportHandlers = {
    onUpdate: (u, info) => updates.push({ version: u.view.version, resumed: info.resumed }),
    onStatus: (s) => statuses.push(s),
    onFatal: (e) => fatals.push(e),
  }
  return { updates, statuses, fatals, handlers }
}

let version = 0
const context: TransportContext = { matchId: 'm1', since: () => version, token: () => 'tok' }

function socketTransport() {
  return new WebSocketTransport({
    url: (id) => `ws://test/${id}`,
    random: () => 1,
    socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket,
  })
}

beforeEach(() => {
  vi.useFakeTimers()
  FakeSocket.instances = []
  version = 0
  vi.stubGlobal('WebSocket', { OPEN: 1 })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('backoffDelay', () => {
  it('grows exponentially with jitter and caps', () => {
    expect(backoffDelay(0, { random: () => 0 })).toBe(250)
    expect(backoffDelay(0, { random: () => 1 })).toBe(500)
    expect(backoffDelay(3, { random: () => 1 })).toBe(4000)
    expect(backoffDelay(20, { random: () => 1 })).toBe(15_000)
  })
})

describe('WebSocketTransport', () => {
  it('authenticates in the first frame, never in the URL', () => {
    const t = socketTransport()
    const r = recorder()
    version = 7
    t.start(context, r.handlers)
    const socket = FakeSocket.last()
    expect(socket.url).not.toContain('tok')
    socket.open()
    expect(socket.sent[0]).toEqual({ type: 'auth', token: 'tok', since: 7 })
    socket.push({ type: 'update', data: fakeUpdate(8) })
    expect(r.updates).toEqual([{ version: 8, resumed: false }])
    expect(last(r.statuses)).toBe('online')
    t.stop()
  })

  it('reconnects with backoff and marks the next update as resumed', () => {
    const t = socketTransport()
    const r = recorder()
    t.start(context, r.handlers)
    FakeSocket.last().open()
    FakeSocket.last().push({ type: 'update', data: fakeUpdate(1) })
    FakeSocket.last().drop(1006)
    expect(last(r.statuses)).toBe('reconnecting')
    expect(FakeSocket.instances).toHaveLength(1)
    vi.advanceTimersByTime(500)
    expect(FakeSocket.instances).toHaveLength(2)
    FakeSocket.last().drop(1006) // second failure waits longer
    vi.advanceTimersByTime(999)
    expect(FakeSocket.instances).toHaveLength(2)
    vi.advanceTimersByTime(1)
    expect(FakeSocket.instances).toHaveLength(3)
    version = 1
    FakeSocket.last().open()
    expect(FakeSocket.last().sent[0]).toMatchObject({ since: 1 })
    FakeSocket.last().push({ type: 'update', data: fakeUpdate(5) })
    expect(last(r.updates)).toEqual({ version: 5, resumed: true })
    t.stop()
  })

  it('does not reconnect after the session is revoked', () => {
    const t = socketTransport()
    const r = recorder()
    t.start(context, r.handlers)
    FakeSocket.last().open()
    FakeSocket.last().drop(CLOSE.unauthorized)
    vi.advanceTimersByTime(60_000)
    expect(FakeSocket.instances).toHaveLength(1)
    expect(r.fatals).toHaveLength(1)
  })

  it('stays quiet when another tab replaced the connection', () => {
    const t = socketTransport()
    const r = recorder()
    t.start(context, r.handlers)
    FakeSocket.last().open()
    FakeSocket.last().drop(CLOSE.replaced)
    vi.advanceTimersByTime(60_000)
    expect(FakeSocket.instances).toHaveLength(1)
    expect(r.fatals).toHaveLength(0)
  })

  it('pings and drops a silent link', () => {
    const t = socketTransport()
    const r = recorder()
    t.start(context, r.handlers)
    const socket = FakeSocket.last()
    socket.open()
    vi.advanceTimersByTime(5000)
    expect(socket.sent).toContainEqual({ type: 'ping' })
    vi.advanceTimersByTime(10_000) // 15 s without any frame
    expect(socket.closedWith).toBe(4000)
    expect(last(r.statuses)).toBe('reconnecting')
    t.stop()
  })

  it('asks for a resync when a pong reveals a missed update', () => {
    const t = socketTransport()
    const r = recorder()
    version = 3
    t.start(context, r.handlers)
    const socket = FakeSocket.last()
    socket.open()
    socket.push({ type: 'pong', version: 4 })
    expect(socket.sent).toContainEqual({ type: 'resync', since: 3 })
    t.stop()
  })
})

describe('PollingTransport', () => {
  it('polls with since and reports fatal auth errors', async () => {
    const fetchView = vi
      .fn<typeof api.view>()
      .mockResolvedValueOnce(fakeUpdate(2))
      .mockResolvedValueOnce(null)
      .mockRejectedValueOnce(new ApiError(401, 'UNAUTHORIZED', 'x'))
    const t = new PollingTransport({ fetchView, isHidden: () => false })
    const r = recorder()
    t.start(context, r.handlers)
    await vi.advanceTimersByTimeAsync(0)
    expect(r.updates).toEqual([{ version: 2, resumed: false }])
    await vi.advanceTimersByTimeAsync(2000)
    expect(fetchView).toHaveBeenCalledTimes(3)
    expect(r.fatals).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(10_000)
    expect(fetchView).toHaveBeenCalledTimes(3)
  })

  it('backs off on network errors and reports reconnecting', async () => {
    const fetchView = vi.fn<typeof api.view>().mockRejectedValue(new ApiError(0, 'NETWORK', 'x'))
    const t = new PollingTransport({ fetchView, isHidden: () => false })
    const r = recorder()
    t.start(context, r.handlers)
    await vi.advanceTimersByTimeAsync(0)
    await vi.advanceTimersByTimeAsync(2000)
    expect(last(r.statuses)).toBe('reconnecting')
    t.stop()
  })
})

class StubTransport implements MatchTransport {
  handlers: TransportHandlers | null = null
  running = false
  constructor(readonly kind: string) {}
  start(_c: TransportContext, handlers: TransportHandlers) {
    this.handlers = handlers
    this.running = true
  }
  stop() {
    this.running = false
  }
}

describe('FallbackTransport', () => {
  it('polls only while the socket is not online', () => {
    const primary = new StubTransport('ws')
    const secondary = new StubTransport('poll')
    const t = new FallbackTransport(primary, secondary, 3000)
    const r = recorder()
    t.start(context, r.handlers)
    expect(secondary.running).toBe(false)
    vi.advanceTimersByTime(3000) // handshake too slow → fallback
    expect(secondary.running).toBe(true)
    primary.handlers!.onStatus('online')
    expect(secondary.running).toBe(false)
    expect(last(r.statuses)).toBe('online')
    primary.handlers!.onStatus('reconnecting')
    expect(secondary.running).toBe(true)
    secondary.handlers!.onStatus('online')
    expect(last(r.statuses)).toBe('online') // still in sync via polling
    t.stop()
    expect(primary.running).toBe(false)
    expect(secondary.running).toBe(false)
  })

  it('forwards updates from both and stops everything on fatal', () => {
    const primary = new StubTransport('ws')
    const secondary = new StubTransport('poll')
    const t = new FallbackTransport(primary, secondary, 0)
    const r = recorder()
    t.start(context, r.handlers)
    vi.advanceTimersByTime(0)
    secondary.handlers!.onUpdate(fakeUpdate(4), { resumed: false })
    primary.handlers!.onFatal(new ApiError(401, 'UNAUTHORIZED', 'x'))
    expect(r.updates).toHaveLength(1)
    expect(r.fatals).toHaveLength(1)
    expect(primary.running || secondary.running).toBe(false)
  })
})
