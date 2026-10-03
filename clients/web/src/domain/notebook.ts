import type { EventView, Mark } from '@/api/types'

export const ENVELOPE = 'envelope'

/** marks[cardId][column] where column is a player id or ``ENVELOPE``. */
export type MarkGrid = Record<string, Record<string, Mark>>

interface Suggestion {
  suspect: string
  weapon: string
  room: string
}

function set(grid: MarkGrid, card: string, column: string, mark: Mark) {
  grid[card] ??= {}
  grid[card][column] = mark
}

/**
 * Automatic marks (GDD 3.10), derived only from what this player legitimately saw.
 * Pure: recomputed from the visible event log, so it is idempotent across reloads.
 */
export function deriveAutoMarks(
  events: readonly EventView[],
  myId: string,
  columns: readonly string[],
  publicCards: readonly string[],
): MarkGrid {
  const grid: MarkGrid = {}
  const others = columns.filter((c) => c !== myId)
  const all = [...columns, ENVELOPE]

  for (const card of publicCards) for (const column of all) set(grid, card, column, 'nao_tem')

  let suggestion: Suggestion | null = null
  for (const event of events) {
    const d = event.data
    switch (event.type) {
      case 'HandDealt': {
        if (d.player_id !== myId) break
        for (const card of d.cards as string[]) {
          set(grid, card, myId, 'tem')
          for (const column of [...others, ENVELOPE]) set(grid, card, column, 'nao_tem')
        }
        break
      }
      case 'SuggestionMade':
        suggestion = {
          suspect: d.suspect_id as string,
          weapon: d.weapon_id as string,
          room: d.room_id as string,
        }
        break
      case 'PlayerCouldNotRefute': {
        if (!suggestion) break
        const player = d.player_id as string
        for (const card of [suggestion.suspect, suggestion.weapon, suggestion.room]) {
          if (grid[card]?.[player] !== 'tem') set(grid, card, player, 'nao_tem')
        }
        break
      }
      case 'CardRevealed': {
        if (d.suggester_id !== myId) break
        const card = d.card_id as string
        const refuter = d.refuter_id as string
        for (const column of all) set(grid, card, column, column === refuter ? 'tem' : 'nao_tem')
        break
      }
      case 'EnvelopeRevealed': {
        if (d.player_id !== myId) break
        for (const key of ['suspect_id', 'weapon_id', 'room_id']) {
          const card = d[key] as string
          for (const column of all) set(grid, card, column, column === ENVELOPE ? 'tem' : 'nao_tem')
        }
        break
      }
      default:
        break
    }
  }
  return grid
}
