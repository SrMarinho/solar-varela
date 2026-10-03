import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useRouter } from 'vue-router'

import { useMatchStore } from '@/stores/match'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toasts'
import { createTransport, type MatchTransport, type TransportStatus } from '@/sync'

/**
 * Keeps the match store in sync through the configured transport (WebSocket with
 * polling fallback by default). Screens only see ``status``; nothing else knows the
 * transport.
 */
export function useMatchSync(matchId: Ref<string | null>, transport: MatchTransport = createTransport()) {
  const match = useMatchStore()
  const session = useSessionStore()
  const router = useRouter()
  const toasts = useToastStore()
  const status = ref<TransportStatus>('connecting')

  function start(id: string) {
    transport.start(
      {
        matchId: id,
        since: () => (match.view?.match_id === id ? match.version : 0),
        token: () => session.credentials?.token ?? null,
      },
      {
        // A resumed link may carry a long backlog: apply it as a snapshot (GDD 7.6).
        onUpdate: (update, { resumed }) => match.apply(update, { animate: !resumed }),
        onStatus: (next) => (status.value = next),
        onFatal: () => {
          toasts.push('Sua sessão nesta partida terminou.', 'alerta')
          session.signOut()
          match.reset()
          void router.replace({ name: 'menu' })
        },
      },
    )
  }

  watch(
    matchId,
    (id) => {
      transport.stop()
      if (id) start(id)
    },
    { immediate: true },
  )
  onBeforeUnmount(() => transport.stop())

  const connectionLost = computed(() => status.value === 'reconnecting')
  return { status, connectionLost, kind: transport.kind }
}
