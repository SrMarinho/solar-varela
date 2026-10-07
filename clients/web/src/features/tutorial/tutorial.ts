import type { EventView, PlayerView, SettingsPatch } from '@/api/types'

export const TUTORIAL_SETTINGS: SettingsPatch = {
  mode: 'classico',
  turn_timer: null,
  refute_timer: 60,
  auto_refute_single: true,
  public_failed_accusation: true,
}

export type TutorialStepId =
  | 'choose-suspect'
  | 'preparing-bots'
  | 'ready'
  | 'start'
  | 'intro'
  | 'hand'
  | 'wait'
  | 'refute'
  | 'roll'
  | 'move'
  | 'suggest'
  | 'await-refutation'
  | 'end-turn'
  | 'notebook'
  | 'lesson'
  | 'match-ended'

export interface TutorialAcknowledgements {
  intro: boolean
  hand: boolean
  notebook: boolean
  suggestion: boolean
}

export interface TutorialStep {
  id: TutorialStepId
  target?: string
  canAdvance?: boolean
}

export const EMPTY_ACKNOWLEDGEMENTS: TutorialAcknowledgements = {
  intro: false,
  hand: false,
  notebook: false,
  suggestion: false,
}

/**
 * Derive guidance from server truth instead of a fragile linear counter. A refresh,
 * reconnection or an unexpected-but-legal action always lands on a valid next step.
 */
export function deriveTutorialStep(
  view: PlayerView,
  events: EventView[],
  acknowledgements: TutorialAcknowledgements,
): TutorialStep {
  if (view.phase === 'lobby') {
    if (!view.me.suspect_id) return { id: 'choose-suspect', target: 'suspect' }
    if (view.players.filter((player) => player.bot).length < 2) return { id: 'preparing-bots' }
    if (!view.me.ready) return { id: 'ready', target: 'ready' }
    return { id: 'start', target: 'start' }
  }

  if (view.phase === 'finalizada' || view.phase === 'encerrada') {
    return { id: 'match-ended', canAdvance: true }
  }
  if (view.affordances.must_show_card) return { id: 'refute', target: 'refute' }
  if (!acknowledgements.intro) return { id: 'intro', canAdvance: true }
  if (!acknowledgements.hand) return { id: 'hand', target: 'hand', canAdvance: true }

  const mySuggestion =
    acknowledgements.suggestion ||
    events.some(
      (event) => event.type === 'SuggestionMade' && event.data.player_id === view.me.player_id,
    )
  if (mySuggestion) {
    if (view.turn?.state === 'aguardando_refutacao') return { id: 'await-refutation' }
    if (!acknowledgements.notebook) return { id: 'notebook', target: 'notebook', canAdvance: true }
    return { id: 'lesson', canAdvance: true }
  }

  if (view.turn?.active_player_id !== view.me.player_id) return { id: 'wait' }
  if (view.affordances.can_roll) return { id: 'roll', target: 'roll' }
  if (view.affordances.reachable?.length) return { id: 'move', target: 'move' }
  if (view.affordances.can_suggest) return { id: 'suggest', target: 'suggest' }
  if (view.affordances.can_end_turn) return { id: 'end-turn', target: 'end-turn' }
  return { id: 'wait' }
}
