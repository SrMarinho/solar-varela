import type { components } from '@/api/schema'

import type { PosKey } from './positions'

type BoardOut = components['schemas']['BoardOut']

/**
 * Corridor distance from every tile to every room (steps needed to enter it), by a
 * multi-source BFS from the room's doors. Pawns are ignored: this only guides the player.
 */
export function roomDistances(board: BoardOut): Map<string, Map<PosKey, number>> {
  const walkable = new Set(board.tiles.map(([x, y]) => `${x},${y}`))
  const result = new Map<string, Map<PosKey, number>>()
  for (const room of Object.keys(board.rooms)) {
    const dist = new Map<PosKey, number>()
    const queue: [number, number][] = []
    for (const door of board.doors) {
      if (door.room !== room) continue
      const key = `${door.x},${door.y}`
      if (!dist.has(key)) {
        dist.set(key, 1)
        queue.push([door.x, door.y])
      }
    }
    for (let i = 0; i < queue.length; i++) {
      const [x, y] = queue[i]!
      const next = dist.get(`${x},${y}`)! + 1
      for (const [nx, ny] of [
        [x + 1, y],
        [x - 1, y],
        [x, y + 1],
        [x, y - 1],
      ] as const) {
        const key = `${nx},${ny}`
        if (!walkable.has(key) || dist.has(key)) continue
        dist.set(key, next)
        queue.push([nx, ny])
      }
    }
    result.set(room, dist)
  }
  return result
}
