<script setup lang="ts">
import { TooltipContent, TooltipPortal, TooltipRoot, TooltipTrigger } from 'reka-ui'
import { computed, useId } from 'vue'

import SvIcon, { type IconName } from './SvIcon.vue'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'accuse'
    size?: 'md' | 'sm' | 'lg'
    icon?: IconName
    loading?: boolean
    disabled?: boolean
    /** Why the action is unavailable (from the server affordance). */
    reason?: string | null
    type?: 'button' | 'submit'
    block?: boolean
    tutorial?: string
  }>(),
  { variant: 'secondary', size: 'md', type: 'button' },
)

const emit = defineEmits<{ click: [MouseEvent] }>()
const reasonId = useId()
const inactive = computed(() => props.disabled || props.loading)

function onClick(event: MouseEvent) {
  if (inactive.value) {
    event.preventDefault()
    return
  }
  emit('click', event)
}
</script>

<template>
  <TooltipRoot :disabled="!(disabled && reason)" :delay-duration="250">
    <TooltipTrigger as-child>
      <button
        :type="type"
        class="btn"
        :class="[`btn--${variant}`, `btn--${size}`, { 'btn--block': block, 'is-loading': loading }]"
        :aria-disabled="inactive || undefined"
        :aria-busy="loading || undefined"
        :aria-describedby="disabled && reason ? reasonId : undefined"
        :data-tutorial="tutorial"
        @click="onClick"
      >
        <SvIcon v-if="loading" name="spinner" :size="20" />
        <SvIcon v-else-if="icon" :name="icon" :size="20" />
        <span class="btn__label"><slot /></span>
        <span v-if="disabled && reason" :id="reasonId" class="sr-only">{{ reason }}</span>
      </button>
    </TooltipTrigger>
    <TooltipPortal>
      <TooltipContent class="tooltip" side="top" :side-offset="6">{{ reason }}</TooltipContent>
    </TooltipPortal>
  </TooltipRoot>
</template>

<style scoped>
.btn {
  --btn-bg: transparent;
  --btn-fg: var(--text);
  --btn-border: var(--border-strong);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  min-height: var(--touch);
  padding: 0 var(--space-5);
  border-radius: var(--radius-md);
  border: 1px solid var(--btn-border);
  background: var(--btn-bg);
  color: var(--btn-fg);
  font-weight: 600;
  font-size: 15px;
  letter-spacing: 0.01em;
  cursor: pointer;
  user-select: none;
  transition:
    background var(--dur-fast) var(--ease-out),
    border-color var(--dur-fast) var(--ease-out),
    transform var(--dur-fast) var(--ease-out),
    box-shadow var(--dur-fast) var(--ease-out);
}
.btn--block {
  width: 100%;
}
.btn--sm {
  min-height: 36px;
  padding: 0 var(--space-3);
  font-size: 14px;
}
.btn--lg {
  min-height: 52px;
  padding: 0 var(--space-6);
  font-size: 17px;
}
.btn--primary {
  --btn-bg: var(--accent);
  --btn-fg: var(--on-accent);
  --btn-border: var(--accent);
}
.btn--primary:hover:not([aria-disabled]) {
  --btn-bg: var(--accent-hover);
  --btn-border: var(--accent-hover);
}
.btn--secondary:hover:not([aria-disabled]) {
  --btn-bg: var(--surface-3);
}
.btn--ghost {
  --btn-border: transparent;
  padding: 0 var(--space-3);
}
.btn--ghost:hover:not([aria-disabled]) {
  --btn-bg: var(--surface-3);
}
.btn--accuse {
  --btn-bg: var(--accuse);
  --btn-fg: var(--on-accuse);
  --btn-border: var(--accuse);
}
.btn--accuse:hover:not([aria-disabled]) {
  filter: brightness(1.08);
}
.btn:active:not([aria-disabled]) {
  transform: translateY(1px) scale(0.99);
}
.btn[aria-disabled] {
  cursor: not-allowed;
  opacity: 0.45;
}
.btn.is-loading {
  cursor: progress;
  opacity: 0.8;
}
.btn__label:empty {
  display: none;
}
</style>

<style>
.tooltip {
  max-width: 280px;
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  border: 1px solid var(--border-strong);
  color: var(--text);
  font-size: 13px;
  line-height: 18px;
  box-shadow: var(--shadow-2);
  z-index: 80;
}
</style>
