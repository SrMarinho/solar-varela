<script setup lang="ts">
import { gsap } from 'gsap'
import { nextTick, onBeforeUnmount, ref } from 'vue'

import CardBack from '@/design-system/CardBack.vue'
import { useAnimationStore } from '@/stores/animation'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

/** Short, skippable setup animation (GDD 6.2 — Preparação, ≤ 3 s). */
const animation = useAnimationStore()
const preferences = usePreferencesStore()
const match = useMatchStore()
const visible = ref(false)
const root = ref<HTMLElement | null>(null)
let timeline: gsap.core.Timeline | null = null
let done: (() => void) | null = null

const off = animation.on('MatchStarted', async () => {
  visible.value = true
  await nextTick()
  await new Promise<void>((resolve) => {
    done = resolve
    if (preferences.reducedMotion || !root.value) {
      window.setTimeout(finish, 1200)
      return
    }
    const q = gsap.utils.selector(root.value)
    timeline = gsap
      .timeline({ onComplete: finish })
      .from(q('.envelope'), { opacity: 0, scale: 0.9, duration: 0.4 })
      .from(q('.to-envelope'), { y: 160, opacity: 0, stagger: 0.15, duration: 0.35 }, '-=0.1')
      .from(q('.fan-card'), { y: 200, opacity: 0, rotate: 0, stagger: 0.06, duration: 0.3 })
      .to({}, { duration: 0.8 })
  })
})
const offSkip = animation.onSkip(finish)
onBeforeUnmount(() => {
  off()
  offSkip()
  timeline?.kill()
  done?.()
})

function finish() {
  timeline?.kill()
  timeline = null
  visible.value = false
  done?.()
  done = null
}
</script>

<template>
  <Transition name="fade">
    <div
      v-if="visible"
      ref="root"
      class="setup"
      role="dialog"
      aria-label="Preparando a partida"
      @click="finish"
    >
      <div class="envelope">
        <img src="/assets/envelope/closed.webp" alt="" />
        <div class="envelope__cards">
          <CardBack v-for="i in 3" :key="i" size="xs" class="to-envelope" />
        </div>
      </div>
      <div class="fan">
        <CardBack
          v-for="(c, i) in match.me?.hand ?? []"
          :key="c"
          size="sm"
          class="fan-card"
          :style="{ '--r': `${(i - ((match.me?.hand.length ?? 1) - 1) / 2) * 6}deg` }"
        />
      </div>
      <p class="heading">Você recebeu {{ match.me?.hand.length ?? 0 }} cartas</p>
      <p class="body-sm muted">Toque ou pressione Esc para pular</p>
    </div>
  </Transition>
</template>

<style scoped>
.setup {
  position: fixed;
  inset: 0;
  z-index: 70;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-5);
  background: radial-gradient(circle at 50% 40%, rgb(30 33 40 / 0.72), rgb(5 6 8 / 0.9) 70%);
  cursor: pointer;
}
.envelope {
  position: relative;
  width: min(300px, 60vw);
}
.envelope__cards {
  position: absolute;
  inset: 0;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: var(--space-2);
}
.fan {
  display: flex;
}
.fan-card {
  margin: 0 -14px;
  transform: rotate(var(--r));
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--dur-slow) var(--ease-out);
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
