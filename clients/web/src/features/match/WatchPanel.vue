<script setup lang="ts">
import { computed } from 'vue'

import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

// What a spectator sees instead of a notebook: with a table of bots or the broadcast mode
// on, every hand, every ability and the envelope; otherwise only the public table.
const match = useMatchStore()
const catalog = useCatalogStore()

const watch = computed(() => match.view?.watch ?? null)
const envelope = computed(() => {
  const e = watch.value?.envelope ?? match.view?.outcome?.envelope
  return e ? [e.suspect_id, e.weapon_id, e.room_id] : []
})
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
      <span v-for="id in envelope" :key="id" class="chip chip--envelope">{{
        catalog.card(id).name
      }}</span>
    </div>

    <ol v-if="rows.length" class="watch__players">
      <li
        v-for="p in rows"
        :key="p.player_id"
        class="player"
        :class="{ 'is-active': p.active }"
        :style="{ '--sc': catalog.suspectColor(p.suspect) }"
      >
        <span class="player__name">{{ p.name }}</span>
        <span class="player__cards">
          <span v-for="id in p.hand" :key="id" class="chip">{{ catalog.card(id).shortName }}</span>
        </span>
        <span v-if="p.abilities.length" class="player__abilities">
          <span
            v-for="id in p.abilities"
            :key="id"
            class="chip chip--ability"
            :title="catalog.ability(id).description"
            >{{ catalog.ability(id).name }}</span
          >
          <span
            v-for="effect in p.armed"
            :key="effect.kind + effect.ability_id"
            class="chip chip--armed"
            :title="`Armada: ${catalog.ability(effect.ability_id).name}`"
            >⚑ {{ catalog.ability(effect.ability_id).name }}</span
          >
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
.player__name {
  font-weight: 600;
}
.player__cards,
.player__abilities {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.chip {
  font-size: 0.78rem;
  padding: 1px 7px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  color: var(--text-muted);
}
.chip--envelope {
  border-color: var(--accent, #c9a14a);
  color: var(--accent, #c9a14a);
}
.chip--ability {
  border-style: dashed;
}
.chip--armed {
  border-color: var(--accent, #c9a14a);
}
</style>
