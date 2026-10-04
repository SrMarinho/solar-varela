<script setup lang="ts">
import { onKeyStroke, useBreakpoints } from '@vueuse/core'
import { computed } from 'vue'

import GameCard from '@/design-system/GameCard.vue'
import { useMatchStore } from '@/stores/match'

/**
 * The hand floats over the bottom of the board, fanned like cards held by the player.
 * It has no panel of its own: the toggle lives next to the dice in the action bar.
 */
const open = defineModel<boolean>('open', { default: false })

const match = useMatchStore()
const narrow = useBreakpoints({ tablet: 768 }).smaller('tablet')
const hand = computed(() => match.me?.hand ?? [])
const publicCards = computed(() => match.view?.public_cards ?? [])
const mustShow = computed(() => new Set(match.affordances?.must_show_card?.options ?? []))
const locked = computed(() => match.turn?.state === 'aguardando_refutacao' && match.isMyTurn)

onKeyStroke('Escape', () => (open.value = false))

function tilt(index: number, total: number) {
  const offset = index - (total - 1) / 2
  return {
    '--r': `${offset * 6}deg`,
    '--y': `${offset * offset * 5}px`,
    '--i': index,
  }
}
</script>

<template>
  <Transition name="hand">
    <section v-show="open" id="hand" class="hand" aria-label="Sua mão">
      <ul
        v-if="hand.length"
        class="fan"
        data-testid="hand"
        :class="{ 'is-locked': locked, 'is-narrow': narrow }"
      >
        <li v-for="(card, i) in hand" :key="card" :style="tilt(i, hand.length)">
          <GameCard
            :card-id="card"
            :size="narrow ? 'sm' : 'md'"
            :highlighted="mustShow.has(card)"
            :disabled="mustShow.size > 0 && !mustShow.has(card)"
          />
        </li>
      </ul>
      <p v-else class="empty body-sm">Você não tem cartas.</p>

      <div v-if="publicCards.length" class="table">
        <span class="label">Na mesa</span>
        <ul>
          <li v-for="card in publicCards" :key="card"><GameCard :card-id="card" size="xs" /></li>
        </ul>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
/* Clicks pass through the empty space so the board stays usable around the cards. */
.hand {
  position: absolute;
  inset: auto 0 0;
  z-index: 5;
  display: flex;
  justify-content: center;
  align-items: flex-end;
  pointer-events: none;
}
.fan {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  justify-content: center;
  /* The bottom of the cards sinks below the edge, as if held from below. */
  transform: translateY(8%);
}
.fan li {
  margin: 0 -14px;
  pointer-events: auto;
  transform: translateY(var(--y)) rotate(var(--r));
  transform-origin: 50% 100%;
  transition: transform var(--dur-base) var(--ease-out);
}
.fan li :deep(.card) {
  box-shadow:
    0 10px 24px rgb(0 0 0 / 0.45),
    0 2px 6px rgb(0 0 0 / 0.35);
}
.fan li:hover,
.fan li:focus-within {
  z-index: 2;
  transform: translateY(-26%) rotate(0) scale(1.08);
}
.fan.is-narrow li {
  margin: 0 -20px;
}
.fan.is-locked {
  opacity: 0.7;
}
.empty {
  margin: 0 0 var(--space-4);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-full);
  background: color-mix(in srgb, var(--surface-2) 80%, transparent);
  backdrop-filter: blur(8px);
  pointer-events: auto;
}
.table {
  position: absolute;
  left: var(--space-2);
  bottom: var(--space-2);
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  pointer-events: auto;
}
.table .label {
  align-self: flex-start;
  padding: 0 var(--space-2);
  border-radius: var(--radius-full);
  background: color-mix(in srgb, var(--surface-2) 80%, transparent);
  color: var(--text-muted);
}
.table ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  gap: var(--space-1);
}

/* Cards rise from below, one after the other. */
.hand-enter-active li,
.hand-leave-active li {
  transition:
    transform 320ms var(--ease-out) calc(var(--i) * 35ms),
    opacity 220ms ease calc(var(--i) * 35ms);
}
.hand-enter-active,
.hand-leave-active {
  transition: opacity 320ms;
}
.hand-enter-from li,
.hand-leave-to li {
  opacity: 0;
  transform: translateY(110%) rotate(0);
}
.hand-enter-from .table,
.hand-leave-to .table {
  opacity: 0;
}
.table {
  transition: opacity 220ms;
}
@media (prefers-reduced-motion: reduce) {
  .hand-enter-active li,
  .hand-leave-active li {
    transition: opacity 120ms;
  }
}
@media (max-width: 767px) {
  .table {
    display: none;
  }
}
</style>
