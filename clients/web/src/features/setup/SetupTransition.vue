<script setup lang="ts">
import { gsap } from 'gsap'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

/**
 * The setup, played out at the table (GDD 6.2 — Preparação; skippable):
 * the deck is sorted by kind, one card of each kind goes into the envelope, the rest are
 * gathered, shuffled and dealt round the table. Leftovers land face up as public cards and
 * the viewer's own cards turn over in a fan.
 */
const animation = useAnimationStore()
const preferences = usePreferencesStore()
const match = useMatchStore()
const catalog = useCatalogStore()

const visible = ref(false)
const root = ref<HTMLElement | null>(null)
const caption = ref('')
let timeline: gsap.core.Timeline | null = null
let done: (() => void) | null = null

const KINDS = [
  { kind: 'suspect', label: 'Suspeitos' },
  { kind: 'weapon', label: 'Armas' },
  { kind: 'room', label: 'Cômodos' },
] as const

/** The deck as it is first laid out, face up, in a loose mixed order. */
const deck = computed(() => {
  const all = [...catalog.suspects, ...catalog.weapons, ...catalog.rooms]
  return all
    .map((card, i) => ({ id: card.id, kind: card.kind, order: (i * 7) % all.length }))
    .sort((a, b) => a.order - b.order)
})

/** Seats round the table, the viewer at the bottom, then in turn order. */
const seats = computed(() => {
  const view = match.view
  if (!view) return []
  const order = view.turn_order.length ? view.turn_order : view.players.map((p) => p.player_id)
  const mine = Math.max(0, order.indexOf(match.myId ?? ''))
  const rotated = [...order.slice(mine), ...order.slice(0, mine)]
  return rotated
    .map((id) => match.playersById.get(id))
    .filter((p) => !!p)
    .map((p) => ({
      id: p.player_id,
      name: p.player_id === match.myId ? 'Você' : p.name,
      suspectId: p.suspect_id,
      cards: p.player_id === match.myId ? (match.me?.hand.length ?? p.hand_size) : p.hand_size,
    }))
})
const myHand = computed(() => match.me?.hand ?? [])
/** Broadcast mode or a table of bots: the spectator sees every seat's cards dealt face up. */
const handsBySeat = computed(() =>
  match.view?.watch?.full
    ? new Map(match.view.watch.players.map((p) => [p.player_id, p.hand]))
    : null,
)
const publicCards = computed(() => match.view?.public_cards ?? [])

/**
 * After the shuffle each card element is given the face it will show at the end: the
 * viewer's own cards for the ones dealt to them, the public cards for the leftovers and,
 * for a spectator with the full view, every seat's real cards. Otherwise nobody else's
 * card is ever turned, so their faces stay whatever they were.
 */
const faces = ref<string[]>([])

const off = animation.on('MatchStarted', async () => {
  faces.value = deck.value.map((c) => c.id)
  caption.value = ''
  visible.value = true
  await nextTick()
  await new Promise<void>((resolve) => {
    done = resolve
    if (preferences.reducedMotion || !root.value) {
      caption.value = `Você recebeu ${myHand.value.length} cartas`
      window.setTimeout(finish, 1500)
      return
    }
    play(root.value)
  })
})
const offSkip = animation.onSkip(finish)
onBeforeUnmount(() => {
  off()
  offSkip()
  timeline?.kill()
  done?.()
})

