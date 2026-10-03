<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'

const props = withDefaults(defineProps<{ duration?: number; disabled?: boolean }>(), {
  duration: 1200,
})
const emit = defineEmits<{ complete: [] }>()

const progress = ref(0)
let frame = 0
let startedAt = 0

function start() {
  if (props.disabled || frame) return
  startedAt = performance.now()
  const tick = (now: number) => {
    progress.value = Math.min(1, (now - startedAt) / props.duration)
    if (progress.value >= 1) {
      stop(false)
      emit('complete')
      return
    }
    frame = requestAnimationFrame(tick)
  }
  frame = requestAnimationFrame(tick)
}

function stop(reset = true) {
  cancelAnimationFrame(frame)
  frame = 0
  if (reset) progress.value = 0
}

function onKeydown(event: KeyboardEvent) {
  if ((event.key === ' ' || event.key === 'Enter') && !event.repeat) {
    event.preventDefault()
    start()
  }
}

function onKeyup(event: KeyboardEvent) {
  if (event.key === ' ' || event.key === 'Enter') stop()
}

onBeforeUnmount(() => stop())
</script>

<template>
  <button
    type="button"
    class="hold"
    :aria-disabled="disabled || undefined"
    aria-describedby="hold-hint"
    @pointerdown.prevent="start"
    @pointerup="stop()"
    @pointerleave="stop()"
    @pointercancel="stop()"
    @keydown="onKeydown"
    @keyup="onKeyup"
    @contextmenu.prevent
  >
    <span class="hold__fill" :style="{ transform: `scaleX(${progress})` }" aria-hidden="true" />
    <span class="hold__label"><slot /></span>
    <span id="hold-hint" class="sr-only"
      >Pressione e segure por {{ (duration / 1000).toFixed(1) }} segundos para confirmar.</span
    >
  </button>
</template>

<style scoped>
.hold {
  position: relative;
  min-height: 52px;
  min-width: 240px;
  padding: 0 var(--space-6);
  border: 1px solid var(--accuse);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--accuse) 30%, transparent);
  color: var(--on-accuse);
  font-weight: 700;
  font-size: 17px;
  overflow: hidden;
  cursor: pointer;
  user-select: none;
  touch-action: none;
}
.hold[aria-disabled] {
  opacity: 0.45;
  cursor: not-allowed;
}
.hold__fill {
  position: absolute;
  inset: 0;
  background: var(--accuse);
  transform-origin: left center;
}
.hold__label {
  position: relative;
}
</style>
