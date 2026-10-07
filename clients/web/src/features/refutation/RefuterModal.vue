<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()
const catalog = useCatalogStore()

// While a bot plays this seat it answers on its own; do not pop the modal over it.
const request = computed(() =>
  match.me?.controlled_by_bot ? null : (match.affordances?.must_show_card ?? null),
)
const refutation = computed(() => match.view?.refutation ?? null)
const options = computed(() => new Set(request.value?.options ?? []))
const chosen = ref<string | null>(null)

watch(request, (value) => {
  chosen.value = value && value.options.length === 1 ? value.options[0]! : null
})

async function show() {
  if (!chosen.value) return
  await match.send({ type: 'ShowCard', card_id: chosen.value })
}
</script>

<template>
  <AppModal
    :open="!!request"
    title="Você precisa refutar"
    :description="
      refutation
        ? `${match.playerName(refutation.suggester_id)} sugeriu ${catalog.card(refutation.suspect_id).shortName}, ${catalog.card(refutation.weapon_id).name.toLowerCase()}, ${catalog.card(refutation.room_id).name}. Escolha uma carta para mostrar em segredo.`
        : ''
    "
    :dismissible="false"
    width="860px"
  >
    <div class="refute" data-tutorial="refute">
      <TimerRing :deadline="request?.deadline" :total="match.view?.settings.refute_timer" />
      <p class="body-sm muted">
        Se o tempo acabar, uma carta válida será mostrada automaticamente.
      </p>
    </div>
    <div class="hand" role="radiogroup" aria-label="Suas cartas">
      <GameCard
        v-for="card in match.me?.hand ?? []"
        :key="card"
        :card-id="card"
        size="md"
        interactive
        role="radio"
        :aria-checked="chosen === card"
        :selected="chosen === card"
        :highlighted="options.has(card) && chosen !== card"
        :disabled="!options.has(card)"
        @select="chosen = $event"
      />
    </div>
    <template #footer>
      <BaseButton
        variant="primary"
        icon="show-card"
        :disabled="!chosen"
        reason="Escolha uma das cartas destacadas."
        :loading="match.sending"
        @click="show"
      >
        {{ chosen ? `Mostrar ${catalog.card(chosen).name}` : 'Mostrar esta carta' }}
      </BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.refute {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}
.hand {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-3);
}
</style>
