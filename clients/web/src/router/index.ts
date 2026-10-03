import { createRouter, createWebHistory } from 'vue-router'

import { useCatalogStore } from '@/stores/catalog'
import { useSessionStore } from '@/stores/session'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'menu', component: () => import('@/features/menu/MenuView.vue') },
    {
      path: '/partida/:matchId',
      name: 'match',
      component: () => import('@/features/match/MatchRoot.vue'),
      props: true,
      meta: { requiresSession: true },
    },
    {
      path: '/como-jogar',
      name: 'rules',
      component: () => import('@/features/rules/RulesView.vue'),
    },
    {
      path: '/configuracoes',
      name: 'settings',
      component: () => import('@/features/settings/SettingsView.vue'),
    },
    { path: '/:pathMatch(.*)*', redirect: { name: 'menu' } },
  ],
})

router.beforeEach(async (to) => {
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
