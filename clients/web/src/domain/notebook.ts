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
      // Cortina de fumaça: the trio is hidden, so whoever passes says nothing known.
      case 'SuggestionHidden':
        suggestion = null
        break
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
      // "Habilidades" mode: private answers to the abilities this player used.
      case 'CardDisclosed': {
        if (d.player_id !== myId) break
        const card = d.card_id as string
        const owner = d.from_player_id as string
        if (owner)
          for (const column of all) set(grid, card, column, column === owner ? 'tem' : 'nao_tem')
        else set(grid, card, ENVELOPE, 'nao_tem')
        break
      }
      case 'QueryAnswered': {
        if (d.player_id !== myId || !d.card_id) break
        const card = d.card_id as string
        const about = d.about_player_id as string
        // Boato na festa asks the whole table: "no" leaves only the envelope.
        if (!about) {
          if (!d.answer)
            for (const column of all)
              set(grid, card, column, column === ENVELOPE ? 'tem' : 'nao_tem')
        } else if (d.answer)
          for (const column of all) set(grid, card, column, column === about ? 'tem' : 'nao_tem')
        else if (grid[card]?.[about] !== 'tem') set(grid, card, about, 'nao_tem')
        break
      }
      case 'CardLocated': {
        if (d.player_id !== myId) break
        const card = d.card_id as string
        const holder = (d.holder_id as string) || ENVELOPE
        for (const column of all) set(grid, card, column, column === holder ? 'tem' : 'nao_tem')
        break
      }
      case 'RefutersKnown': {
        if (d.player_id !== myId || !suggestion) break
        const able = new Set(d.refuter_ids as string[])
        for (const player of others) {
          if (able.has(player)) continue
          for (const card of [suggestion.suspect, suggestion.weapon, suggestion.room])
            if (grid[card]?.[player] !== 'tem') set(grid, card, player, 'nao_tem')
        }
        break
      }
      case 'TheoryScored': {
        if (d.player_id !== myId || (d.hits !== 0 && d.hits !== 3)) break
        for (const key of ['suspect_id', 'weapon_id', 'room_id']) {
          const card = d[key] as string
          if (d.hits === 3)
            for (const column of all)
              set(grid, card, column, column === ENVELOPE ? 'tem' : 'nao_tem')
          else set(grid, card, ENVELOPE, 'nao_tem')
        }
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

/** "player holds at least one of cards": public knowledge from a card shown to someone else. */
export interface OneOf {
  player: string
  cards: string[]
}

/** Constraints from suggestions refuted in front of me but not to me (GDD 3.10). */
export function collectOneOfs(events: readonly EventView[], myId: string): OneOf[] {
  const result: OneOf[] = []
  let suggestion: string[] | null = null
  for (const event of events) {
    const d = event.data
    if (event.type === 'SuggestionHidden') {
      suggestion = null
    } else if (event.type === 'SuggestionMade') {
      suggestion = [d.suspect_id, d.weapon_id, d.room_id] as string[]
    } else if (event.type === 'CardShown' && suggestion) {
      const refuter = d.refuter_id as string
      if (d.suggester_id !== myId && refuter !== myId)
        result.push({ player: refuter, cards: suggestion })
    }
  }
  return result
}

export interface Resolved {
  grid: MarkGrid
  /** Constraints not yet narrowed down to a single card. */
  pending: OneOf[]
}

/**
 * Chains deductions until nothing changes. Only empty cells are filled, so the
 * player's own marks (already in ``base``) always win.
 * - a card held by someone is in no other hand nor in the envelope;
 * - a card nobody holds is in the envelope;
 * - the only envelope candidate left in a group is in the envelope;
 * - "one of {A,B,C}" with a single possible card left resolves to that card;
 * - a player whose known cards fill the hand holds nothing else.
 */
export function resolveNotebook(
  base: MarkGrid,
  oneOfs: readonly OneOf[],
  columns: readonly string[],
  groups: readonly (readonly string[])[],
  handSizes: Readonly<Record<string, number>> = {},
): Resolved {
  const grid: MarkGrid = {}
  for (const [card, row] of Object.entries(base)) grid[card] = { ...row }
  const cards = groups.flat()
  const get = (card: string, column: string): Mark => grid[card]?.[column] ?? 'vazio'
  let changed = true
  const fill = (card: string, column: string, mark: Mark) => {
    if (get(card, column) !== 'vazio') return
    set(grid, card, column, mark)
    changed = true
  }

  let pending: OneOf[] = [...oneOfs]
  for (let pass = 0; changed && pass < 20; pass++) {
    changed = false
    for (const card of cards) {
      const holder = columns.find((c) => get(card, c) === 'tem')
      if (holder) {
        for (const column of [...columns, ENVELOPE])
          if (column !== holder) fill(card, column, 'nao_tem')
      } else if (columns.every((c) => get(card, c) === 'nao_tem')) {
        fill(card, ENVELOPE, 'tem')
      }
      if (get(card, ENVELOPE) === 'tem') for (const column of columns) fill(card, column, 'nao_tem')
    }
    for (const group of groups) {
      const open = group.filter((card) => get(card, ENVELOPE) !== 'nao_tem')
      if (open.length === 1) fill(open[0]!, ENVELOPE, 'tem')
    }
    pending = pending.filter((constraint) => {
      if (constraint.cards.some((card) => get(card, constraint.player) === 'tem')) return false
      const possible = constraint.cards.filter((card) => get(card, constraint.player) !== 'nao_tem')
      if (possible.length === 1) {
        fill(possible[0]!, constraint.player, 'tem')
        return false
      }
      return true
    })
    for (const column of columns) {
      const size = handSizes[column]
      if (!size) continue
      const held = cards.filter((card) => get(card, column) === 'tem').length
      if (held >= size) for (const card of cards) fill(card, column, 'nao_tem')
    }
  }
  return { grid, pending }
}
