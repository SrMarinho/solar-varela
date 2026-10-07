<script setup lang="ts">
import { gsap } from 'gsap'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

import type { EventView } from '@/api/types'
import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import ActorCard from '@/features/common/ActorCard.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

import { crimeLine } from './crimeLine'

/**
 * Every suggestion, announced to the table: the suggester's character card, big, next to
 * the three cards fanned out, and the sentence. Shorter and lighter than an ability's activation, since
 * suggestions come often. When the refutation ends, a short scene says how: a card back
 * flies from the refuter's card to the suggester's, or a stamp says nobody could refute. Waits its turn in the presentation queue; a click or Esc cuts it short.
 */
const animation = useAnimationStore()
const match = useMatchStore()
const catalog = useCatalogStore()
const preferences = usePreferencesStore()

type Scene =
  | {
      kind: 'suggestion'
      playerId: string
      /** The trio, or null under Cortina de fumaça (the table only learns it happened). */
      cards: [string, string, string] | null
      remote: boolean
      smoke: boolean
    }
  | { kind: 'shown'; refuterId: string; suggesterId: string }
  | { kind: 'unrefuted'; suggesterId: string }

const scene = ref<Scene | null>(null)
const root = ref<HTMLElement | null>(null)
let timeline: gsap.core.Timeline | null = null
let release: (() => void) | null = null
let timer = 0

function name(playerId: string, capital = true) {
  if (playerId === match.myId) return capital ? 'Você' : 'você'
  return match.playerName(playerId)
}
function suspectOf(playerId: string) {
  return match.playersById.get(playerId)?.suspect_id ?? null
}

/** Whose colour leads the scene: the suggester, or the refuter for a shown card. */
const lead = computed(() => {
  const s = scene.value
  if (!s) return null
  return s.kind === 'shown' ? s.refuterId : s.kind === 'suggestion' ? s.playerId : s.suggesterId
})
const sentence = computed(() => {
  const s = scene.value
  if (s?.kind !== 'suggestion' || !s.cards) return ''
  const [suspect, weapon, room] = s.cards.map((id) => catalog.card(id).name) as [
    string,
    string,
    string,
  ]
  return crimeLine(suspect, weapon, room)
})

const offMade = animation.on('SuggestionMade', (e: EventView) =>
  play({
    kind: 'suggestion',
    playerId: String(e.data.player_id),
    cards: [String(e.data.suspect_id), String(e.data.weapon_id), String(e.data.room_id)],
    remote: !!e.data.remote,
    smoke: !!e.data.hidden,
  }),
)
const offHidden = animation.on('SuggestionHidden', (e: EventView) => {
  const playerId = String(e.data.player_id)
  // Whoever sees the trio gets the SuggestionMade right behind: that one plays instead.
  const next = animation.queue[0]
  if (next?.type === 'SuggestionMade' && next.data.player_id === playerId) {
    return Promise.resolve()
  }
  return play({ kind: 'suggestion', playerId, cards: null, remote: false, smoke: true })
})
const offShown = animation.on('CardShown', (e: EventView) => {
  const suggesterId = String(e.data.suggester_id)
  // The suggester just saw the card itself flip over (CardRevealOverlay).
  if (suggesterId === match.myId && !match.me?.controlled_by_bot) return Promise.resolve()
  return play({ kind: 'shown', refuterId: String(e.data.refuter_id), suggesterId })
})
const offUnrefuted = animation.on('SuggestionUnrefuted', (e: EventView) =>
  play({ kind: 'unrefuted', suggesterId: String(e.data.suggester_id) }),
)
const offSkip = animation.onSkip(() => timeline?.progress(1))
onBeforeUnmount(() => {
  offMade()
  offHidden()
  offShown()
  offUnrefuted()
  offSkip()
  close()
})

