import { describe, expect, it } from 'vitest'
import { ZodError } from 'zod'

import { parseMatchReport } from '../validation'

const player = {
  player_id: 'a'.repeat(32),
  name: 'Bot · Íris',
  suspect_id: 'iris',
  bot: 'facil',
  bot_took_over: false,
  status: 'vencedor',
  winner: true,
  accusation: 'certa',
  turns: 4,
  avg_turn_seconds: 3.2,
  suggestions: 3,
  unrefuted: 0,
  cards_received: 3,
  cards_shown: 1,
  could_not_refute: 2,
  squares_walked: 17,
  dice_avg: 7.5,
  passages: 1,
  summoned: 0,
  timeouts: 0,
  hand: ['corda', 'biblioteca'],
}

const report = {
  winner_id: player.player_id,
  reason: 'accusation',
  envelope: { suspect_id: 'iris', weapon_id: 'abridor', room_id: 'galeria' },
  summary: {
    duration_seconds: 117.2,
    turns: 23,
    rounds: 3.8,
    avg_turn_seconds: 5.1,
    longest_turn_seconds: 7.5,
    longest_turn_player_id: player.player_id,
    suggestions: 18,
    unrefuted: 1,
    auto_reveals: 14,
    timeouts: 0,
    accusations_right: 1,
    accusations_wrong: 0,
  },
  players: [player],
  highlights: [{ key: 'investigador', title: 'Investigador', player_id: player.player_id, value: '3 palpites' }],
  public_cards: [],
  envelope_discovery: [{ card_id: 'iris', first_suggested_turn: 2, times_suggested: 4 }],
  most_suggested: { card_id: 'iris', count: 4 },
  most_visited_room: null,
  timeline: [{ turn: 0, seconds: 0, kind: 'start', player_id: null, text: 'A investigação começou.' }],
}

describe('parseMatchReport', () => {
  it('accepts a server report', () => {
    expect(parseMatchReport(report).summary.turns).toBe(23)
  })

  it('rejects a malformed report', () => {
    expect(() => parseMatchReport({ ...report, players: [{ ...player, bot: 'dificil' }] })).toThrow(ZodError)
    expect(() => parseMatchReport({ ...report, summary: undefined })).toThrow(ZodError)
  })
})
