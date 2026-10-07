<script setup lang="ts">
import { computed, onBeforeUnmount, watch } from 'vue'
import { useRouter } from 'vue-router'

import BaseButton from '@/design-system/BaseButton.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useAttentionTitle } from '@/composables/useAttentionTitle'
import { useMatchSync } from '@/composables/useMatchSync'
import LobbyView from '@/features/lobby/LobbyView.vue'
import SetupTransition from '@/features/setup/SetupTransition.vue'
import TutorialCoach from '@/features/tutorial/TutorialCoach.vue'
import { useAnimationStore } from '@/stores/animation'
import { useMatchStore } from '@/stores/match'
import { useNotebookStore } from '@/stores/notebook'
import { useSessionStore } from '@/stores/session'

import MatchView from './MatchView.vue'

const props = defineProps<{ matchId: string }>()

const router = useRouter()
const match = useMatchStore()
const session = useSessionStore()
const notebook = useNotebookStore()
const animation = useAnimationStore()

const matchIdRef = computed(() => props.matchId)
const { connectionLost } = useMatchSync(matchIdRef)
const phase = computed(() => match.view?.phase ?? null)

useAttentionTitle(
  computed(() => {
    if (match.me?.controlled_by_bot) return null
    if (match.affordances?.must_show_card) return 'Sua vez de refutar!'
    if (match.isMyTurn && phase.value === 'em_andamento') return 'Sua vez!'
    return null
  }),
)

watch(
  () => [phase.value, props.matchId, match.view?.round_start_version] as const,
  ([value, id]) => {
    if (value && value !== 'lobby') void notebook.load(id)
  },
  { immediate: true },
)

watch(
  () => session.matchId,
  (id) => {
    if (!id) void router.replace({ name: 'menu' })
  },
)

function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape' && animation.running) animation.skip()
}
window.addEventListener('keydown', onKey)
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

function leaveClosed() {
  session.signOut()
  match.reset()
  void router.replace({ name: 'menu' })
}
</script>

<template>
  <div class="root">
    <div v-if="connectionLost" class="offline" role="status">
      <SvIcon name="connection-lost" :size="18" />
      Reconectando ao servidor…
    </div>

    <div v-if="!match.view" class="loading" aria-busy="true">
      <SvIcon name="spinner" :size="32" />
      <span class="muted">Abrindo o solar…</span>
    </div>
    <LobbyView v-else-if="phase === 'lobby'" />
    <MatchView v-else-if="phase === 'em_andamento' || phase === 'finalizada'" />
    <div v-else class="loading">
      <h1 class="display-lg">Sala encerrada</h1>
      <p class="muted">Esta sala foi fechada.</p>
      <BaseButton variant="primary" @click="leaveClosed">Voltar ao menu</BaseButton>
    </div>
    <SetupTransition />
    <TutorialCoach />
  </div>
</template>

<style scoped>
.root {
  min-height: 100dvh;
}
.loading {
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
}
.offline {
  position: fixed;
  z-index: 95;
  bottom: var(--space-4);
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-full);
  corner-shape: round;
  background: var(--surface-3);
  border: 1px solid var(--warning);
  color: var(--warning);
  font-size: 14px;
}
</style>
