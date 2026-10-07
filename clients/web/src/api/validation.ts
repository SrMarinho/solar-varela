import { z } from 'zod'

import type { MatchReport, ViewUpdate } from './types'

/** Runtime guard for the polling payload: the UI trusts only well-formed data. */
const position = z.object({
  kind: z.enum(['tile', 'room']),
  x: z.number().int().nullable().optional(),
  y: z.number().int().nullable().optional(),
  room: z.string().nullable().optional(),
})

const affordances = z.object({
  can_roll: z.boolean(),
  can_use_passage: z.string().nullable(),
  can_stay: z.boolean(),
  reachable: z.array(z.object({ to: position, path: z.array(position) })).nullable(),
  can_suggest: z.boolean(),
  suggestion_room: z.string().nullable(),
  can_accuse: z.boolean(),
  can_cancel_accusation: z.boolean(),
  can_confirm_accusation: z.boolean(),
  can_end_turn: z.boolean(),
  must_show_card: z.object({ options: z.array(z.string()), deadline: z.number() }).nullable(),
  can_return_from_away: z.boolean(),
  can_hand_over_to_bot: z.boolean().optional(),
  can_pick_suspect: z.boolean(),
  can_set_ready: z.boolean(),
  can_update_settings: z.boolean(),
  can_start: z.boolean(),
  abilities: z
    .array(
      z.object({
        ability_id: z.string(),
        usable: z.boolean(),
        reason: z.string().nullable(),
        cost: z.number().int(),
        ready_in: z.number().int(),
        uses_left: z.number().int().nullable(),
      }),
    )
    .optional(),
  ability_offer: z.array(z.string()).nullable().optional(),
  reasons: z.record(z.string(), z.string()),
})

const player = z.object({
  player_id: z.string(),
  name: z.string().max(64),
  seat: z.number().int(),
  suspect_id: z.string().nullable(),
  ready: z.boolean(),
  is_host: z.boolean(),
  status: z.string(),
  connection: z.enum(['conectado', 'reconectando', 'desconectado']),
  hand_size: z.number().int(),
  has_accused: z.boolean(),
  bot: z.enum(['facil', 'normal']).nullable().optional(),
  controlled_by_bot: z.boolean().optional(),
  intuition: z.number().int().nullable().optional(),
  intuition_cap: z.number().int().nullable().optional(),
  ability_count: z.number().int().nullable().optional(),
})

const solution = z.object({ suspect_id: z.string(), weapon_id: z.string(), room_id: z.string() })

const view = z.object({
  match_id: z.string(),
  code: z.string(),
  version: z.number().int().nonnegative(),
  server_time: z.number(),
  phase: z.enum(['lobby', 'em_andamento', 'finalizada', 'encerrada']),
  host_id: z.string().nullable(),
  settings: z.object({
    turn_timer: z.number().nullable(),
    refute_timer: z.number(),
    auto_refute_single: z.boolean(),
    public_failed_accusation: z.boolean(),
    last_standing_wins: z.boolean(),
    bot_on_disconnect: z.boolean().optional(),
    mode: z.enum(['classico', 'habilidades']).optional(),
    broadcast: z.boolean().optional(),
  }),
  turn_order: z.array(z.string()),
  turn: z
    .object({
      active_player_id: z.string(),
      number: z.number().int(),
      state: z.string(),
      deadline: z.number().nullable(),
      accusation_deadline: z.number().nullable(),
      dice: z.array(z.number().int()).nullable(),
      started_in_room: z.string().nullable(),
    })
    .nullable(),
  me: z.object({
    player_id: z.string(),
    name: z.string(),
    suspect_id: z.string().nullable(),
    status: z.string(),
    is_host: z.boolean(),
    ready: z.boolean(),
    hand: z.array(z.string()),
    seen_cards: z.array(
      z.object({ card_id: z.string(), from_player_id: z.string(), turn: z.number().int() }),
    ),
    envelope: solution.nullable(),
    controlled_by_bot: z.boolean().optional(),
    armed: z
      .array(z.object({ kind: z.string(), ability_id: z.string(), target: z.string().nullable() }))
      .optional(),
    spectator: z.boolean().optional(),
  }),
  players: z.array(player),
  public_cards: z.array(z.string()),
  board: z
    .object({ pawns: z.record(z.string(), position), weapons: z.record(z.string(), position) })
    .nullable(),
  affordances,
  refutation: z
    .object({
      suggester_id: z.string(),
      refuter_id: z.string(),
      suspect_id: z.string(),
      weapon_id: z.string(),
      room_id: z.string(),
      deadline: z.number(),
    })
    .nullable(),
  outcome: z
    .object({ winner_id: z.string().nullable(), reason: z.string(), envelope: solution.nullable() })
    .nullable(),
  spectators: z
    .array(z.object({ player_id: z.string(), name: z.string(), is_host: z.boolean() }))
    .optional(),
  watch: z
    .object({
      full: z.boolean(),
      players: z
        .array(
          z.object({
            player_id: z.string(),
            hand: z.array(z.string()),
            hidden: z.number().int().nonnegative().optional(),
            abilities: z.array(z.string()),
            armed: z.array(
              z.object({ kind: z.string(), ability_id: z.string(), target: z.string().nullable() }),
            ),
          }),
        )
        .optional(),
      envelope: solution.nullable().optional(),
    })
    .nullable()
    .optional(),
})

