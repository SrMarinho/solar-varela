<script setup lang="ts">
import { computed } from 'vue'

import { useCatalogStore } from '@/stores/catalog'

const props = withDefaults(
  defineProps<{
    suspectId: string | null | undefined
    size?: number
    active?: boolean
    dimmed?: boolean
    label?: string
  }>(),
  { size: 48 },
)

const catalog = useCatalogStore()
const card = computed(() => (props.suspectId ? catalog.card(props.suspectId) : null))
const initial = computed(() => card.value?.shortName.charAt(0) ?? '?')
</script>

<template>
  <span
    class="avatar"
    :class="{ 'is-active': active, 'is-dimmed': dimmed }"
    :style="{ '--size': `${size}px`, '--ring': catalog.suspectColor(suspectId) }"
    :role="label ? 'img' : undefined"
    :aria-label="label"
  >
    <img v-if="card" :src="card.image" alt="" draggable="false" />
    <span v-else class="avatar__empty" aria-hidden="true">{{ initial }}</span>
    <span v-if="suspectId" class="avatar__icon" aria-hidden="true">
      <img :src="`/assets/ui/icons/suspects/${suspectId}.svg`" alt="" />
    </span>
  </span>
</template>

<style scoped>
.avatar {
  position: relative;
  display: inline-block;
  flex: none;
  width: var(--size);
  height: var(--size);
  border-radius: var(--radius-full);
  corner-shape: round;
  box-shadow:
    0 0 0 2px var(--ring),
    0 0 0 4px var(--surface-1);
  background: var(--surface-3);
  transition: box-shadow var(--dur-base) var(--ease-out);
}
.avatar > img {
  width: 100%;
  height: 100%;
  border-radius: inherit;
  object-fit: cover;
  object-position: center 15%;
}
.avatar__empty {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  font-family: var(--font-display);
  color: var(--text-muted);
}
.avatar__icon {
  position: absolute;
  right: -4px;
  bottom: -4px;
  display: grid;
  place-items: center;
  width: calc(var(--size) * 0.42);
  height: calc(var(--size) * 0.42);
  min-width: 16px;
  min-height: 16px;
  border-radius: var(--radius-full);
  corner-shape: round;
  background: var(--ring);
  border: 2px solid var(--surface-1);
}
.avatar__icon img {
  width: 70%;
  height: 70%;
}
.is-active {
  box-shadow:
    0 0 0 2px var(--ring),
    0 0 0 4px var(--surface-1),
    0 0 0 6px var(--accent),
    0 0 18px rgb(212 175 106 / 0.35);
}
.is-dimmed {
  opacity: 0.45;
  filter: grayscale(0.7);
}
</style>
