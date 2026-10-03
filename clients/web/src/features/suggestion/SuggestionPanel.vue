<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { useNotebookStore } from '@/stores/notebook'
import { ENVELOPE } from '@/domain/notebook'

const open = defineModel<boolean>('open', { required: true })

const match = useMatchStore()
const catalog = useCatalogStore()
const notebook = useNotebookStore()

const suspect = ref<string | null>(null)
const weapon = ref<string | null>(null)
const room = computed(() => match.affordances?.suggestion_room ?? null)
const complete = computed(() => !!suspect.value && !!weapon.value && !!room.value)

watch(open, (value) => {
  if (value) {
    suspect.value = null
    weapon.value = null
  }
})

/** Notebook hint per option: never blocks the choice (bluffing is allowed). */
function hint(cardId: string) {
  const env = notebook.cell(cardId, ENVELOPE).mark
  if (env === 'tem') return 'tem'
  const anyHolder = notebook.columns.some((c) => notebook.cell(cardId, c).mark === 'tem')
  if (anyHolder || env === 'nao_tem') return 'nao_tem'
  if (notebook.columns.some((c) => notebook.cell(cardId, c).mark === 'talvez')) return 'talvez'
  return null
}

async function confirm() {
  if (!complete.value) return
  const ok = await match.send({
    type: 'MakeSuggestion',
    suspect_id: suspect.value!,
    weapon_id: weapon.value!,
  })
  if (ok) open.value = false
}
</script>

<template>
  <AppModal
    v-model:open="open"
    title="Quem cometeu o crime?"
    :description="room ? `${catalog.card(room).name} · escolha suspeito e arma` : ''"
    width="980px"
  >
    <div class="slots" aria-label="Seu palpite">
      <div class="slot" :class="{ filled: suspect }">
        <span class="label subtle">Suspeito</span>
        <GameCard v-if="suspect" :card-id="suspect" size="sm" />
        <div v-else class="slot__empty" />
      </div>
      <div class="slot" :class="{ filled: weapon }">
        <span class="label subtle">Arma</span>
        <GameCard v-if="weapon" :card-id="weapon" size="sm" />
        <div v-else class="slot__empty" />
      </div>
      <div class="slot filled">
        <span class="label subtle">Cômodo (travado)</span>
        <GameCard v-if="room" :card-id="room" size="sm" />
      </div>
    </div>

    <h3 class="label muted pick-title">Suspeito</h3>
    <div class="options" role="radiogroup" aria-label="Suspeito">
      <GameCard
        v-for="card in catalog.suspects"
        :key="card.id"
        :card-id="card.id"
        size="sm"
        interactive
        role="radio"
        :aria-checked="suspect === card.id"
        :selected="suspect === card.id"
        :hint="hint(card.id)"
        @select="suspect = $event"
      />
    </div>
    <h3 class="label muted pick-title">Arma</h3>
    <div class="options" role="radiogroup" aria-label="Arma">
      <GameCard
        v-for="card in catalog.weapons"
        :key="card.id"
        :card-id="card.id"
        size="sm"
        interactive
        role="radio"
        :aria-checked="weapon === card.id"
        :selected="weapon === card.id"
        :hint="hint(card.id)"
        @select="weapon = $event"
      />
    </div>

    <template #footer>
      <BaseButton variant="ghost" @click="open = false">Cancelar</BaseButton>
      <BaseButton
        variant="primary"
        icon="suggest"
        :disabled="!complete"
        reason="Escolha um suspeito e uma arma."
        :loading="match.sending"
        @click="confirm"
      >
        Confirmar palpite
      </BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.slots {
  display: flex;
  justify-content: center;
  gap: var(--space-5);
  margin-bottom: var(--space-5);
}
.slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-2);
}
.slot__empty {
  width: 96px;
  aspect-ratio: 5 / 7;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  background: url('/assets/ui/cards/slot-empty-dark.svg') center / cover;
  opacity: 0.8;
}
.pick-title {
  margin: var(--space-4) 0 var(--space-2);
  text-align: center;
}
.options {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-3);
}
</style>