const event = z.object({
  version: z.number().int(),
  at: z.number(),
  type: z.string(),
  data: z.record(z.string(), z.unknown()),
  private: z.boolean(),
  text: z.string().nullable(),
})

const viewUpdate = z.object({ view, events: z.array(event) })

export function parseViewUpdate(raw: unknown): ViewUpdate {
  return viewUpdate.parse(raw) as ViewUpdate
}

const num = z.number()
const optNum = z.number().nullable()
const cardCount = z.object({ card_id: z.string(), count: z.number().int() }).nullable()

const int = z.number().int()

const report = z.object({
  mode: z.string().optional(),
  winner_id: z.string().nullable(),
  reason: z.string(),
  envelope: solution,
  summary: z.object({
    duration_seconds: num,
    turns: z.number().int(),
    rounds: num,
    avg_turn_seconds: optNum,
    longest_turn_seconds: optNum,
    longest_turn_player_id: z.string().nullable(),
    suggestions: z.number().int(),
    unrefuted: z.number().int(),
    auto_reveals: z.number().int(),
    timeouts: z.number().int(),
    accusations_right: z.number().int(),
    accusations_wrong: z.number().int(),
    abilities_used: int.optional(),
    intuition_spent: int.optional(),
    abilities_blocked: int.optional(),
    second_chances: int.optional(),
  }),
  players: z.array(
    z.object({
      player_id: z.string(),
      name: z.string().max(64),
      suspect_id: z.string().nullable(),
      bot: z.enum(['facil', 'normal']).nullable(),
      bot_took_over: z.boolean(),
      status: z.string(),
      winner: z.boolean(),
      accusation: z.enum(['certa', 'errada']).nullable(),
      turns: z.number().int(),
      avg_turn_seconds: optNum,
      suggestions: z.number().int(),
      unrefuted: z.number().int(),
      cards_received: z.number().int(),
      cards_shown: z.number().int(),
      could_not_refute: z.number().int(),
      squares_walked: z.number().int(),
      dice_avg: optNum,
      passages: z.number().int(),
      summoned: z.number().int(),
      timeouts: z.number().int(),
      hand: z.array(z.string()),
      abilities: z.array(z.object({ ability_id: z.string(), uses: int })).optional(),
      abilities_used: int.optional(),
      intuition_spent: int.optional(),
      ability_clues: int.optional(),
      targeted: int.optional(),
      blocked: int.optional(),
      blocks: int.optional(),
    }),
  ),
  highlights: z.array(
    z.object({ key: z.string(), title: z.string(), player_id: z.string(), value: z.string() }),
  ),
  public_cards: z.array(z.string()),
  envelope_discovery: z.array(
    z.object({
      card_id: z.string(),
      first_suggested_turn: z.number().int().nullable(),
      times_suggested: z.number().int(),
    }),
  ),
  most_suggested: cardCount,
  most_visited_room: cardCount,
  most_used_ability: cardCount.optional(),
  timeline: z.array(
    z.object({
      turn: z.number().int(),
      seconds: num,
      kind: z.string(),
      player_id: z.string().nullable(),
      text: z.string(),
    }),
  ),
})

export function parseMatchReport(raw: unknown): MatchReport {
  return report.parse(raw) as MatchReport
}
