<script setup lang="ts">
import { computed } from 'vue'

import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

/**
 * Who is acting, shown as their character's card with their name below: the centre of
 * the action scenes (suggestion, refutation outcome, ability activation).
 */
const props = withDefaults(
  defineProps<{ playerId: string; size?: 'sm' | 'md' | 'lg'; label?: string }>(),
  { size: 'lg', label: undefined },
)

const match = useMatchStore()
const catalog = useCatalogStore()

const suspect = computed(() => match.playersById.get(props.playerId)?.suspect_id ?? null)
const name = computed(() =>
  props.playerId === match.myId ? 'Você' : match.playerName(props.playerId),
)
</script>

<template>
  <figure
    class="actor"
    :class="`actor--${size}`"
    :style="{ '--sc': catalog.suspectColor(suspect) }"
  >
    <span v-if="label" class="actor__label">{{ label }}</span>
    <div class="actor__card">
      <GameCard v-if="suspect" :card-id="suspect" :size="size" />
      <CardBack v-else :size="size" />
    </div>
    <figcaption class="actor__name">{{ name }}</figcaption>
  </figure>
</template>

<style scoped>
.actor {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  margin: 0;
}
.actor__label {
  color: rgb(243 239 230 / 0.75);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}
.actor__card {
  border-radius: var(--radius-card);
  animation: actor-glow 1.1s ease-in-out infinite alternate;
}
.actor__card :deep(.card) {
  border: 2px solid var(--sc);
}
.actor__name {
  max-width: 260px;
  overflow: hidden;
  color: color-mix(in srgb, var(--sc) 55%, #fff);
  font: 700 20px/1.2 var(--font-display);
  text-align: center;
  text-overflow: ellipsis;
  text-shadow: 0 2px 8px rgb(0 0 0 / 0.8);
  white-space: nowrap;
}
.actor--sm .actor__name {
  font-size: 15px;
}
@keyframes actor-glow {
  from {
    box-shadow: 0 0 14px color-mix(in srgb, var(--sc) 55%, transparent);
  }
  to {
    box-shadow: 0 0 38px var(--sc);
  }
}
:root[data-reduced-motion='true'] .actor__card {
  animation: none;
  box-shadow: 0 0 24px var(--sc);
}
/* Phones: the large card would push everything else off screen. */
@media (width < 640px) {
  .actor--lg :deep(.card) {
    --w: 130px;
  }
  .actor--md :deep(.card) {
    --w: 100px;
  }
  .actor__name {
    font-size: 15px;
  }
}
</style>
