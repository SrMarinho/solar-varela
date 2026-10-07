<script setup lang="ts">
import { computed } from 'vue'

import BaseButton from '@/design-system/BaseButton.vue'
import DicePair from '@/design-system/DicePair.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

import HandToggle from './HandToggle.vue'

defineProps<{ handOpen?: boolean; docked?: boolean }>()
defineEmits<{ suggest: []; accuse: []; hand: [] }>()

const match = useMatchStore()
const catalog = useCatalogStore()
const animation = useAnimationStore()

const a = computed(() => match.affordances)
const busy = computed(() => match.sending || animation.blocking)
const botPlaying = computed(() => !!match.me?.controlled_by_bot)
const waitingText = computed(() => {
  const turn = match.turn
  if (botPlaying.value) return 'Bot jogando por você.'
  if (!turn || match.isMyTurn) return null
  const name = match.playerName(turn.active_player_id)
  if (turn.state === 'aguardando_refutacao')
    return `${match.playerName(match.view?.refutation?.refuter_id)} está refutando…`
  if (turn.state === 'acusando') return `${name} está fazendo uma acusação…`
  return `Aguardando ${name}…`
})
const passageLabel = computed(() =>
  a.value?.can_use_passage
    ? `Passagem para ${catalog.card(a.value.can_use_passage).name}`
    : 'Passagem secreta',
)
const noMoves = computed(
  () =>
    match.isMyTurn && match.turn?.state === 'movendo' && (a.value?.reachable?.length ?? 0) === 0,
)
</script>

<template>
  <div class="actions" :class="{ 'is-docked': docked }" role="toolbar" aria-label="Ações do turno">
    <DicePair :dice="match.turn?.dice" />

    <p v-if="waitingText" class="waiting body-sm muted" role="status">{{ waitingText }}</p>
    <!-- The bot is switched on and off from the "Auto" toggle in the header. -->
    <template v-if="a && match.isMyTurn && !botPlaying">
      <p v-if="noMoves" class="waiting body-sm" role="status">
        Nenhuma casa alcançável. Acuse ou encerre a vez.
      </p>
      <p v-else-if="match.turn?.state === 'movendo'" class="waiting body-sm" role="status">
        Escolha um destino brilhante no tabuleiro.
      </p>
      <BaseButton
        v-if="a.can_roll"
        variant="primary"
        icon="dice"
        :loading="busy"
        tutorial="roll"
        @click="match.send({ type: 'RollDice' })"
      >
        Rolar dados
      </BaseButton>
      <BaseButton
        v-if="a.can_roll"
        icon="secret-passage"
        :disabled="!a.can_use_passage || busy"
        :reason="a.reasons.passage"
        @click="match.send({ type: 'UseSecretPassage' })"
      >
        {{ passageLabel }}
      </BaseButton>
      <BaseButton
        v-if="a.can_stay"
        icon="move"
        :disabled="busy"
        @click="match.send({ type: 'StayInRoom' })"
      >
        Permanecer
      </BaseButton>
      <BaseButton
        v-if="!a.can_roll && match.turn?.state !== 'movendo'"
        :variant="a.can_suggest ? 'primary' : 'secondary'"
        icon="suggest"
        :disabled="!a.can_suggest || busy"
        :reason="a.reasons.suggest"
        tutorial="suggest"
        @click="$emit('suggest')"
      >
        Fazer palpite
      </BaseButton>
      <BaseButton
        variant="accuse"
        icon="accuse"
        :disabled="!a.can_accuse || busy"
        :reason="a.reasons.turn"
        @click="$emit('accuse')"
      >
        Acusar
      </BaseButton>
      <BaseButton
        variant="ghost"
        icon="pass-turn"
        :disabled="!a.can_end_turn || busy"
        tutorial="end-turn"
        @click="match.send({ type: 'EndTurn' })"
      >
        Encerrar vez
      </BaseButton>
    </template>
    <!-- Pinned to the corner so it never moves as the turn's buttons come and go. Docked in
         the side column, the toggle sits on the board instead. -->
    <HandToggle
      v-if="!docked"
      class="hand-toggle"
      :open="!!handOpen"
      tutorial="hand"
      @click="$emit('hand')"
    />
  </div>
</template>

<style scoped>
.actions {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-2) var(--space-4);
  /* Room for the pinned hand toggle. */
  padding-right: 128px;
}
.is-docked {
  padding: var(--space-3);
}
.hand-toggle {
  position: absolute;
  right: var(--space-3);
  bottom: var(--space-2);
}
.waiting {
  flex: 1 1 180px;
  max-width: 280px;
  font-size: 13px;
  line-height: 18px;
  color: var(--text-muted);
  text-align: center;
}
</style>
