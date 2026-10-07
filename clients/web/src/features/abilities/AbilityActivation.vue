<script setup lang="ts">
import { gsap } from 'gsap'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

import type { EventView } from '@/api/types'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

import ActorCard from '@/features/common/ActorCard.vue'

import AbilityCard from './AbilityCard.vue'

/**
 * Anyone's ability, announced to the whole table like a trading-card activation: the card
 * spins in between the character cards of who activated it and of the target, a glow bursts
 * behind it and the screen shakes, and a banner says who activated what (and on whom). It waits its turn in the presentation queue and closes by itself; a click or Esc
 * cuts it short.
 */
const animation = useAnimationStore()
const match = useMatchStore()
const catalog = useCatalogStore()
const preferences = usePreferencesStore()

interface Scene {
  playerId: string
  abilityId: string
  targetId: string | null
}

const TONE: Record<string, string> = {
  investigacao: 'var(--info)',
  movimento: 'var(--success, #4fb286)',
  palpite: 'var(--accent)',
  defesa: 'var(--danger)',
  intuicao: '#9a6bc4',
}

const scene = ref<Scene | null>(null)
const root = ref<HTMLElement | null>(null)
let timeline: gsap.core.Timeline | null = null
let release: (() => void) | null = null
let timer = 0

const ability = computed(() => (scene.value ? catalog.ability(scene.value.abilityId) : null))
const tone = computed(() => TONE[ability.value?.category ?? ''] ?? 'var(--accent)')
const who = computed(() => match.playerName(scene.value?.playerId))
const suspect = computed(() =>
  scene.value ? (match.playersById.get(scene.value.playerId)?.suspect_id ?? null) : null,
)
const target = computed(() =>
  scene.value?.targetId ? match.playerName(scene.value.targetId) : null,
)

const offUsed = animation.on('AbilityUsed', (e: EventView) =>
  play({
    playerId: String(e.data.player_id),
    abilityId: String(e.data.ability_id),
    targetId: e.data.target_player_id ? String(e.data.target_player_id) : null,
  }),
)
const offSkip = animation.onSkip(() => timeline?.progress(1))
onBeforeUnmount(() => {
  offUsed()
  offSkip()
  close()
})

async function play(next: Scene) {
  scene.value = next
  await nextTick()
  await new Promise<void>((resolve) => {
    release = resolve
    if (preferences.reducedMotion || !root.value) {
      timer = window.setTimeout(close, 1600)
      return
    }
    const q = gsap.utils.selector(root.value)
    const tl = gsap.timeline({ onComplete: close })
    timeline = tl
    tl.from(root.value, { opacity: 0, duration: 0.15 })
      .from(q('.act__rays'), { scale: 0.2, opacity: 0, duration: 0.5, ease: 'power2.out' }, 0)
      // Who activated steps in from the left; the target, if any, from the right.
      .from(
        q('.act__actor:not(.act__actor--target)'),
        { x: -220, rotation: -6, opacity: 0, duration: 0.4, ease: 'back.out(1.4)' },
        0.05,
      )
      .from(
        q('.act__actor--target'),
        { x: 220, rotation: 6, opacity: 0, duration: 0.4, ease: 'back.out(1.4)' },
        0.25,
      )
      // The card spins in from below, overshoots and slams down.
      .fromTo(
        q('.act__card'),
        { y: 320, scale: 0.3, rotateY: -720, opacity: 0 },
        { y: 0, scale: 1.15, rotateY: 0, opacity: 1, duration: 0.8, ease: 'power3.out' },
        0.05,
      )
      .to(q('.act__card'), { scale: 1, duration: 0.14, ease: 'power2.in' })
      // Impact: a soft glow in the ability's colour (no white flash), a shockwave ring
      // and the whole screen shaking.
      .fromTo(q('.act__flash'), { opacity: 0.55 }, { opacity: 0, duration: 0.6 }, '>')
      .fromTo(
        q('.act__ring'),
        { scale: 0.4, opacity: 1 },
        { scale: 3.2, opacity: 0, duration: 0.7, ease: 'power2.out' },
        '<',
      )
      .to(q('.act__shake'), { x: 12, duration: 0.04, yoyo: true, repeat: 7 }, '<')
      .set(q('.act__shake'), { x: 0 })
      // The banner slashes across the screen.
      .fromTo(
        q('.act__banner'),
        { xPercent: -130, skewX: -25 },
        { xPercent: 0, skewX: 0, duration: 0.35, ease: 'back.out(1.6)' },
        '-=0.25',
      )
      .from(
        q('.act__shout'),
        { scale: 2.6, opacity: 0, duration: 0.3, ease: 'back.out(2)' },
        '<0.1',
      )
      .from(q('.act__who'), { y: 14, opacity: 0, duration: 0.25 }, '<0.15')
      // Held long enough to read, then everything is swept away.
      .to(
        q('.act__card'),
        { scale: 0.5, y: -80, opacity: 0, duration: 0.35, ease: 'power2.in' },
        '+=1.5',
      )
      .to(q('.act__banner'), { xPercent: 130, opacity: 0, duration: 0.3, ease: 'power2.in' }, '<')
      .to(root.value, { opacity: 0, duration: 0.25 })
  })
}

