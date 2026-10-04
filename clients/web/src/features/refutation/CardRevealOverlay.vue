<script setup lang="ts">
import { gsap } from 'gsap'
import { nextTick, onBeforeUnmount, ref } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import { useAnimationStore } from '@/stores/animation'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

/** The suggester sees the shown card with a 3D flip (GDD 6.2 — Refutação). */
const match = useMatchStore()
const animation = useAnimationStore()
const preferences = usePreferencesStore()

const open = ref(false)
const card = ref<string | null>(null)
const from = ref<string | null>(null)
const flipper = ref<HTMLElement | null>(null)
let resolveClose: (() => void) | null = null

const off = animation.on('CardRevealed', async (event) => {
  if (event.data.suggester_id !== match.myId) return
  // A bot playing my seat (or a match already over) must not pause the queue on a
  // modal nobody asked for; the card still lands in the log and the notebook.
  if (match.me?.controlled_by_bot || match.view?.phase !== 'em_andamento') return
  card.value = event.data.card_id as string
  from.value = event.data.refuter_id as string
  open.value = true
  await nextTick()
  if (flipper.value && !preferences.reducedMotion) {
    await gsap
      .timeline()
      .fromTo(
        flipper.value,
        { rotateY: 180 },
        { rotateY: 0, duration: 0.42, ease: 'power2.out', delay: 0.15 },
      )
      .fromTo(
        flipper.value.querySelector('.shine'),
        { xPercent: -120 },
        { xPercent: 120, duration: 0.5 },
        '-=0.1',
      )
      .then()
  }
  // Keep the queue paused until the player acknowledges (decision-relevant).
  await new Promise<void>((resolve) => (resolveClose = resolve))
})
const offSkip = animation.onSkip(() => close())
onBeforeUnmount(() => {
  off()
  offSkip()
  resolveClose?.()
})

function close() {
  open.value = false
  resolveClose?.()
  resolveClose = null
}
</script>

<template>
  <AppModal
    :open="open"
    title="Uma pista foi revelada"
    :description="from ? `${match.playerName(from)} mostrou uma carta para você` : ''"
    width="420px"
    tone="dark"
    @update:open="(v) => !v && close()"
  >
    <div class="stage">
      <div ref="flipper" class="flipper">
        <div class="face front">
          <GameCard v-if="card" :card-id="card" size="lg" highlighted scene />
          <span class="shine" aria-hidden="true" />
        </div>
        <div class="face back"><CardBack size="lg" /></div>
      </div>
      <p class="body-sm muted">Somente você pode ver esta carta. Ela foi anotada no seu bloco.</p>
    </div>
    <template #footer>
      <BaseButton variant="primary" block @click="close">Registrar e continuar</BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-4);
  perspective: 900px;
}
.flipper {
  position: relative;
  transform-style: preserve-3d;
}
.face {
  backface-visibility: hidden;
  position: relative;
  overflow: hidden;
  border-radius: var(--radius-md);
}
.back {
  position: absolute;
  inset: 0;
  transform: rotateY(180deg);
}
.shine {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    105deg,
    transparent 35%,
    rgb(255 255 255 / 0.28) 50%,
    transparent 65%
  );
  pointer-events: none;
  transform: translateX(-120%);
}
</style>
