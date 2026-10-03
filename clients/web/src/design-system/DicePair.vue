<script setup lang="ts">
import { gsap } from 'gsap'
import { onBeforeUnmount, ref, watch } from 'vue'

import { useAnimationStore } from '@/stores/animation'
import { usePreferencesStore } from '@/stores/preferences'

const props = defineProps<{ dice: number[] | null | undefined }>()

const animation = useAnimationStore()
const preferences = usePreferencesStore()
const shown = ref<number[]>(props.dice ?? [1, 1])
const rolling = ref(false)
const root = ref<HTMLElement | null>(null)

watch(
  () => props.dice,
  (value) => {
    if (!rolling.value && value) shown.value = value
  },
)

const off = animation.on('DiceRolled', async (event) => {
  const final = event.data.dice as number[]
  if (preferences.reducedMotion || !root.value) {
    shown.value = final
    return
  }
  rolling.value = true
  const faces = root.value.querySelectorAll('.die')
  const timer = window.setInterval(() => {
    shown.value = [1 + Math.floor(Math.random() * 6), 1 + Math.floor(Math.random() * 6)]
  }, 70)
  await gsap
    .timeline()
    .fromTo(
      faces,
      { rotate: -25, y: -6 },
      { rotate: 0, y: 0, duration: 0.6, ease: 'power3.out', stagger: 0.05 },
    )
    .then()
  window.clearInterval(timer)
  shown.value = final
  rolling.value = false
})
onBeforeUnmount(off)
</script>

<template>
  <div
    ref="root"
    class="dice"
    :class="{ 'is-idle': !dice && !rolling }"
    role="img"
    :aria-label="
      dice
        ? `Dados: ${dice[0]} e ${dice[1]}, total ${dice[0]! + dice[1]!}`
        : 'Dados ainda não rolados'
    "
  >
    <img
      v-for="(value, index) in shown"
      :key="index"
      class="die"
      :src="`/assets/ui/dice/face-${value}-dark.svg`"
      alt=""
      width="44"
      height="44"
    />
    <span v-if="dice && !rolling" class="dice__total" aria-hidden="true">
      <strong>{{ dice[0]! + dice[1]! }}</strong> passos
    </span>
  </div>
</template>

<style scoped>
.dice {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}
.die {
  width: 44px;
  height: 44px;
}
.is-idle .die {
  opacity: 0.4;
}
.dice__total {
  margin-left: var(--space-2);
  font-family: var(--font-display);
  font-size: 20px;
  color: var(--text-muted);
  white-space: nowrap;
}
.dice__total strong {
  font-size: 28px;
  color: var(--text);
}
</style>
