<script setup lang="ts">
import {
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from 'reka-ui'

import SvIcon from './SvIcon.vue'

withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    dismissible?: boolean
    tone?: 'default' | 'dark'
    width?: string
  }>(),
  { dismissible: true, tone: 'default', width: '720px' },
)
const emit = defineEmits<{ 'update:open': [boolean] }>()
</script>

<template>
  <DialogRoot :open="open" @update:open="(v: boolean) => dismissible && emit('update:open', v)">
    <DialogPortal>
      <DialogOverlay class="overlay" :class="`overlay--${tone}`" />
      <DialogContent
        class="modal"
        :class="`modal--${tone}`"
        :style="{ '--modal-width': width }"
        @escape-key-down="(e: KeyboardEvent) => !dismissible && e.preventDefault()"
        @pointer-down-outside="(e: Event) => !dismissible && e.preventDefault()"
        @interact-outside="(e: Event) => !dismissible && e.preventDefault()"
      >
        <header class="modal__header">
          <div>
            <DialogTitle class="heading">{{ title }}</DialogTitle>
            <DialogDescription v-if="description" class="body-sm muted">{{
              description
            }}</DialogDescription>
          </div>
          <DialogClose v-if="dismissible" class="modal__close" aria-label="Fechar">
            <SvIcon name="close" />
          </DialogClose>
        </header>
        <div class="modal__body">
          <slot />
        </div>
        <footer v-if="$slots.footer" class="modal__footer">
          <slot name="footer" />
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style>
.overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: var(--scrim);
  backdrop-filter: blur(6px);
  animation: fade var(--dur-base) var(--ease-out);
}
.overlay--dark {
  background: radial-gradient(circle at 50% 40%, rgb(30 33 40 / 0.35), rgb(5 6 8 / 0.8) 70%);
}
.modal {
  position: fixed;
  z-index: 61;
  left: 50%;
  top: 50%;
  width: min(var(--modal-width), calc(100vw - 32px));
  max-height: calc(100dvh - 48px);
  display: flex;
  flex-direction: column;
  transform: translate(-50%, -50%);
  /* Slightly see-through glass: the board stays visible behind the dialog. */
  background: color-mix(in srgb, var(--surface-2) 88%, transparent);
  backdrop-filter: blur(16px) saturate(1.1);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-3);
  animation: pop var(--dur-slow) var(--ease-out);
}
.modal--dark {
  background: color-mix(in srgb, var(--bg) 86%, transparent);
  border-color: var(--border-strong);
}
.modal__header {
  display: flex;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-5) var(--space-5) var(--space-3);
}
.modal__close {
  display: grid;
  place-items: center;
  width: var(--touch);
  height: var(--touch);
  margin: -8px -8px 0 0;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.modal__close:hover {
  background: var(--surface-3);
  color: var(--text);
}
.modal__body {
  padding: var(--space-2) var(--space-5) var(--space-5);
  overflow: auto;
}
.modal__footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-5);
  border-top: 1px solid var(--border);
}
@media (max-width: 767px) {
  .modal {
    top: auto;
    bottom: 0;
    left: 0;
    width: 100%;
    max-height: 92dvh;
    transform: none;
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
    animation: sheet var(--dur-slow) var(--ease-out);
  }
}
@keyframes fade {
  from {
    opacity: 0;
  }
}
@keyframes pop {
  from {
    opacity: 0;
    transform: translate(-50%, -50%) scale(0.98);
  }
}
@keyframes sheet {
  from {
    transform: translateY(40px);
    opacity: 0;
  }
}
</style>
