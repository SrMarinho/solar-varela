<script setup lang="ts">
import { gsap } from 'gsap'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

import type { EventView } from '@/api/types'
import BaseButton from '@/design-system/BaseButton.vue'
import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import { crimeLine } from '@/features/suggestion/crimeLine'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

/**
 * Anyone's accusation, played for the whole table: the envelope shakes, opens and gives up
 * its three cards face down, one at a time. They turn over only for those allowed to see the
 * solution (everyone when the case is solved, only the accuser after a wrong guess); for the
 * rest a wrong accusation slides the cards back in, still a secret.
 */
const emit = defineEmits<{ finished: [] }>()

const animation = useAnimationStore()
const match = useMatchStore()
const catalog = useCatalogStore()
const preferences = usePreferencesStore()

type Triple = [string, string, string]
interface Scene {
  accuserId: string
  /** What was accused; null when a failed accusation was kept private from this viewer. */
  accused: Triple | null
  /** The envelope, when this viewer may see it. */
  solution: Triple | null
  correct: boolean
}

const scene = ref<Scene | null>(null)
const phase = ref<'suspense' | 'verdict'>('suspense')
const opened = ref(false)
const root = ref<HTMLElement | null>(null)
let timeline: gsap.core.Timeline | null = null
let release: (() => void) | null = null
let autoClose = 0
/** The AccusationFailed that follows an AccusationMade we already played. */
let played: string | null = null

const isMe = computed(() => scene.value?.accuserId === match.myId)
const accuserName = computed(() => (isMe.value ? 'Você' : match.playerName(scene.value?.accuserId)))
const accusedLine = computed(() => {
  const a = scene.value?.accused
  if (!a) return ''
  const [s, w, r] = a.map((id) => catalog.card(id).name) as Triple
  return crimeLine(s, w, r)
})
const verdict = computed(() => {
  const s = scene.value
  if (!s) return ''
  if (s.correct) return isMe.value ? 'Você desvendou o mistério' : 'Caso resolvido'
  return 'Acusação errada'
})
const verdictNote = computed(() => {
  const s = scene.value
  if (!s) return ''
  if (s.correct) return `${accuserName.value} acertou a solução.`
  if (isMe.value) return 'Você foi eliminado, mas continua mostrando cartas quando solicitado.'
  return `${accuserName.value} foi eliminado. O envelope continua lacrado para os demais.`
})

function triple(data: Record<string, unknown>): Triple {
  return [String(data.suspect_id), String(data.weapon_id), String(data.room_id)]
}

/** The rest of this accusation sits right behind it in the presentation queue. */
function follow(accuserId: string): { solution: Triple | null; correct: boolean } {
  const next = animation.queue
  const won = next.find((e) => e.type === 'MatchWon' && e.data.winner_id === accuserId)
  if (won) return { solution: triple(won.data), correct: true }
  const revealed = next.find((e) => e.type === 'EnvelopeRevealed' && e.data.player_id === accuserId)
  return { solution: revealed ? triple(revealed.data) : null, correct: false }
}

const offMade = animation.on('AccusationMade', (e) => {
  const accuserId = String(e.data.player_id)
  played = accuserId
  return play({ accuserId, accused: triple(e.data), ...follow(accuserId) })
})
// A private failed accusation never reaches the others' feed as AccusationMade.
const offFailed = animation.on('AccusationFailed', (e: EventView) => {
  const accuserId = String(e.data.player_id)
  if (played === accuserId) {
    played = null
    return Promise.resolve()
  }
  return play({ accuserId, accused: null, solution: null, correct: false })
})
const offSkip = animation.onSkip(() => {
  timeline?.progress(1)
})
onBeforeUnmount(() => {
  offMade()
  offFailed()
  offSkip()
  close()
})

async function play(next: Scene) {
  scene.value = next
  phase.value = 'suspense'
  opened.value = false
  await nextTick()
  await new Promise<void>((resolve) => {
    release = resolve
    if (preferences.reducedMotion || !root.value) {
      opened.value = true
      phase.value = 'verdict'
      armAutoClose()
      return
    }
    const q = gsap.utils.selector(root.value)
    const cards = q('.slot')
    const shown = !!next.solution
    const tl = gsap.timeline({ onComplete: armAutoClose })
    timeline = tl
    // Cards start tucked behind the envelope and are drawn out of it, downwards.
    tl.set(cards, { y: -150, opacity: 0, scale: 0.5 })
      .from(q('.headline > *'), { y: 12, opacity: 0, stagger: 0.25, duration: 0.45 })
      .from(q('.envelope'), { scale: 0.8, opacity: 0, duration: 0.5, ease: 'back.out(1.6)' })
      // The held breath: the envelope trembles, faster and faster.
      .to(q('.envelope'), { rotation: -2.5, duration: 0.09, yoyo: true, repeat: 5 }, '+=0.3')
      .to(q('.envelope'), { rotation: 3, duration: 0.05, yoyo: true, repeat: 9 })
      .set(q('.envelope'), { rotation: 0 })
      .call(() => (opened.value = true))
      .from(q('.envelope'), { scale: 1.08, duration: 0.3, ease: 'power2.out' })
    // One card at a time, each pulled out and then left alone for a beat.
    cards.forEach((card) => {
      tl.to(card, { y: 0, opacity: 1, scale: 1, duration: 0.55, ease: 'power3.out' }, '+=0.45')
    })
    if (shown) {
      cards.forEach((card, i) => {
        tl.to(
          card.querySelector('.flip'),
          { rotateY: 180, duration: 0.6, ease: 'power2.inOut' },
          i === 0 ? '+=0.9' : '+=0.7',
        )
        tl.from(card.querySelector('.mark'), { scale: 0, opacity: 0, duration: 0.25 }, '-=0.1')
      })
    } else {
      // Kept secret: a shudder, and back into the envelope they go.
      tl.to(cards, { x: '+=6', duration: 0.05, yoyo: true, repeat: 5 }, '+=0.9')
      tl.to(cards, { y: -150, opacity: 0, scale: 0.5, stagger: 0.12, duration: 0.45 }, '+=0.2')
    }
    tl.call(() => (phase.value = 'verdict'), [], '+=0.2').from(
      q('.verdict'),
      { scale: 1.6, opacity: 0, duration: 0.35, ease: 'back.out(2)' },
      '+=0.02',
    )
  })
}

