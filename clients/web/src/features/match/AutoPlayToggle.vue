<script setup lang="ts">
import { computed } from 'vue'

import SvIcon from '@/design-system/SvIcon.vue'
import { useMatchStore } from '@/stores/match'

/** Hands the seat to a bot and back: lit while the bot plays, dimmed otherwise. */
const match = useMatchStore()

const on = computed(() => !!match.me?.controlled_by_bot)
const available = computed(() =>
  on.value ? !!match.affordances?.can_return_from_away : !!match.affordances?.can_hand_over_to_bot,
)

function toggle() {
  if (!available.value || match.sending) return
  void match.send({ type: on.value ? 'ReturnFromAway' : 'HandOverToBot' })
}
</script>

<template>
  <button
    v-if="on || available"
    class="auto"
    :class="{ 'is-on': on }"
    :aria-pressed="on"
    :aria-label="on ? 'Bot jogando por você. Retomar controle' : 'Deixar bot jogar'"
    :title="on ? 'Bot jogando por você — clique para retomar' : 'Deixar um bot jogar por você'"
    :disabled="!available"
    @click="toggle"
  >
    <SvIcon name="add-bot" :size="18" />
    <span>Auto</span>
  </button>
</template>

<style scoped>
.auto {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-full);
  background: transparent;
  color: var(--text-subtle);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  opacity: 0.6;
  cursor: pointer;
  transition:
    opacity var(--dur-base) var(--ease-out),
    color var(--dur-base) var(--ease-out),
    border-color var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out);
}
.auto:hover:not(:disabled) {
  opacity: 1;
  color: var(--text);
}
.auto:disabled {
  cursor: default;
}
.auto.is-on {
  opacity: 1;
  border-color: var(--accent);
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 10%, transparent);
  box-shadow: 0 0 12px color-mix(in srgb, var(--accent) 45%, transparent);
  text-shadow: 0 0 8px color-mix(in srgb, var(--accent) 60%, transparent);
  animation: glow 2.4s ease-in-out infinite;
}
@keyframes glow {
  50% {
    box-shadow: 0 0 20px color-mix(in srgb, var(--accent) 65%, transparent);
  }
}
@media (prefers-reduced-motion: reduce) {
  .auto.is-on {
    animation: none;
  }
}
</style>
