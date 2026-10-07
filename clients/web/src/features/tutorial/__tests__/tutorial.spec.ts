import { describe, expect, it } from 'vitest'

import type { EventView, PlayerView } from '@/api/types'

import { deriveTutorialStep, EMPTY_ACKNOWLEDGEMENTS } from '../tutorial'

function view(overrides: Partial<PlayerView> = {}): PlayerView {
  return {
    match_id: 'match',
    code: 'ABC123',
    version: 1,
    round_start_version: 0,
    server_time: 0,
    phase: 'lobby',
    host_id: 'me',
    settings: {} as PlayerView['settings'],
    turn_order: [],
    turn: null,
    me: { player_id: 'me', suspect_id: null, ready: false } as PlayerView['me'],
    players: [{ player_id: 'me', bot: null }] as PlayerView['players'],
    public_cards: [],
    board: null,
    affordances: {
      can_roll: false,
      reachable: null,
      can_suggest: false,
      can_end_turn: false,
      must_show_card: null,
    } as PlayerView['affordances'],
    refutation: null,
    outcome: null,
    spectators: [],
    watch: null,
    ...overrides,
  }
}

const acknowledged = { intro: true, hand: true, notebook: false, suggestion: false }

describe('deriveTutorialStep', () => {
  it('guides lobby setup from character to start', () => {
    const initial = view()
    expect(deriveTutorialStep(initial, [], EMPTY_ACKNOWLEDGEMENTS).id).toBe('choose-suspect')

    initial.me.suspect_id = 'celeste'
    expect(deriveTutorialStep(initial, [], EMPTY_ACKNOWLEDGEMENTS).id).toBe('preparing-bots')

    initial.players.push(
      { player_id: 'b1', bot: 'facil' } as PlayerView['players'][number],
      { player_id: 'b2', bot: 'facil' } as PlayerView['players'][number],
    )
    expect(deriveTutorialStep(initial, [], EMPTY_ACKNOWLEDGEMENTS).id).toBe('ready')

    initial.me.ready = true
    expect(deriveTutorialStep(initial, [], EMPTY_ACKNOWLEDGEMENTS).id).toBe('start')
  })

  it('introduces the case and hand before turn actions', () => {
    const running = view({ phase: 'em_andamento' })
    expect(deriveTutorialStep(running, [], EMPTY_ACKNOWLEDGEMENTS).id).toBe('intro')
    expect(deriveTutorialStep(running, [], { ...EMPTY_ACKNOWLEDGEMENTS, intro: true }).id).toBe(
      'hand',
    )
  })

  it('follows server affordances during the player turn', () => {
    const running = view({
      phase: 'em_andamento',
      turn: { active_player_id: 'me' } as PlayerView['turn'],
    })
    running.affordances.can_roll = true
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('roll')

    running.affordances.can_roll = false
    running.affordances.reachable = [{ path: [], to: { kind: 'room', room: 'saguao' } }]
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('move')

    running.affordances.reachable = []
    running.affordances.can_suggest = true
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('suggest')
  })

  it('returns to guidance after a turn that cannot reach a room', () => {
    const running = view({
      phase: 'em_andamento',
      turn: { active_player_id: 'me' } as PlayerView['turn'],
    })
    running.affordances.can_end_turn = true
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('end-turn')

    running.turn = { active_player_id: 'bot' } as PlayerView['turn']
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('wait')
  })

  it('prioritizes a required private refutation', () => {
    const running = view({ phase: 'em_andamento' })
    running.affordances.must_show_card = { options: ['cordao'], deadline: 10 }
    expect(deriveTutorialStep(running, [], acknowledged).id).toBe('refute')
  })

  it('waits for a suggestion response and then teaches the notebook', () => {
    const running = view({
      phase: 'em_andamento',
      turn: { active_player_id: 'me', state: 'aguardando_refutacao' } as PlayerView['turn'],
    })
    const events = [{ type: 'SuggestionMade', data: { player_id: 'me' } } as unknown as EventView]
    expect(deriveTutorialStep(running, events, acknowledged).id).toBe('await-refutation')

    running.turn = { active_player_id: 'me', state: 'pos_palpite' } as PlayerView['turn']
    expect(deriveTutorialStep(running, events, acknowledged).id).toBe('notebook')
    expect(deriveTutorialStep(running, events, { ...acknowledged, notebook: true }).id).toBe(
      'lesson',
    )
  })

  it('recovers gracefully if the match ends', () => {
    expect(deriveTutorialStep(view({ phase: 'finalizada' }), [], acknowledged).id).toBe(
      'match-ended',
    )
  })
})
