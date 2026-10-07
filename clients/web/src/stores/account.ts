import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { accountApi, ApiError, setAccountTokenProvider } from '@/api/client'
import type { Account } from '@/api/types'

export const useAccountStore = defineStore('account', () => {
  const account = ref<Account | null>(null)
  const accessToken = ref<string | null>(null)
  const accessExpiresAt = ref(0)
  const ready = ref(false)
  let refreshTimer: ReturnType<typeof setTimeout> | null = null

  setAccountTokenProvider(() => accessToken.value)

  const authenticated = computed(() => account.value !== null && accessToken.value !== null)

  function accept(session: { account: Account; access_token: string; access_expires_at: number }) {
    account.value = session.account
    accessToken.value = session.access_token
    accessExpiresAt.value = session.access_expires_at
    if (refreshTimer) clearTimeout(refreshTimer)
    const delay = Math.max(1000, session.access_expires_at * 1000 - Date.now() - 60_000)
    refreshTimer = setTimeout(() => void refreshSession(), delay)
  }

  async function refreshSession() {
    try {
      accept(await accountApi.refresh())
    } catch {
      account.value = null
      accessToken.value = null
      accessExpiresAt.value = 0
    }
  }

  async function restore() {
    if (ready.value) return
    try {
      await refreshSession()
    } catch (error) {
      if (!(error instanceof ApiError) || !error.isAuth) throw error
    } finally {
      ready.value = true
    }
  }

  async function register(email: string, username: string, password: string) {
    accept(await accountApi.register(email, username, password))
  }

  async function login(email: string, password: string) {
    accept(await accountApi.login(email, password))
  }

  async function logout() {
    try {
      await accountApi.logout()
    } catch {
      // Local sign-out must still complete if the server session already expired.
    } finally {
      account.value = null
      accessToken.value = null
      accessExpiresAt.value = 0
      if (refreshTimer) clearTimeout(refreshTimer)
      refreshTimer = null
    }
  }

  return {
    account,
    accessToken,
    accessExpiresAt,
    authenticated,
    ready,
    restore,
    register,
    login,
    logout,
  }
})
