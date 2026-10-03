import { useSessionStorage } from '@vueuse/core'
import { defineStore } from 'pinia'
import { computed } from 'vue'

import { setTokenProvider } from '@/api/client'
import type { Credentials } from '@/api/types'

/**
 * Credentials live in sessionStorage: scoped to the tab (several tabs = several players
 * when testing) and gone when the tab closes. The token is never put in URLs or logs.
 */
export const useSessionStore = defineStore('session', () => {
  const credentials = useSessionStorage<Credentials | null>('sv.credentials', null, {
    serializer: {
      read: (raw) => {
        try {
          const value = JSON.parse(raw) as Credentials | null
          return value && typeof value.token === 'string' ? value : null
        } catch {
          return null
        }
      },
      write: (value) => JSON.stringify(value),
    },
  })
  const clientSeq = useSessionStorage<number>('sv.clientSeq', 0)
  const playerName = useSessionStorage<string>('sv.name', '')

  setTokenProvider(() => credentials.value?.token ?? null)

  const matchId = computed(() => credentials.value?.match_id ?? null)
  const playerId = computed(() => credentials.value?.player_id ?? null)

  function signIn(next: Credentials) {
    credentials.value = next
    clientSeq.value = 0
  }

  function signOut() {
    credentials.value = null
    clientSeq.value = 0
  }

  function nextSeq(): number {
    clientSeq.value += 1
    return clientSeq.value
  }

  return { credentials, matchId, playerId, playerName, signIn, signOut, nextSeq }
})
