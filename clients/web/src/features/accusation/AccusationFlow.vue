<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { useNotebookStore } from '@/stores/notebook'
import { usePreferencesStore } from '@/stores/preferences'

import HoldButton from './HoldButton.vue'

type Step = 'montando' | 'confirmando'

const match = useMatchStore()
const catalog = useCatalogStore()
const notebook = useNotebookStore()
const preferences = usePreferencesStore()

const step = ref<Step>('montando')
const suspect = ref<string | null>(null)
const weapon = ref<string | null>(null)
const room = ref<string | null>(null)
const typed = ref('')

const accusing = computed(() => match.isMyTurn && match.turn?.state === 'acusando')
const open = accusing
const complete = computed(() => !!suspect.value && !!weapon.value && !!room.value)
const accused = computed(() => [suspect.value, weapon.value, room.value] as string[])

watch(
  accusing,
  (value) => {
    if (!value) return
    step.value = 'montando'
    typed.value = ''
    // Prefill from cards the notebook marks as "in the envelope" (optional, GDD 6.2).
    suspect.value = notebook.envelopeGuess(catalog.suspects.map((c) => c.id))
    weapon.value = notebook.envelopeGuess(catalog.weapons.map((c) => c.id))
    room.value = notebook.envelopeGuess(catalog.rooms.map((c) => c.id))
  },
  { immediate: true },
)

// The verdict is played for everyone by AccusationReveal once the server answers.
async function confirm() {
  if (!complete.value) return
  await match.send({
    type: 'ConfirmAccusation',
    suspect_id: suspect.value!,
    weapon_id: weapon.value!,
    room_id: room.value!,
  })
}

function cancel() {
  void match.send({ type: 'CancelAccusation' })
}

const typedOk = computed(() => typed.value.trim().toUpperCase() === 'ACUSAR')
</script>

<template>
  <AppModal
    :open="open"
    :title="step === 'confirmando' ? 'A última palavra' : 'Acusação'"
    :description="
      step === 'montando'
        ? 'Escolha suspeito, arma e cômodo. Você não precisa estar no cômodo.'
        : 'Confira sua hipótese antes de confirmar.'
    "
    :dismissible="false"
    tone="dark"
    width="1000px"
  >
    <div class="timer">
      <TimerRing :deadline="match.turn?.accusation_deadline" :total="20" />
      <span class="body-sm muted">Ao fim do tempo a acusação é cancelada.</span>
    </div>

    <template v-if="step === 'montando'">
      <h3 class="label muted">Suspeito</h3>
      <div class="options">
        <GameCard
          v-for="c in catalog.suspects"
          :key="c.id"
          :card-id="c.id"
          size="sm"
          interactive
          :selected="suspect === c.id"
          @select="suspect = $event"
        />
      </div>
      <h3 class="label muted">Arma</h3>
      <div class="options">
        <GameCard
          v-for="c in catalog.weapons"
          :key="c.id"
          :card-id="c.id"
          size="sm"
          interactive
          :selected="weapon === c.id"
          @select="weapon = $event"
        />
      </div>
      <h3 class="label muted">Cômodo</h3>
      <div class="options">
        <GameCard
          v-for="c in catalog.rooms"
          :key="c.id"
          :card-id="c.id"
          size="xs"
          interactive
          :selected="room === c.id"
          @select="room = $event"
        />
      </div>
    </template>

    <template v-else-if="step === 'confirmando'">
      <div class="final">
        <GameCard v-for="id in accused" :key="id" :card-id="id" size="md" highlighted />
      </div>
      <p class="warning" role="alert">
        Se errar, você será eliminado. Continuará apenas refutando palpites.
      </p>
      <div class="confirm">
        <HoldButton v-if="preferences.confirmMode === 'hold'" @complete="confirm"
          >Segure para acusar</HoldButton
        >
        <form v-else class="typed" @submit.prevent="typedOk && confirm()">
          <label for="typed-accuse" class="body-sm">Digite <b>ACUSAR</b> para confirmar</label>
          <input id="typed-accuse" v-model="typed" class="mono" autocomplete="off" />
          <BaseButton type="submit" variant="accuse" :disabled="!typedOk"
            >Confirmar acusação</BaseButton
          >
        </form>
      </div>
    </template>

    <template #footer>
      <template v-if="step === 'montando'">
        <BaseButton variant="ghost" @click="cancel">Cancelar</BaseButton>
        <BaseButton
          variant="accuse"
          :disabled="!complete"
          reason="Escolha as três cartas."
          @click="step = 'confirmando'"
        >
          Continuar
        </BaseButton>
      </template>
      <template v-else>
        <BaseButton variant="secondary" @click="step = 'montando'"
          >Voltar à investigação</BaseButton
        >
        <BaseButton variant="ghost" @click="cancel">Cancelar acusação</BaseButton>
      </template>
    </template>
  </AppModal>
</template>

<style scoped>
.timer {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}
h3 {
  margin: var(--space-4) 0 var(--space-2);
  text-align: center;
}
.options {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-2);
}
.final {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: var(--space-4);
  perspective: 900px;
}
.warning {
  margin: var(--space-5) auto 0;
  text-align: center;
  color: var(--danger);
  font-weight: 600;
}
.confirm {
  display: flex;
  justify-content: center;
  margin-top: var(--space-4);
}
.typed {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: var(--space-3);
}
.typed input {
  min-height: var(--touch);
  width: 140px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  text-transform: uppercase;
  letter-spacing: 0.2em;
}
</style>
