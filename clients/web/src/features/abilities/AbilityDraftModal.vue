<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import { useMatchStore } from '@/stores/match'

import AbilityCard from './AbilityCard.vue'

/** The three abilities drawn at the start: the player keeps one. */
const open = defineModel<boolean>('open', { required: true })

const match = useMatchStore()
const offer = computed(() => match.affordances?.ability_offer ?? null)
const picked = ref<string | null>(null)

// Opens by itself when the offer arrives; once chosen there is nothing left to show.
// Keyed by content: every server update rebuilds the array, which must not clear the pick.
watch(
  () => offer.value?.join(',') ?? '',
  (value, previous) => {
    if (value && !previous) open.value = true
    if (!value) open.value = false
    picked.value = null
  },
  { immediate: true },
)

async function keep() {
  if (!picked.value) return
  await match.send({ type: 'ChooseAbility', ability_id: picked.value })
}
</script>

<template>
  <AppModal
    v-model:open="open"
    title="Escolha sua habilidade"
    description="Três foram sorteadas para você. Fique com uma; as outras voltam para o baralho. Se o seu turno acabar sem escolha, uma é sorteada."
    width="820px"
  >
    <div v-if="offer" class="draft" role="radiogroup" aria-label="Habilidades sorteadas">
      <button
        v-for="id in offer"
        :key="id"
        class="draft__option"
        role="radio"
        :aria-checked="picked === id"
        @click="picked = id"
      >
        <AbilityCard :ability-id="id" :selected="picked === id" />
      </button>
    </div>
    <template #footer>
      <BaseButton variant="ghost" @click="open = false">Decidir depois</BaseButton>
      <BaseButton
        variant="primary"
        :disabled="!picked"
        reason="Escolha uma das três."
        :loading="match.sending"
        @click="keep"
      >
        Ficar com esta
      </BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.draft {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: var(--space-3);
}
.draft__option {
  display: flex;
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
}
.draft__option > * {
  flex: 1;
}
.draft__option:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: var(--radius-md);
}
@media (max-width: 767px) {
  .draft {
    display: flex;
    gap: var(--space-3);
    margin-inline: calc(var(--space-5) * -1);
    padding: 4px var(--space-5) var(--space-3);
    overflow-x: auto;
    scroll-padding-inline: var(--space-5);
    scroll-snap-type: x mandatory;
    scrollbar-width: thin;
  }
  .draft__option {
    flex: 0 0 min(76vw, 280px);
    scroll-snap-align: center;
  }
}
</style>