function close() {
  window.clearTimeout(timer)
  timeline?.kill()
  timeline = null
  scene.value = null
  release?.()
  release = null
}
</script>

<template>
  <div
    v-if="scene && ability"
    ref="root"
    class="act"
    :style="{ '--tone': tone, '--sc': catalog.suspectColor(suspect) }"
    role="status"
    aria-live="assertive"
    @click="close"
  >
    <div class="act__shake">
      <div class="act__rays" aria-hidden="true" />
      <div class="act__ring" aria-hidden="true" />
      <div class="act__row">
        <ActorCard class="act__actor" :player-id="scene.playerId" size="md" label="ativou" />
        <div class="act__stage">
          <div class="act__card">
            <AbilityCard :ability-id="scene.abilityId" />
          </div>
        </div>
        <ActorCard
          v-if="scene.targetId"
          class="act__actor act__actor--target"
          :player-id="scene.targetId"
          size="sm"
          label="em"
        />
      </div>
      <div class="act__banner">
        <span class="act__shout">Ativação!</span>
        <p class="act__who">
          <span>
            <strong>{{ who }}</strong> ativou
            <strong class="act__name">{{ ability.name }}</strong>
            <template v-if="target">
              em <strong>{{ target }}</strong></template
            >
          </span>
        </p>
      </div>
    </div>
    <div class="act__flash" aria-hidden="true" />
  </div>
</template>

<style scoped>
.act {
  position: fixed;
  inset: 0;
  z-index: 74;
  overflow: hidden;
  background: radial-gradient(
    circle at 50% 42%,
    color-mix(in srgb, var(--tone) 30%, rgb(10 10 14 / 0.75)),
    rgb(4 4 6 / 0.94) 68%
  );
  color: #f3efe6;
  cursor: pointer;
}
.act__shake {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-5, 24px);
  padding: var(--space-4);
}
/* Light rays spinning behind the card, in the ability's colour. */
.act__rays {
  position: absolute;
  left: 50%;
  top: 42%;
  width: 170vmax;
  aspect-ratio: 1;
  translate: -50% -50%;
  background: repeating-conic-gradient(
    from 0deg,
    color-mix(in srgb, var(--tone) 34%, transparent) 0deg 6deg,
    transparent 6deg 18deg
  );
  mask-image: radial-gradient(circle, #000 0, #000 18%, transparent 55%);
  animation: act-spin 9s linear infinite;
  pointer-events: none;
}
.act__ring {
  position: absolute;
  left: 50%;
  top: 42%;
  width: 260px;
  aspect-ratio: 1;
  margin: -130px 0 0 -130px;
  border: 6px solid var(--tone);
  border-radius: 50%;
  box-shadow:
    0 0 40px var(--tone),
    inset 0 0 40px var(--tone);
  opacity: 0;
  pointer-events: none;
}
.act__stage {
  position: relative;
  perspective: 1200px;
}
.act__card {
  width: min(260px, 64vw);
  border-radius: var(--radius-md);
  animation: act-glow 0.9s ease-in-out infinite alternate;
  transform-style: preserve-3d;
}
.act__banner {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  width: 100vw;
  padding: 12px var(--space-4) 14px;
  background: linear-gradient(
    90deg,
    transparent,
    color-mix(in srgb, var(--tone) 55%, #0c0b10) 18%,
    color-mix(in srgb, var(--tone) 55%, #0c0b10) 82%,
    transparent
  );
  border-block: 2px solid color-mix(in srgb, var(--tone) 80%, #fff);
  text-align: center;
}
.act__shout {
  font: 700 clamp(34px, 7vw, 64px) / 1 var(--font-display);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #fff;
  text-shadow:
    0 0 18px var(--tone),
    0 0 4px #fff,
    3px 3px 0 rgb(0 0 0 / 0.6);
}
.act__who {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font-size: clamp(14px, 2.4vw, 18px);
}
.act__name {
  color: #fff;
  text-decoration: underline 2px var(--tone);
  text-underline-offset: 4px;
}
.act__row {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(16px, 4vw, 48px);
}
/* Phones: no room beside the ability card; the banner still names who and whom. */
@media (width < 640px) {
  .act__actor {
    display: none;
  }
}
.act__flash {
  position: absolute;
  inset: 0;
  background: radial-gradient(
    circle at 50% 42%,
    color-mix(in srgb, var(--tone) 70%, transparent),
    transparent 45%
  );
  opacity: 0;
  pointer-events: none;
}
@keyframes act-spin {
  to {
    rotate: 360deg;
  }
}
@keyframes act-glow {
  from {
    box-shadow:
      0 0 18px color-mix(in srgb, var(--tone) 70%, transparent),
      0 0 0 1px var(--tone);
  }
  to {
    box-shadow:
      0 0 60px var(--tone),
      0 0 0 2px color-mix(in srgb, var(--tone) 60%, #fff);
  }
}
:root[data-reduced-motion='true'] .act__rays,
:root[data-reduced-motion='true'] .act__card {
  animation: none;
}
</style>
