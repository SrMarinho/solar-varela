import { createRouter, createWebHistory } from 'vue-router'

import { useCatalogStore } from '@/stores/catalog'
import { useAccountStore } from '@/stores/account'
import { useSessionStore } from '@/stores/session'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'menu', component: () => import('@/features/menu/MenuView.vue') },
    { path: '/modos', name: 'modes', component: () => import('@/features/modes/ModesView.vue') },
    {
      path: '/entrar',
      name: 'login',
      component: () => import('@/features/account/AuthView.vue'),
      props: { mode: 'login' },
      meta: { anonymousOnly: true },
    },
    {
      path: '/criar-conta',
      name: 'register',
      component: () => import('@/features/account/AuthView.vue'),
      props: { mode: 'register' },
      meta: { anonymousOnly: true },
    },
    {
      path: '/recuperar-senha',
      name: 'forgot-password',
      component: () => import('@/features/account/AuthView.vue'),
      props: { mode: 'forgot' },
      meta: { anonymousOnly: true },
    },
    {
      path: '/verificar-email',
      name: 'verify-email',
      component: () => import('@/features/account/TokenActionView.vue'),
      props: { action: 'verify' },
    },
    {
      path: '/redefinir-senha',
      name: 'reset-password',
      component: () => import('@/features/account/TokenActionView.vue'),
      props: { action: 'reset' },
    },
    {
      path: '/perfil',
      name: 'profile',
      component: () => import('@/features/account/ProfileView.vue'),
      meta: { requiresAccount: true },
    },
    {
      path: '/partida/:matchId',
      name: 'match',
      component: () => import('@/features/match/MatchRoot.vue'),
      props: true,
      meta: { requiresSession: true },
    },
    { path: '/:pathMatch(.*)*', redirect: { name: 'menu' } },
  ],
})

router.beforeEach(async (to) => {
  const account = useAccountStore()
  try {
    await account.restore()
  } catch {
    // Account restoration is optional; public and guest play stay available.
  }
  if (to.meta.requiresAccount && !account.authenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.meta.anonymousOnly && account.authenticated) return { name: 'profile' }
  const catalog = useCatalogStore()
  try {
    await catalog.ensureLoaded()
  } catch {
    // Menu shows the connection error state.
    if (to.name !== 'menu') return { name: 'menu', query: { erro: 'conexao' } }
  }
  if (to.meta.requiresSession) {
    const session = useSessionStore()
    if (session.matchId !== to.params.matchId) return { name: 'menu' }
  }
  return true
})

export default router
