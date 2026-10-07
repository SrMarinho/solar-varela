import { useLocalStorage, useSessionStorage } from '@vueuse/core'
import { defineStore } from 'pinia'

import type { EventView, PlayerView } from '@/api/types'
import {
  deriveTutorialStep,
  EMPTY_ACKNOWLEDGEMENTS,
  type TutorialAcknowledgements,
} from '@/features/tutorial/tutorial'

const TUTORIAL_VERSION = 1

interface TutorialSession {
  matchId: string
  acknowledgements: TutorialAcknowledgements
}

export const useTutorialStore = defineStore('tutorial', () => {
  const session = useSessionStorage<TutorialSession | null>('sv.tutorial', null)
  const completedVersion = useLocalStorage('sv.tutorialCompleted', 0)

  function start(matchId: string) {
    session.value = {
      matchId,
      acknowledgements: { ...EMPTY_ACKNOWLEDGEMENTS },
    }
  }

  function isActive(matchId: string | null | undefined): boolean {
    return !!matchId && session.value?.matchId === matchId
  }

  function step(view: PlayerView, events: EventView[]) {
    return deriveTutorialStep(
      view,
      events,
      session.value?.acknowledgements ?? EMPTY_ACKNOWLEDGEMENTS,
    )
  }

  function advance(stepId: string) {
    if (!session.value) return
    const acknowledgements = { ...session.value.acknowledgements }
    if (stepId === 'intro') acknowledgements.intro = true
    if (stepId === 'hand') acknowledgements.hand = true
    if (stepId === 'notebook') acknowledgements.notebook = true
    session.value = { ...session.value, acknowledgements }
  }

  function noteSuggestion() {
    if (!session.value || session.value.acknowledgements.suggestion) return
    session.value = {
      ...session.value,
      acknowledgements: { ...session.value.acknowledgements, suggestion: true },
    }
  }

  function complete() {
    completedVersion.value = TUTORIAL_VERSION
    session.value = null
  }

  function stop() {
    session.value = null
  }

  function resetCompletion() {
    completedVersion.value = 0
  }

  return {
    session,
    completedVersion,
    start,
    isActive,
    step,
    advance,
    noteSuggestion,
    complete,
    stop,
    resetCompletion,
  }
})
