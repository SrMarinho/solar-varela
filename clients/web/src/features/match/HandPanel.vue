<script setup lang="ts">
import { computed, ref } from 'vue'

import EmptyState from '@/design-system/EmptyState.vue'
import GameCard from '@/design-system/GameCard.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()
const catalog = useCatalogStore()
/** Starts collapsed so the board gets the space; the header toggles it. */
const open = ref(false)
const hand = computed(() => match.me?.hand ?? [])
const publicCards = computed(() => match.view?.public_cards ?? [])
const mustShow = computed(() => new Set(match.affordances?.must_show_card?.options ?? []))
const locked = computed(() => match.turn?.state === 'aguardando_refutacao' && match.isMyTurn)

function tilt(index: number, total: number) {
  const mid = (total - 1) / 2
  return { '--r': `${(index - mid) * 4}deg`, '--y': `${Math.abs(index - mid) * 6}px` }
}
</script>

<template>
  <section class="hand" aria-labelledby="hand-title">
    <button
      class="hand__header"
      :aria-expanded="open"
      aria-controls="hand-body"
      @click="open = !open"
    >
      <h2 id="hand-title" class="label muted">Sua mão · {{ hand.length }} cartas</h2>
      <p v-if="open" class="body-sm subtle">Só você pode ver</p>
      <ul v-else class="chips" aria-label="Suas cartas">
        <li v-for="card in hand" :key="card" :class="`chip chip--${catalog.card(card).kind}`">
          {{ catalog.card(card).shortName }}
        </li>
      </ul>
      <SvIcon class="chevron" :name="open ? 'panel-collapse' : 'panel-expand'" :size="18" />
    </button>
    <div v-show="open" id="hand-body" class="hand__body">
      <ul v-if="hand.length" class="fan" data-testid="hand" :class="{ 'is-locked': locked }">
        <li v-for="(card, i) in hand" :key="card" :style="tilt(i, hand.length)">
          <GameCard
            :card-id="card"
            size="sm"
            :highlighted="mustShow.has(card)"
            :disabled="mustShow.size > 0 && !mustShow.has(card)"
          />
        </li>
      </ul>
      <EmptyState v-else image="no-cards" text="Você não tem cartas." />

      <div v-if="publicCards.length" class="public">
        <h3 class="label subtle">Cartas na mesa</h3>
        <ul>
          <li v-for="card in publicCards" :key="card"><GameCard :card-id="card" size="xs" /></li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
.hand {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  padding: var(--space-2) var(--space-4) 0;
  min-width: 0;
}
.hand {
  padding-bottom: var(--space-2);
}
.hand__header {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  width: 100%;
  min-height: 32px;
  padding: 0;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}
.hand__header:hover .label {
  color: var(--text);
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  min-width: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}
.chip {
  padding: 2px var(--space-2);
  border: 1px solid var(--border);
  border-left: 3px solid var(--chip, var(--border-strong));
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  color: var(--text);
  font-size: 12px;
  white-space: nowrap;
}
.chip--suspect {
  --chip: var(--accuse);
}
.chip--weapon {
  --chip: var(--text-muted);
}
.chip--room {
  --chip: var(--info);
}
.chevron {
  margin-left: auto;
  color: var(--text-muted);
}
.hand__body {
  display: flex;
  align-items: flex-end;
  gap: var(--space-5);
  min-width: 0;
}
.fan {
  list-style: none;
  margin: 0;
  padding: var(--space-6) 0 0;
  display: flex;
  justify-content: center;
  flex: 1;
  min-width: 0;
  overflow-x: auto;
}
.fan li {
  margin: 0 -10px;
  transform: rotate(var(--r)) translateY(var(--y));
  transform-origin: 50% 120%;
  transition: transform var(--dur-base) var(--ease-out);
}
.fan li:hover,
.fan li:focus-within {
  z-index: 2;
  transform: rotate(0) translateY(-14px) scale(1.12);
}
.fan.is-locked {
  opacity: 0.7;
}
.public h3 {
  margin-bottom: var(--space-2);
}
.public ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  gap: var(--space-2);
}
@media (max-width: 767px) {
  .fan li {
    margin: 0 -18px;
  }
  .public {
    display: none;
  }
}
</style>
