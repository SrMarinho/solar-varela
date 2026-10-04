<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { useSessionStore } from '@/stores/session'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean]; report: [] }>()

const match = useMatchStore()
const catalog = useCatalogStore()
const session = useSessionStore()
const router = useRouter()

const outcome = computed(() => match.view?.outcome ?? null)
const winner = computed(() =>
  outcome.value?.winner_id ? match.playersById.get(outcome.value.winner_id) : null,
)
const iWon = computed(() => outcome.value?.winner_id === match.myId)
const title = computed(() => {
  if (iWon.value) return 'Você desvendou o mistério'
  if (winner.value) return `${winner.value.name} resolveu o caso`
  return 'Ninguém resolveu o caso'
})

const stats = computed(() => {
  const turns = match.events.filter((e) => e.type === 'TurnStarted').length
  const perPlayer = new Map<string, { suggestions: number; refutations: number }>()
  for (const p of match.players) perPlayer.set(p.player_id, { suggestions: 0, refutations: 0 })
  for (const e of match.events) {
    if (e.type === 'SuggestionMade') perPlayer.get(e.data.player_id as string)!.suggestions++
    if (e.type === 'CardShown') {
      const entry = perPlayer.get(e.data.suggester_id as string)
      if (entry) entry.refutations++
    }
  }
  return { turns, perPlayer }
})

function toMenu() {
  session.signOut()
  match.reset()
  void router.replace({ name: 'menu' })
}
</script>

<template>
  <AppModal
    :open="open"
    :title="title"
    tone="dark"
    width="900px"
    @update:open="emit('update:open', $event)"
  >
    <div class="result">
      <div v-if="winner" class="winner">
        <SuspectAvatar :suspect-id="winner.suspect_id" :size="96" active />
        <div>
          <p class="display-lg">{{ winner.name }}</p>
          <p class="muted">{{ winner.suspect_id ? catalog.card(winner.suspect_id).name : '' }}</p>
        </div>
      </div>
      <p v-if="outcome?.envelope" class="label muted">A solução</p>
      <div v-if="outcome?.envelope" class="cards">
        <GameCard :card-id="outcome.envelope.suspect_id" size="md" />
        <GameCard :card-id="outcome.envelope.weapon_id" size="md" />
        <GameCard :card-id="outcome.envelope.room_id" size="md" />
      </div>
      <p class="mono subtle">
        {{ catalog.card(outcome?.envelope?.suspect_id ?? '').shortName }} ·
        {{ catalog.card(outcome?.envelope?.weapon_id ?? '').name }} ·
        {{ catalog.card(outcome?.envelope?.room_id ?? '').name }} — {{ stats.turns }} turnos
      </p>
      <table class="summary">
        <thead>
          <tr>
            <th scope="col">Jogador</th>
            <th scope="col">Palpites</th>
            <th scope="col">Refutações recebidas</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in match.players" :key="p.player_id">
            <th scope="row">{{ p.name }}</th>
            <td>{{ stats.perPlayer.get(p.player_id)?.suggestions ?? 0 }}</td>
            <td>{{ stats.perPlayer.get(p.player_id)?.refutations ?? 0 }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <template #footer>
      <BaseButton variant="secondary" @click="emit('update:open', false)">Ver tabuleiro</BaseButton>
      <BaseButton variant="secondary" @click="emit('report')">Ver relatório</BaseButton>
      <BaseButton variant="primary" @click="toMenu">Jogar novamente</BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.result {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-4);
  text-align: center;
}
.winner {
  display: flex;
  align-items: center;
  gap: var(--space-5);
  text-align: left;
}
.cards {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-4);
}
.summary {
  width: min(520px, 100%);
  border-collapse: collapse;
  font-size: 14px;
}
.summary th,
.summary td {
  padding: var(--space-2);
  border-bottom: 1px solid var(--border);
  text-align: center;
}
.summary th[scope='row'] {
  text-align: left;
}
</style>
