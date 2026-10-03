<script setup lang="ts">
import { useToastStore } from '@/stores/toasts'

import SvIcon from './SvIcon.vue'

const toasts = useToastStore()
const ICON = { info: 'info', sucesso: 'success', alerta: 'warning', erro: 'error' } as const
</script>

<template>
  <div class="toasts" aria-live="polite" aria-relevant="additions">
    <TransitionGroup name="toast">
      <div
        v-for="toast in toasts.items"
        :key="toast.id"
        class="toast"
        :class="`toast--${toast.kind}`"
        role="status"
      >
        <SvIcon :name="ICON[toast.kind]" :size="20" />
        <span>{{ toast.text }}</span>
        <button class="toast__close" aria-label="Dispensar" @click="toasts.dismiss(toast.id)">
          <SvIcon name="close" :size="16" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toasts {
  position: fixed;
  z-index: 90;
  top: var(--space-4);
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  width: min(440px, calc(100vw - 32px));
  pointer-events: none;
}
.toast {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-3) var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
  border-left: 3px solid var(--info);
  box-shadow: var(--shadow-2);
  font-size: 14px;
  line-height: 20px;
  pointer-events: auto;
}
.toast span {
  flex: 1;
}
.toast--sucesso {
  border-left-color: var(--success);
}
.toast--alerta {
  border-left-color: var(--warning);
}
.toast--erro {
  border-left-color: var(--danger);
}
.toast--info {
  border-left-color: var(--accent);
}
.toast__close {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.toast-enter-active,
.toast-leave-active {
  transition:
    opacity var(--dur-base) var(--ease-out),
    transform var(--dur-base) var(--ease-out);
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
