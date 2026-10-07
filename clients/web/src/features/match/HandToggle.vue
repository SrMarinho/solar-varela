<script setup lang="ts">
import SvIcon from '@/design-system/SvIcon.vue'
import { useMatchStore } from '@/stores/match'

/** Opens the hand. ``compact`` drops the label so it fits in a corner of the board. */
defineProps<{ open: boolean; compact?: boolean; tutorial?: string }>()

const match = useMatchStore()
</script>

<template>
  <button
    class="hand-toggle"
    :class="{ 'is-open': open, 'is-compact': compact }"
    :aria-expanded="open"
    aria-controls="hand"
    :aria-label="`Sua mão · ${match.me?.hand.length ?? 0} cartas`"
    :title="open ? 'Guardar cartas' : 'Ver suas cartas'"
    :data-tutorial="tutorial"
  >
    <SvIcon name="show-card" :size="18" />
    <span v-if="!compact">Cartas</span>
    <span class="count">{{ match.me?.hand.length ?? 0 }}</span>
  </button>
</template>

<style scoped>
.hand-toggle {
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
.is-compact {
  position: relative;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  corner-shape: round;
  box-shadow: var(--shadow-2);
}
.is-compact .count {
  position: absolute;
  top: -4px;
  right: -4px;
  background: var(--accent);
  color: var(--bg);
}
@media (pointer: coarse) {
  .hand-toggle {
    height: 44px;
  }
  .is-compact {
    width: 44px;
  }
}
</style>
