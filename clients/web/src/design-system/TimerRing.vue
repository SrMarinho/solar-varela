<script setup lang="ts">
import { computed } from 'vue'

import { useCountdown } from '@/composables/useCountdown'

const props = withDefaults(
  defineProps<{ deadline: number | null | undefined; total?: number | null; size?: number }>(),
  { size: 44, total: 90 },
)

const { remaining, level, label } = useCountdown(() => props.deadline)
const radius = computed(() => props.size / 2 - 3)
const circumference = computed(() => 2 * Math.PI * radius.value)
const fraction = computed(() => {
  if (remaining.value == null || !props.total) return 1
  return Math.min(1, remaining.value / props.total)
})
</script>

<template>
  <span
    class="timer"
    :class="`timer--${level}`"
    role="timer"
    :aria-label="
      remaining == null ? 'Sem limite de tempo' : `${Math.ceil(remaining)} segundos restantes`
    "
  >
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <circle class="track" :cx="size / 2" :cy="size / 2" :r="radius" />
      <circle
        class="bar"
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="circumference * (1 - fraction)"
      />
    </svg>
    <span class="timer__label mono">{{ label }}</span>
  </span>
</template>

<style scoped>
.timer {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--text);
}
svg {
  transform: rotate(-90deg);
}
.track {
  fill: none;
  stroke: var(--border);
  stroke-width: 3;
}
.bar {
  fill: none;
  stroke: var(--accent);
  stroke-width: 3;
  stroke-linecap: square;
  transition:
    stroke-dashoffset 250ms linear,
    stroke var(--dur-base);
}
.timer--alerta .bar {
  stroke: var(--warning);
}
.timer--critico .bar {
  stroke: var(--warning);
  animation: pulse 700ms ease-in-out infinite;
}
.timer--critico .timer__label {
  color: var(--warning);
}
.timer--pausado .bar {
  stroke: var(--border-strong);
}
@keyframes pulse {
  50% {
    opacity: 0.35;
  }
}
</style>