async function play(next: Scene) {
  scene.value = next
  await nextTick()
  await new Promise<void>((resolve) => {
    release = resolve
    if (preferences.reducedMotion || !root.value) {
      timer = window.setTimeout(close, 1200)
      return
    }
    const q = gsap.utils.selector(root.value)
    const tl = gsap.timeline({ onComplete: close })
    timeline = tl
    tl.from(root.value, { opacity: 0, duration: 0.15 })
    if (next.kind === 'suggestion') {
      tl.fromTo(
        q('.sug__banner'),
        { xPercent: -110, skewX: -18 },
        { xPercent: 0, skewX: 0, duration: 0.3, ease: 'power3.out' },
        0,
      )
        // The suggester steps in first, then lays the three cards down.
        .from(
          q('.sug__actor'),
          { x: -200, rotation: -6, opacity: 0, duration: 0.35, ease: 'back.out(1.4)' },
          0.1,
        )
        .from(q('.sug__arrow'), { x: -16, opacity: 0, duration: 0.2 }, '-=0.1')
        .from(
          q('.sug__card'),
          {
            y: 220,
            opacity: 0,
            duration: 0.45,
            stagger: 0.12,
            ease: 'back.out(1.4)',
          },
          '-=0.05',
        )
        .from(q('.sug__line'), { y: 10, opacity: 0, duration: 0.2 }, '-=0.1')
        .to(root.value, { opacity: 0, duration: 0.25 }, '+=1')
    } else {
      tl.from(q('.sug__actor'), {
        scale: 0.7,
        opacity: 0,
        duration: 0.3,
        stagger: 0.1,
        ease: 'back.out(1.6)',
      })
      // A shown card: its back flies from the refuter to the suggester.
      if (next.kind === 'shown') {
        // Across the gap between the two cards, whatever the screen width.
        const half = (q('.sug__flight')[0]?.clientWidth ?? 140) / 2 - 10
        tl.fromTo(
          q('.sug__flying'),
          { x: -half, rotation: -12, opacity: 0 },
          { x: half, rotation: 10, opacity: 1, duration: 0.5, ease: 'power2.inOut' },
        )
      }
      // Then a stamp slammed onto the table.
      tl.fromTo(
        q('.sug__stamp'),
        { scale: 2.4, rotation: -14, opacity: 0 },
        { scale: 1, rotation: -3, opacity: 1, duration: 0.3, ease: 'power3.in' },
        '-=0.1',
      )
        .to(q('.sug__stamp'), { scale: 1.04, duration: 0.08, yoyo: true, repeat: 1 })
        .to(root.value, { opacity: 0, duration: 0.25 }, '+=0.8')
    }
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
    v-if="scene"
    ref="root"
    class="sug"
    :class="[`sug--${scene.kind}`, { 'sug--smoke': scene.kind === 'suggestion' && scene.smoke }]"
    :style="{ '--sc': catalog.suspectColor(lead ? suspectOf(lead) : null) }"
    role="status"
    aria-live="polite"
    @click="close"
  >
    <template v-if="scene.kind === 'suggestion'">
      <div v-if="scene.smoke" class="sug__fog" aria-hidden="true" />
      <div class="sug__banner">
        <span class="sug__shout">Palpite!</span>
        <span class="sug__who">
          <strong>{{ name(scene.playerId) }}</strong> sugere…
        </span>
        <span v-if="scene.remote" class="sug__tag">à distância</span>
        <span v-if="scene.smoke" class="sug__tag">sob cortina de fumaça</span>
      </div>
      <div class="sug__row">
        <ActorCard class="sug__actor" :player-id="scene.playerId" size="lg" />
        <span class="sug__arrow" aria-hidden="true">›</span>
        <ul class="sug__cards" aria-label="Cartas do palpite">
          <template v-if="scene.cards">
            <li v-for="id in scene.cards" :key="id" class="sug__card">
              <GameCard :card-id="id" size="md" />
            </li>
          </template>
          <template v-else>
            <li v-for="i in 3" :key="i" class="sug__card"><CardBack size="md" /></li>
          </template>
        </ul>
      </div>
      <p class="sug__line">
        {{
          scene.cards
            ? sentence
            : `${name(scene.playerId)} fez um palpite sob uma cortina de fumaça.`
        }}
      </p>
    </template>

    <template v-else-if="scene.kind === 'shown'">
      <div class="sug__duel">
        <ActorCard class="sug__actor" :player-id="scene.refuterId" size="md" label="mostrou" />
        <div class="sug__flight" aria-hidden="true">
          <CardBack size="sm" class="sug__flying" />
        </div>
        <ActorCard class="sug__actor" :player-id="scene.suggesterId" size="md" label="para" />
      </div>
      <p class="sug__stamp">
        <strong>{{ name(scene.refuterId) }}</strong> mostrou uma carta a
        <strong>{{ name(scene.suggesterId, false) }}</strong>
      </p>
    </template>

    <template v-else>
      <ActorCard class="sug__actor" :player-id="scene.suggesterId" size="md" label="sugeriu" />
      <p class="sug__stamp sug__stamp--none">
        <span class="sug__none">Ninguém pôde refutar!</span>
      </p>
    </template>
  </div>
</template>

<style scoped>
.sug {
  position: fixed;
  inset: 0;
  z-index: 72;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  padding: var(--space-4);
  overflow: hidden;
  background: radial-gradient(circle at 50% 50%, rgb(10 10 14 / 0.55), rgb(4 4 6 / 0.78) 70%);
  color: #f3efe6;
  cursor: pointer;
}
.sug__row,
.sug__duel {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-5, 24px);
}
.sug__arrow {
  color: var(--sc);
  font: 700 64px/1 var(--font-display);
  text-shadow: 0 0 16px var(--sc);
}
/* Above both character cards: the back lands on the suggester's. */
.sug__flight {
  position: relative;
  z-index: 2;
  display: grid;
  place-items: center;
  width: 180px;
}
.sug__flying {
  filter: drop-shadow(0 10px 18px rgb(0 0 0 / 0.6));
}
.sug__banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 6px 12px;
  width: 100vw;
  padding: 10px var(--space-4);
  background: linear-gradient(
    90deg,
    transparent,
    color-mix(in srgb, var(--sc) 45%, #0c0b10) 20%,
    color-mix(in srgb, var(--sc) 45%, #0c0b10) 80%,
    transparent
  );
  border-block: 1px solid color-mix(in srgb, var(--sc) 70%, #fff);
}
.sug__shout {
  font: 700 clamp(26px, 5vw, 42px) / 1 var(--font-display);
  letter-spacing: 0.05em;
  text-transform: uppercase;
  text-shadow:
    0 0 14px var(--sc),
    2px 2px 0 rgb(0 0 0 / 0.6);
}
.sug__who {
  font-size: clamp(14px, 2.4vw, 18px);
}
.sug__tag {
  padding: 2px 8px;
  border: 1px solid rgb(255 255 255 / 0.4);
  border-radius: var(--radius-full);
  font-size: 12px;
  letter-spacing: 0.04em;
}
.sug__cards {
  display: flex;
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}
/* A gentle fan: the outer cards lean out. */
.sug__card:nth-child(1) {
  rotate: -8deg;
  translate: 0 10px;
}
.sug__card:nth-child(3) {
  rotate: 8deg;
  translate: 0 10px;
}
.sug__card :deep(.card) {
  box-shadow: 0 12px 30px rgb(0 0 0 / 0.55);
}
.sug__line {
  margin: 0;
  font: 600 clamp(16px, 2.6vw, 22px) / 1.3 var(--font-display);
  text-align: center;
  text-shadow: 0 2px 8px rgb(0 0 0 / 0.8);
}
/* Cortina de fumaça: grey fog drifting over the scene. */
.sug__fog {
  position: absolute;
  inset: -20%;
  background:
    radial-gradient(circle at 30% 40%, rgb(180 180 190 / 0.28), transparent 40%),
    radial-gradient(circle at 70% 60%, rgb(160 160 170 / 0.24), transparent 45%),
    radial-gradient(circle at 50% 80%, rgb(200 200 210 / 0.18), transparent 40%);
  filter: blur(20px);
  animation: sug-drift 4s ease-in-out infinite alternate;
  pointer-events: none;
}
.sug--smoke .sug__cards {
  filter: grayscale(0.6) blur(0.5px);
}
.sug__stamp {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0 6px;
  margin: 0;
  max-width: min(560px, 100%);
  padding: 12px 20px;
  border: 3px double var(--sc);
  border-radius: var(--radius-md);
  background: rgb(16 14 20 / 0.92);
  box-shadow:
    0 0 0 1px rgb(0 0 0 / 0.6),
    0 16px 40px rgb(0 0 0 / 0.6);
  font-size: clamp(15px, 2.4vw, 19px);
}
.sug__stamp strong {
  white-space: nowrap;
}
.sug__stamp--none {
  max-width: 100%;
  border-color: var(--accent);
}
.sug__none {
  font: 700 clamp(20px, 4.5vw, 38px) / 1 var(--font-display);
  white-space: nowrap;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--accent);
  text-shadow: 0 0 14px color-mix(in srgb, var(--accent) 50%, transparent);
}
@keyframes sug-drift {
  to {
    transform: translate(4%, -3%) scale(1.08);
  }
}
:root[data-reduced-motion='true'] .sug__fog {
  animation: none;
}
/* Phones: the suggester's card above the fan; the duel stays in a row, tighter. */
@media (width < 640px) {
  .sug__row {
    flex-direction: column;
    gap: var(--space-2);
  }
  .sug__arrow {
    display: none;
  }
  .sug__card :deep(.card) {
    --w: 92px;
  }
  .sug__duel {
    gap: var(--space-2);
  }
  .sug__flight {
    width: 70px;
  }
  .sug__flying {
    --w: 54px;
  }
}
</style>
