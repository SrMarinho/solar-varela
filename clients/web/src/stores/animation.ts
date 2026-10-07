import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import type { EventView } from '@/api/types'

/** Event types that change what is on screen and deserve an animation step. */
const ANIMATED = new Set([
  'DiceRolled',
  'PawnMoved',
  'SecretPassageUsed',
  'PawnSummoned',
  'WeaponMoved',
  'SuggestionMade',
  'SuggestionHidden',
  'CardRevealed',
  'CardShown',
  'SuggestionUnrefuted',
  'AbilityUsed',
  'AccusationMade',
  'AccusationFailed',
  'MatchStarted',
  'EnvelopeRevealed',
  'MatchWon',
  'MatchEndedNoWinner',
])

/** Events that must finish animating before the player can decide (GDD 7.6). */
const BLOCKING = new Set(['DiceRolled', 'PawnMoved', 'SecretPassageUsed', 'PawnSummoned'])

type Listener = (event: EventView) => Promise<void>

/**
 * FIFO presentation queue. Consumers (board, dice, reveal overlays) register handlers
 * per event type; each item is awaited in order. ``skip()`` fast-forwards (Esc).
 */
export const useAnimationStore = defineStore('animation', () => {
  const queue = ref<EventView[]>([])
  const running = ref(false)
  const current = ref<EventView | null>(null)
  const listeners = new Map<string, Set<Listener>>()
  const skipListeners = new Set<() => void>()

  const blocking = computed(
    () =>
      (current.value !== null && BLOCKING.has(current.value.type)) ||
      queue.value.some((e) => BLOCKING.has(e.type)),
  )

  function on(type: string, listener: Listener): () => void {
    const set = listeners.get(type) ?? new Set<Listener>()
    set.add(listener)
    listeners.set(type, set)
    return () => set.delete(listener)
  }

  function onSkip(listener: () => void): () => void {
    skipListeners.add(listener)
    return () => skipListeners.delete(listener)
  }

  function enqueue(events: EventView[]) {
    const relevant = events.filter((e) => ANIMATED.has(e.type))
    if (!relevant.length) return
    queue.value = [...queue.value, ...relevant]
    void drain()
  }

  async function drain() {
    if (running.value) return
    running.value = true
    try {
      while (queue.value.length) {
        const [next, ...rest] = queue.value
        queue.value = rest
        current.value = next ?? null
        if (!next) continue
        const handlers = [...(listeners.get(next.type) ?? [])]
        await Promise.all(handlers.map((h) => h(next).catch(() => undefined)))
      }
    } finally {
      current.value = null
      running.value = false
    }
  }

  function skip() {
    queue.value = []
    skipListeners.forEach((listener) => listener())
  }

  function clear() {
    queue.value = []
    current.value = null
  }

  return { queue, running, current, blocking, on, onSkip, enqueue, skip, clear }
})