function play(el: HTMLElement) {
  const q = gsap.utils.selector(el)
  const cards = q('.c') as HTMLElement[]
  const W = el.clientWidth
  const H = el.clientHeight
  const rx = Math.min(W * 0.42, 560)
  const ry = Math.min(H * 0.34, 300)
  const gap = Math.min(170, W * 0.28)
  const pileY = 20
  const envelopeY = -ry * 0.5
  const seatAt = (i: number, n: number) => {
    const angle = Math.PI / 2 + (i / n) * Math.PI * 2
    return { x: Math.cos(angle) * rx, y: Math.sin(angle) * ry }
  }

  // Where every element goes, worked out up front.
  const piles: Record<string, HTMLElement[]> = { suspect: [], weapon: [], room: [] }
  deck.value.forEach((c, i) => piles[c.kind]!.push(cards[i]!))
  const pileX = (kind: string) => (KINDS.findIndex((k) => k.kind === kind) - 1) * gap
  const toEnvelope = KINDS.map((k) => piles[k.kind]!.at(-1)!)
  const rest = cards.filter((c) => !toEnvelope.includes(c))

  // Round-robin deal in seat order; whatever is left over is public.
  const seatsList = seats.value
  const dealt: { el: HTMLElement; seat: number }[] = []
  const remaining = seatsList.map((s) => s.cards)
  let next = 0
  for (let round = 0; dealt.length < rest.length; round++) {
    const before = dealt.length
    seatsList.forEach((_, s) => {
      if (remaining[s]! > round && next < rest.length) dealt.push({ el: rest[next++]!, seat: s })
    })
    if (dealt.length === before) break
  }
  const leftovers = rest.slice(next)
  const hands = handsBySeat.value
  // A spectator has no seat of their own: with the full view every seat is turned over.
  const mine = hands ? [] : dealt.filter((d) => d.seat === 0).map((d) => d.el)
  // Faces known up front; the card hidden from spectators has none and stays down.
  const reveal = new Map<HTMLElement, string>()
  if (hands) {
    const taken = new Map<number, number>()
    dealt.forEach(({ el: card, seat }) => {
      const k = taken.get(seat) ?? 0
      taken.set(seat, k + 1)
      const id = hands.get(seatsList[seat]!.id)?.[k]
      if (id) reveal.set(card, id)
    })
  }
  const opened = [...reveal.keys()]

  const tl = gsap.timeline({ onComplete: () => window.setTimeout(finish, 1400) })
  timeline = tl
  const say = (text: string) => tl.call(() => void (caption.value = text))

  tl.set(cards, { x: 0, y: pileY, rotateY: 0, rotation: () => gsap.utils.random(-12, 12) })
    .from(cards, { scale: 0.4, opacity: 0, stagger: 0.012, duration: 0.25 })
    .from(q('.seat'), { opacity: 0, scale: 0.8, stagger: 0.05, duration: 0.3 }, '<')
  say('Separando as cartas por tipo')
  // 1. Sort into three piles, face up.
  KINDS.forEach(({ kind }) => {
    tl.to(
      piles[kind]!,
      {
        x: pileX(kind),
        y: (i: number) => pileY - i * 1.5,
        rotation: 0,
        duration: 0.35,
        stagger: 0.04,
        ease: 'power2.out',
      },
      kind === 'suspect' ? '+=0.1' : '<0.12',
    )
  })
  tl.from(q('.pile-label'), { opacity: 0, y: 8, stagger: 0.08, duration: 0.25 })
  // 2. Turn each pile over and shuffle it.
  tl.to(cards, { rotateY: 180, duration: 0.35, stagger: 0.008 }, '+=0.25')
  say('Embaralhando cada monte')
  KINDS.forEach(({ kind }) => {
    tl.to(
      piles[kind]!,
      {
        x: (i: number) => pileX(kind) + (i % 2 ? 22 : -22),
        duration: 0.12,
        yoyo: true,
        repeat: 3,
        ease: 'sine.inOut',
      },
      kind === 'suspect' ? '+=0.05' : '<',
    )
  })
  // 3. One of each into the envelope.
  tl.from(q('.envelope'), { opacity: 0, y: -30, scale: 0.85, duration: 0.35 }, '+=0.05')
  say('Uma carta de cada tipo vai para o envelope')
  // What flies into the envelope is a stand-in that only has a back: fading a real card
  // flattens its 3D flip for a frame, which would flash its face.
  const ghosts = q('.ghost') as HTMLElement[]
  toEnvelope.forEach((card, i) => {
    const ghost = ghosts[i]!
    tl.call(
      () => {
        gsap.set(ghost, {
          x: gsap.getProperty(card, 'x'),
          y: gsap.getProperty(card, 'y'),
          autoAlpha: 1,
        })
        gsap.set(card, { visibility: 'hidden' })
      },
      [],
      i ? '+=0.15' : '+=0.1',
    )
    tl.to(ghost, { x: 0, y: envelopeY + 10, scale: 0.7, duration: 0.45, ease: 'power2.inOut' })
    tl.to(ghost, { autoAlpha: 0, scale: 0.4, duration: 0.18 })
    tl.fromTo(q('.envelope'), { scale: 1.06 }, { scale: 1, duration: 0.2 }, '<')
  })
  tl.to(q('.envelope__seal'), { opacity: 1, scale: 1, duration: 0.25, ease: 'back.out(3)' })
  // 4. Gather the rest and shuffle them together.
  say('Juntando e embaralhando o restante')
  tl.to(q('.pile-label'), { opacity: 0, duration: 0.2 }, '+=0.15')
  tl.to(rest, { x: 0, y: (i: number) => pileY - i * 0.8, duration: 0.4, stagger: 0.01 }, '<')
  for (let r = 0; r < 2; r++) {
    tl.to(rest, {
      x: (i: number) => (i % 2 ? 70 : -70),
      rotation: (i: number) => (i % 2 ? 6 : -6),
      duration: 0.22,
      ease: 'power1.out',
    })
    tl.to(rest, { x: 0, rotation: 0, duration: 0.25, stagger: 0.012, ease: 'power1.in' })
  }
  // The viewer's and the public cards take their real faces while nobody can see them.
  tl.call(() => {
    const ids = faces.value.slice()
    mine.forEach(
      (card, i) => (ids[cards.indexOf(card)] = myHand.value[i] ?? ids[cards.indexOf(card)]!),
    )
    leftovers.forEach(
      (card, i) => (ids[cards.indexOf(card)] = publicCards.value[i] ?? ids[cards.indexOf(card)]!),
    )
    reveal.forEach((id, card) => (ids[cards.indexOf(card)] = id))
    faces.value = ids
  })
  // 5. Deal round the table.
  say('Distribuindo')
  const n = seatsList.length
  const handSpread = (k: number, total: number) => k - (total - 1) / 2
  dealt.forEach(({ el: card, seat }, k) => {
    const pos = seatAt(seat, n)
    const own = !hands && seat === 0
    const index = dealt.slice(0, k).filter((d) => d.seat === seat).length
    tl.to(
      card,
      {
        // Face-up hands (full view) fan out so every card can be read.
        x: own ? handSpread(index, mine.length) * 72 : pos.x + index * (hands ? 30 : 6),
        y: own ? pos.y - 70 : pos.y - 10 - index * 3,
        rotation: own ? handSpread(index, mine.length) * 4 : gsap.utils.random(-8, 8),
        scale: own ? 1 : 0.7,
        duration: 0.32,
        ease: 'power2.out',
      },
      k ? '-=0.24' : '+=0.1',
    )
  })
  leftovers.forEach((card, i) => {
    tl.to(
      card,
      { x: (i - (leftovers.length - 1) / 2) * 72, y: pileY, rotation: 0, duration: 0.3 },
      '-=0.15',
    )
  })
  // 6. The viewer's cards and the public ones turn over.
  tl.to(
    [...mine, ...opened, ...leftovers],
    { rotateY: 0, duration: 0.4, stagger: hands ? 0.03 : 0.08 },
    '+=0.2',
  )
  tl.call(() => {
    const extra = leftovers.length ? ` · ${leftovers.length} públicas no centro` : ''
    caption.value = hands ? `Cartas distribuídas${extra}` : `Você recebeu ${mine.length} cartas${extra}`
  })
}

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
        <img src="/assets/envelope/closed.webp" alt="" draggable="false" />
        <span class="envelope__seal" aria-hidden="true">✓</span>
      </div>

      <div class="labels" aria-hidden="true">
        <span v-for="k in KINDS" :key="k.kind" class="pile-label label">{{ k.label }}</span>
      </div>

      <div
        v-for="(seat, i) in seats"
        :key="seat.id"
        class="seat"
        :style="{ '--a': `${90 + (i / seats.length) * 360}deg` }"
      >
        <SuspectAvatar :suspect-id="seat.suspectId" :size="44" />
        <span class="seat__name">{{ seat.name }}</span>
      </div>

      <CardBack v-for="i in 3" :key="`ghost-${i}`" size="xs" class="ghost" aria-hidden="true" />
      <div v-for="(c, i) in deck" :key="c.id" class="c">
        <div class="c__face c__front"><GameCard :card-id="faces[i] ?? c.id" size="xs" /></div>
        <div class="c__face c__back"><CardBack size="xs" /></div>
      </div>

      <p class="caption heading" aria-live="polite">{{ caption }}</p>
      <p class="skip body-sm muted">Toque ou pressione Esc para pular</p>
    </div>
  </Transition>
