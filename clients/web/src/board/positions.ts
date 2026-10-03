import type { BoardPosition } from '@/api/types'

/** Compact position keys shared with the server: ``"x,y"`` for tiles, ``"@room"`` for rooms. */
export type PosKey = string

export function toKey(position: BoardPosition): PosKey {
  return position.kind === 'room' ? `@${position.room}` : `${position.x},${position.y}`
}

export function isRoomKey(key: PosKey): boolean {
  return key.startsWith('@')
}

export function roomOf(key: PosKey): string | null {
  return isRoomKey(key) ? key.slice(1) : null
}

export function tileOf(key: PosKey): [number, number] {
  const [x, y] = key.split(',').map(Number)
  return [x ?? 0, y ?? 0]
}
