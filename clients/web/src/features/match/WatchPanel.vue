<script setup lang="ts">
import { DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import { computed, ref } from 'vue'

import AbilityCard from '@/features/abilities/AbilityCard.vue'
import GameCard from '@/design-system/GameCard.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

// What a spectator sees instead of a notebook. With a table of bots or the broadcast mode:
// every ability; hands and the envelope stay hidden until the end, so the answer can be
// neither read nor guessed. Otherwise only the public table.
const match = useMatchStore()
const catalog = useCatalogStore()
const animation = useAnimationStore()

// The view already holds the final state while the scenes still replay: keep the reveal
// (envelope and hands) back until they finish, or the panel spoils the case.
const revealed = computed(() => !animation.running)

// The ability card shown full size when a spectator clicks its thumbnail.
const zoomed = ref<string | null>(null)

const watch = computed(() => match.view?.watch ?? null)
const envelope = computed(() => {
  if (!revealed.value) return []
  const e = watch.value?.envelope ?? match.view?.outcome?.envelope
  return e ? [e.suspect_id, e.weapon_id, e.room_id] : []
})
/** Cards per row: one row up to 5, otherwise balanced rows (6 → 3 + 3). */
function columns(cards: number): number {
  return cards <= 5 ? Math.max(cards, 1) : Math.ceil(cards / Math.ceil(cards / 5))
}

const rows = computed(() =>
  (watch.value?.players ?? []).map((p) => ({
    ...p,
    name: match.playerName(p.player_id),
    suspect: match.playersById.get(p.player_id)?.suspect_id ?? null,
    active: match.turn?.active_player_id === p.player_id,
  })),
)
</script>

<template>
  <section class="watch" aria-label="Espectador">
    <header class="watch__head">
      <h2 class="label">Assistindo</h2>
      <span class="body-sm muted">{{
        !watch?.full
          ? 'Visão pública da mesa.'
          : match.view?.settings.broadcast
            ? 'Modo transmissão: trunfos à vista, mãos só no fim.'
            : 'Mesa só de bots: trunfos à vista, mãos só no fim.'
      }}</span>
    </header>

    <div v-if="envelope.length" class="watch__envelope">
      <span class="label">Envelope</span>
      <span class="cards">
        <GameCard v-for="id in envelope" :key="id" :card-id="id" size="xs" />
      </span>
    </div>

    <ol v-if="rows.length" class="watch__players">
      <li
        v-for="p in rows"
        :key="p.player_id"
        class="player"
        :class="{ 'is-active': p.active }"
        :style="{ '--sc': catalog.suspectColor(p.suspect) }"
        @mouseenter="match.spotlight = p.suspect"
        @mouseleave="match.spotlight = null"
      >
        <div class="player__head">
          <span class="player__name">{{ p.name }}</span>
          <span v-if="p.abilities.length" class="player__abilities">
            <button
              v-for="id in p.abilities"
              :key="id"
              type="button"
              class="thumb"
              :class="{ 'is-armed': p.armed.some((e) => e.ability_id === id) }"
              :title="`${catalog.ability(id).name}: ${catalog.ability(id).description}`"
              :aria-label="`Ver ${catalog.ability(id).name}`"
              @click="zoomed = id"
            >
              <img :src="`/assets/abilities/${id}.webp`" alt="" draggable="false" />
            </button>
          </span>
        </div>
        <span v-if="revealed && p.hand.length" class="cards hand" :style="{ '--cols': columns(p.hand.length) }">
          <GameCard v-for="id in p.hand" :key="id" :card-id="id" size="xs" />
        </span>
        <span v-else-if="p.hidden || p.hand.length" class="body-sm muted"
          >{{ p.hidden || p.hand.length }} {{ (p.hidden || p.hand.length) === 1 ? 'carta' : 'cartas' }} na mão</span
        >
      </li>
    </ol>
    <p v-else class="body-sm muted">
      Com pessoas jogando, as mãos ficam escondidas para ninguém estragar o caso.
    </p>

    <DialogRoot :open="zoomed !== null" @update:open="(v: boolean) => !v && (zoomed = null)">
      <DialogPortal>
        <DialogOverlay class="zoom__overlay" />
        <DialogContent class="zoom" :aria-describedby="undefined" @click="zoomed = null">
          <DialogTitle class="sr-only">{{
            zoomed ? catalog.ability(zoomed).name : ''
          }}</DialogTitle>
          <AbilityCard v-if="zoomed" :ability-id="zoomed" />
        </DialogContent>
      </DialogPortal>
    </DialogRoot>
  </section>
</template>

<style scoped>
.watch {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  overflow-y: auto;
  min-height: 0;
}
.watch__head {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.watch__head h2 {
  margin: 0;
}
.watch__envelope {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
.watch__players {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.player {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 10px;
  border-left: 3px solid var(--sc);
  border-radius: 6px;
  background: rgb(255 255 255 / 0.03);
}
.player.is-active {
  background: rgb(255 255 255 / 0.08);
}
.player__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.player__name {
  font-weight: 600;
}
.player__head .player__abilities {
  justify-content: flex-end;
}
.cards,
.player__abilities {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
}
/* Compact thumbnails: the panel lists every seat at once. */
.cards :deep(.card--xs) {
  --w: 46px;
}
/* A hand is a centered grid: up to 5 cards on one row, bigger hands split evenly. */
.hand {
  display: grid;
  grid-template-columns: repeat(var(--cols), auto);
  justify-content: center;
}
.thumb {
  width: 36px;
  aspect-ratio: 4 / 3;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--border-strong);
  border-radius: 4px;
  background: none;
  cursor: zoom-in;
  transition: transform var(--dur-base) var(--ease-out);
}
.thumb:hover,
.thumb:focus-visible {
  transform: scale(1.12);
}
.thumb img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
/* Armed (waiting to fire): an accent edge. */
.thumb.is-armed {
  border: 2px solid var(--accent);
}
/* Full-size ability card over the table; any click or Esc closes it. */
.zoom__overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: var(--scrim);
  backdrop-filter: blur(6px);
  animation: zoom-fade var(--dur-base) var(--ease-out);
}
.zoom {
  position: fixed;
  z-index: 61;
  left: 50%;
  top: 50%;
  width: min(300px, calc(100vw - 32px));
  transform: translate(-50%, -50%);
  cursor: zoom-out;
  outline: none;
  animation: zoom-in var(--dur-base) var(--ease-out);
}
@keyframes zoom-fade {
  from {
    opacity: 0;
  }
}
@keyframes zoom-in {
  from {
    opacity: 0;
    transform: translate(-50%, -48%) scale(0.92);
  }
}
</style>
