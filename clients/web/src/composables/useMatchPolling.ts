import { useQuery } from '@tanstack/vue-query'
import { computed, watch, type Ref } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError } from '@/api/client'
import { useMatchStore } from '@/stores/match'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toasts'

const POLL_MS = 1000

/** Short polling (no websocket): ``GET /view?since=version`` every second (HTTP 204 = no change). */
export function useMatchPolling(matchId: Ref<string | null>) {
  const match = useMatchStore()
  const session = useSessionStore()
  const router = useRouter()
  const toasts = useToastStore()

  const query = useQuery({
    queryKey: computed(() => ['match-view', matchId.value]),
    enabled: computed(() => !!matchId.value),
    queryFn: async () => {
      if (!matchId.value) return null
      await match.poll(matchId.value)
      return match.version
    },
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    retry: (failures, error) => !(error instanceof ApiError && error.isAuth) && failures < 5,
    retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 8000),
    staleTime: 0,
    gcTime: 0,
  })

  watch(query.error, (error) => {
    if (error instanceof ApiError && (error.isAuth || error.status === 404)) {
      toasts.push('Sua sessão nesta partida terminou.', 'alerta')
      session.signOut()
      match.reset()
      void router.replace({ name: 'menu' })
    }
  })

  const connectionLost = computed(() => query.failureCount.value > 1)
  return { connectionLost, query }
}