/** Somebody else's failed accusation does not wait for a click. */
function armAutoClose() {
  const s = scene.value
  if (s && !s.correct && s.accuserId !== match.myId) autoClose = window.setTimeout(close, 3500)
}

function close() {
  window.clearTimeout(autoClose)
  timeline?.kill()
  timeline = null
  const wasShowing = scene.value !== null
  scene.value = null
  release?.()
  release = null
  if (wasShowing) emit('finished')
}

function cardMatches(i: number): boolean | null {
  const s = scene.value
  if (!s?.solution || !s.accused) return null
  return s.solution[i] === s.accused[i]
}
</script>

<template>
  <Transition name="fade">
    <div
      v-if="scene"
      ref="root"
      class="reveal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="reveal-title"
    >
      <div class="headline">
        <p class="label muted">Acusação</p>
        <h2 id="reveal-title" class="display-lg">{{ accuserName }} acusa</h2>
        <p v-if="scene.accused" class="accused">{{ accusedLine }}</p>
        <p v-else class="accused muted">A combinação acusada é mantida em segredo.</p>
      </div>

      <img
        class="envelope"
        :src="`/assets/envelope/${opened ? 'open' : 'closed'}.webp`"
        alt=""
        draggable="false"
      />

      <div class="cards">
        <div v-for="(id, i) in scene.solution ?? [null, null, null]" :key="i" class="slot">
          <div class="flip">
            <CardBack class="face face--back" size="md" />
            <div v-if="id" class="face face--front">
              <GameCard :card-id="id" size="md" />
              <span
                v-if="cardMatches(i) !== null"
                class="mark"
                :class="cardMatches(i) ? 'mark--hit' : 'mark--miss'"
                :aria-label="cardMatches(i) ? 'Confere' : 'Não confere'"
                >{{ cardMatches(i) ? '✓' : '✗' }}</span
              >
            </div>
          </div>
        </div>
      </div>

      <div class="footer" :class="{ 'is-hidden': phase !== 'verdict' }">
        <p
          class="verdict display-lg"
          :class="scene.correct ? 'verdict--won' : 'verdict--lost'"
          role="status"
        >
          {{ phase === 'verdict' ? verdict : '' }}
        </p>
        <p class="body-sm muted">{{ phase === 'verdict' ? verdictNote : '' }}</p>
        <BaseButton v-if="phase === 'verdict'" variant="primary" @click="close">
          {{ scene.correct ? 'Ver resultado' : 'Continuar' }}
        </BaseButton>
      </div>
      <p v-if="phase === 'suspense'" class="body-sm muted skip">Esc para pular</p>
    </div>
  </Transition>
</template>

<style scoped>
.reveal {
  position: fixed;
  inset: 0;
  z-index: 75;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  padding: var(--space-4);
  background: radial-gradient(circle at 50% 45%, rgb(30 33 40 / 0.8), rgb(5 6 8 / 0.94) 70%);
  backdrop-filter: blur(6px);
  color: #f3efe6;
  text-align: center;
}
.headline {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-1);
}
.accused {
  font-family: var(--font-display);
  font-size: 19px;
  font-style: italic;
}
.envelope {
  position: relative;
  z-index: 1;
  width: min(220px, 46vw);
  filter: drop-shadow(0 18px 30px rgb(0 0 0 / 0.55));
}
.cards {
  display: flex;
  justify-content: center;
  gap: var(--space-4);
  margin-top: calc(var(--space-6, 32px) * -1);
  perspective: 1000px;
}
.slot {
  position: relative;
}
.flip {
  position: relative;
  transform-style: preserve-3d;
}
.face {
  backface-visibility: hidden;
}
.face--front {
  position: absolute;
  inset: 0;
  transform: rotateY(180deg);
}
.mark {
  position: absolute;
  top: -10px;
  right: -10px;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  font-weight: 700;
  color: #fff;
  box-shadow: var(--shadow-1);
}
.mark--hit {
  background: var(--success, #3f8f5a);
}
.mark--miss {
  background: var(--danger);
}
.footer {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-2);
  min-height: 120px;
}
.verdict {
  margin: 0;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.verdict--won {
  color: var(--accent);
}
.verdict--lost {
  color: var(--danger);
}
.skip {
  position: absolute;
  bottom: var(--space-4);
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--dur-slow) var(--ease-out);
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
@media (max-width: 600px) {
  .cards {
    gap: var(--space-2);
  }
  .cards :deep(.back),
  .cards :deep(.card) {
    --w: 96px;
  }
}
</style>
