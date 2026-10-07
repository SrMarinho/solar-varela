import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'

import { api, ApiError } from '@/api/client'
import type { ClientCommand, EventView, PlayerView, ViewUpdate } from '@/api/types'
import { useAnimationStore } from '@/stores/animation'
import { useAnnouncerStore } from '@/stores/announcer'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toasts'

const MAX_EVENTS = 1500
// Private answers to the viewer's own abilities ("Habilidades" mode).
const ABILITY_ANSWERS = new Set([
  'CardDisclosed',
  'QueryAnswered',
  'CardLocated',
  'RefutersKnown',
  'HandProfiled',
  'TheoryScored',
])

/**
 * Projection store (GDD 7.6): the logical state from the server is applied at once;
 * presentation (animations) consumes ``useAnimationStore`` in order.
 * The UI never decides rules: it renders ``view.affordances``.
 */
export const useMatchStore = defineStore('match', () => {
  const view = shallowRef<PlayerView | null>(null)
  /** Suspect whose pawn the board points out (a player hovered in a list). */
  const spotlight = ref<string | null>(null)
  const events = shallowRef<EventView[]>([])
  const clockOffset = ref(0)
  const sending = ref(false)
  const lastError = ref<ApiError | null>(null)

  const session = useSessionStore()
  const animation = useAnimationStore()
  const announcer = useAnnouncerStore()
  const toasts = useToastStore()

  const version = computed(() => view.value?.version ?? 0)
  const me = computed(() => view.value?.me ?? null)
  const myId = computed(() => view.value?.me.player_id ?? session.playerId)
  const turn = computed(() => view.value?.turn ?? null)
  const isMyTurn = computed(() => !!turn.value && turn.value.active_player_id === myId.value)
  const affordances = computed(() => view.value?.affordances ?? null)
  const players = computed(() => view.value?.players ?? [])
  const playersById = computed(() => new Map(players.value.map((p) => [p.player_id, p])))

  function playerName(id: string | null | undefined): string {
    if (!id) return '—'
    if (id === myId.value) return 'Você'
    return playersById.value.get(id)?.name ?? 'Alguém'
  }

  function serverNow(): number {
    return Date.now() / 1000 + clockOffset.value
  }

  function reset() {
    view.value = null
    events.value = []
    animation.clear()
  }

  function apply(update: ViewUpdate | null, { animate = true } = {}) {
    if (!update) return
    const previous = view.value
    if (previous && update.view.version < previous.version) return
    clockOffset.value = update.view.server_time - Date.now() / 1000

    if (previous?.round_start_version !== update.view.round_start_version) {
      events.value = []
      animation.clear()
    }

    const known = events.value.at(-1)?.version ?? 0
    const fresh = update.events.filter((e) => e.version > known)
    const isSnapshot = !previous || previous.match_id !== update.view.match_id
    view.value = update.view
    if (fresh.length) {
      events.value = [...events.value, ...fresh].slice(-MAX_EVENTS)
      // A first load (or reconnection) never replays animations (GDD 7.6).
      if (animate && !isSnapshot) animation.enqueue(fresh)
      announce(fresh, isSnapshot)
    }
  }

  function announce(fresh: EventView[], isSnapshot: boolean) {
    if (isSnapshot) return
    for (const event of fresh) {
      if (!event.text) continue
      const urgent =
        (event.type === 'TurnStarted' && event.data.player_id === myId.value) ||
        (event.type === 'RefutationRequested' && event.data.refuter_id === myId.value)
      // The refuter ran out of time and the server picked the card: never silent.
      const autoShown =
        event.type === 'CardRevealed' &&
        event.data.automatic === true &&
        event.data.refuter_id === myId.value
      // Someone else's suggestion dragged my pawn into their room.
      const summoned =
        event.type === 'PawnSummoned' && event.data.suspect_id === view.value?.me.suspect_id
      // What my own ability revealed: worth a toast, it is the point of using it.
      const answered =
        event.private && ABILITY_ANSWERS.has(event.type) && event.data.player_id === myId.value
      announcer.say(event.text, urgent || autoShown || summoned || answered)
      if (answered) toasts.push(event.text, 'info', 6000)
      if (autoShown || summoned) toasts.push(event.text, 'alerta', 6000)
      else if (urgent) toasts.push(event.text, 'info', 2500)
    }
  }

  async function send(command: ClientCommand): Promise<boolean> {
    const matchId = session.matchId
    if (!matchId || sending.value) return false
    sending.value = true
    lastError.value = null
    try {
      const update = await api.command(matchId, command, session.nextSeq(), version.value)
      if (update === null) {
        // Left the match: credentials are revoked server-side.
        session.signOut()
        reset()
      } else {
        apply(update)
      }
      return true
    } catch (error) {
      const apiError = error instanceof ApiError ? error : new ApiError(0, 'UNKNOWN', 'Erro.')
      lastError.value = apiError
      toasts.push(apiError.reason, 'erro')
      if (apiError.isAuth) session.signOut()
      return false
    } finally {
      sending.value = false
    }
  }

  return {
    view,
    spotlight,
    events,
    version,
    me,
    myId,
    turn,
    isMyTurn,
    affordances,
    players,
    playersById,
    sending,
    lastError,
    playerName,
    serverNow,
    apply,
    send,
    reset,
  }
})
