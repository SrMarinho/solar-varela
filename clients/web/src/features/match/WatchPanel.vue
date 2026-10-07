<script setup lang="ts">
import { computed } from 'vue'

import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

// What a spectator sees instead of a notebook. With a table of bots or the broadcast mode:
// every hand and ability, drawn as the cards themselves, but one card of each hand stays
// face down and the envelope only opens at the end, so the answer is never given away.
// Otherwise only the public table.
const match = useMatchStore()
const catalog = useCatalogStore()

const watch = computed(() => match.view?.watch ?? null)
const envelope = computed(() => {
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
            ? 'Modo transmissão: você vê tudo.'
            : 'Mesa só de bots: você vê tudo.'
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
      >
        <div class="player__head">
          <span class="player__name">{{ p.name }}</span>
          <span v-if="p.abilities.length" class="player__abilities">
            <img
              v-for="id in p.abilities"
              :key="id"
              class="ability"
              :class="{ 'is-armed': p.armed.some((e) => e.ability_id === id) }"
              :src="`/assets/abilities/${id}.webp`"
              :alt="catalog.ability(id).name"
              :title="`${catalog.ability(id).name}: ${catalog.ability(id).description}`"
              draggable="false"
            />
          </span>
        </div>
        <span class="cards hand" :style="{ '--cols': columns(p.hand.length + (p.hidden ?? 0)) }">
          <GameCard v-for="id in p.hand" :key="id" :card-id="id" size="xs" />
          <CardBack
            v-for="n in p.hidden ?? 0"
            :key="`hidden-${n}`"
            size="xs"
            title="Carta oculta para quem assiste"
          />
        </span>
      </li>
    </ol>
    <p v-else class="body-sm muted">
      Com pessoas jogando, as mãos ficam escondidas para ninguém estragar o caso.
    </p>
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
.cards :deep(.card--xs),
.cards :deep(.back--xs) {
  --w: 46px;
}
/* A hand is a centered grid: up to 5 cards on one row, bigger hands split evenly. */
.hand {
  display: grid;
  grid-template-columns: repeat(var(--cols), auto);
  justify-content: center;
}
.ability {
  width: 36px;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border: 1px solid var(--border-strong);
  border-radius: 4px;
}
/* Armed (waiting to fire): an accent edge. */
.ability.is-armed {
  border: 2px solid var(--accent);
}
</style>
