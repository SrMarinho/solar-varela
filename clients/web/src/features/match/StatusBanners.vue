<script setup lang="ts">
import { computed, ref } from 'vue'

import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()
const showEnvelope = ref(false)
const eliminated = computed(
  () => match.me?.status === 'eliminado' && match.view?.phase === 'em_andamento',
)
const away = computed(() => !!match.affordances?.can_return_from_away)
const botPlaying = computed(() => !!match.me?.controlled_by_bot)
</script>

<template>
  <div v-if="eliminated" class="banner banner--out" role="status">
    <SvIcon name="warning" />
    <span><strong>Você está fora</strong> — continue refutando.</span>
    <button class="toggle" :aria-expanded="showEnvelope" @click="showEnvelope = !showEnvelope">
      <SvIcon :name="showEnvelope ? 'eye-hidden' : 'eye'" :size="18" />
      {{ showEnvelope ? 'Ocultar envelope' : 'Ver envelope' }}
    </button>
    <div v-if="showEnvelope && match.me?.envelope" class="envelope">
      <GameCard :card-id="match.me.envelope.suspect_id" size="xs" />
      <GameCard :card-id="match.me.envelope.weapon_id" size="xs" />
      <GameCard :card-id="match.me.envelope.room_id" size="xs" />
    </div>
  </div>
  <div v-if="away" class="banner banner--away" role="status">
    <SvIcon name="timer" />
    <span v-if="botPlaying">Um <strong>bot</strong> jogou por você enquanto esteve fora.</span>
    <span v-else
      >Você foi marcado como <strong>ausente</strong> e seus turnos estão sendo pulados.</span
    >
    <BaseButton size="sm" variant="primary" @click="match.send({ type: 'ReturnFromAway' })">{{
      botPlaying ? 'Retomar controle' : 'Voltar ao jogo'
    }}</BaseButton>
  </div>
</template>

<style scoped>
.banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-md);
  font-size: 14px;
}
.banner--out {
  border: 1px solid var(--accuse);
  background: color-mix(in srgb, var(--accuse) 14%, transparent);
}
.banner--away {
  border: 1px solid var(--warning);
  background: color-mix(in srgb, var(--warning) 12%, transparent);
}
.toggle {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  margin-left: auto;
  min-height: 36px;
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.envelope {
  display: flex;
  gap: var(--space-2);
  flex-basis: 100%;
  justify-content: flex-end;
}
</style>
