<script setup lang="ts">
import { computed } from 'vue'

import BaseButton from '@/design-system/BaseButton.vue'
import DicePair from '@/design-system/DicePair.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

defineProps<{ handOpen: boolean }>()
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
  <div class="actions" role="toolbar" aria-label="Ações do turno">
    <DicePair :dice="match.turn?.dice" />

    <p v-if="waitingText" class="waiting body-sm muted" role="status">{{ waitingText }}</p>
    <!-- The bot notice lives here (not as a banner above the board) to keep the board big. -->
    <BaseButton
      v-if="botPlaying && a?.can_return_from_away"
      size="sm"
      variant="primary"
      :disabled="match.sending"
      @click="match.send({ type: 'ReturnFromAway' })"
    >
      Retomar controle
    </BaseButton>
    <template v-else-if="a && match.isMyTurn">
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
        @click="match.send({ type: 'EndTurn' })"
      >
        Encerrar vez
      </BaseButton>
    </template>
    <BaseButton
      v-if="a?.can_hand_over_to_bot"
      size="sm"
      variant="ghost"
      icon="add-bot"
      :disabled="busy"
      @click="match.send({ type: 'HandOverToBot' })"
    >
      Deixar bot jogar
    </BaseButton>
    <!-- Pinned to the corner so it never moves as the turn's buttons come and go. -->
    <button
      class="hand-toggle"
      :class="{ 'is-open': handOpen }"
      :aria-expanded="handOpen"
      aria-controls="hand"
      :aria-label="`Sua mão · ${match.me?.hand.length ?? 0} cartas`"
      :title="handOpen ? 'Guardar cartas' : 'Ver suas cartas'"
      @click="$emit('hand')"
    >
      <SvIcon name="show-card" :size="18" />
      <span>Cartas</span>
      <span class="count">{{ match.me?.hand.length ?? 0 }}</span>
    </button>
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
.hand-toggle {
  position: absolute;
  right: var(--space-3);
  bottom: var(--space-2);
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 36px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-full);
  background: var(--surface-2);
  color: var(--text);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background var(--dur-fast),
    border-color var(--dur-fast),
    color var(--dur-fast);
}
.count {
  display: grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  border-radius: var(--radius-full);
  background: var(--surface-3, var(--border-strong));
  font-size: 11px;
}
.hand-toggle:hover {
  border-color: var(--accent);
}
.hand-toggle.is-open {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 18%, var(--surface-2));
  color: var(--accent);
}
@media (pointer: coarse) {
  .hand-toggle {
    height: 44px;
  }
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