</template>

<style scoped>
.setup {
  --rx: min(42vw, 560px);
  --ry: min(34vh, 300px);
  position: fixed;
  inset: 0;
  z-index: 70;
  overflow: hidden;
  background: radial-gradient(circle at 50% 45%, rgb(30 33 40 / 0.8), rgb(5 6 8 / 0.94) 70%);
  backdrop-filter: blur(6px);
  color: #f3efe6;
  cursor: pointer;
  perspective: 1200px;
}
.c,
.ghost,
.envelope,
.seat,
.labels {
  position: absolute;
  left: 50%;
  top: 50%;
}
.c {
  width: 64px;
  aspect-ratio: 5 / 7;
  margin: -45px 0 0 -32px;
  transform-style: preserve-3d;
}
.ghost {
  margin: -45px 0 0 -32px;
  visibility: hidden;
  z-index: 1;
}
.c__face {
  position: absolute;
  inset: 0;
  backface-visibility: hidden;
}
.c__back {
  transform: rotateY(180deg);
}
.envelope {
  width: 170px;
  transform: translate(-50%, calc(var(--ry) * -0.5 - 50%));
  filter: drop-shadow(0 14px 24px rgb(0 0 0 / 0.5));
}
.envelope img {
  width: 100%;
  display: block;
}
.envelope__seal {
  position: absolute;
  left: 50%;
  bottom: 18%;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  margin-left: -15px;
  border-radius: 50%;
  background: var(--accuse);
  color: #fff;
  font-weight: 700;
  opacity: 0;
  transform: scale(0.4);
}
.labels {
  display: flex;
  justify-content: space-between;
  width: calc(min(170px, 28vw) * 2 + 90px);
  transform: translate(-50%, 78px);
  color: var(--accent);
}
.pile-label {
  width: 90px;
  text-align: center;
}
.seat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  transform: translate(
    calc(cos(var(--a)) * var(--rx) - 50%),
    calc(sin(var(--a)) * var(--ry) + 30px)
  );
}
.seat__name {
  max-width: 120px;
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.caption {
  position: absolute;
  left: 0;
  right: 0;
  top: var(--space-5);
  margin: 0;
  text-align: center;
}
.skip {
  position: absolute;
  left: 0;
  right: 0;
  bottom: var(--space-3);
  margin: 0;
  text-align: center;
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
