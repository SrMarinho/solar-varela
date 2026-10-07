<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()
const catalog = useCatalogStore()

const ordered = computed(() => {
  const view = match.view
  if (!view) return []
  const order = view.turn_order.length ? view.turn_order : view.players.map((p) => p.player_id)
  return order.map((id) => match.playersById.get(id)).filter((p) => !!p)
})

// When the list overflows its column it scrolls itself, keeping the player on turn in view.
const list = ref<HTMLOListElement>()
watch(
  () => match.turn?.active_player_id,
  async (id) => {
    await nextTick()
    const el = list.value
    const row = id ? el?.querySelector<HTMLElement>(`[data-player="${id}"]`) : null
    if (!el || !row || el.scrollHeight <= el.clientHeight) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    el.scrollTo({
      top: row.offsetTop - (el.clientHeight - row.offsetHeight) / 2,
      behavior: reduce ? 'auto' : 'smooth',
    })
  },
  { immediate: true },
)

function status(
  playerId: string,
  base: string,
  connection: string,
  byBot = false,
): { label: string; tone: string } {
  const view = match.view!
  if (view.outcome?.winner_id === playerId) return { label: 'Vencedor', tone: 'accent' }
  if (base === 'eliminado') return { label: 'Eliminado', tone: 'danger' }
  if (view.refutation?.refuter_id === playerId) return { label: 'Refutando', tone: 'info' }
  if (view.turn?.active_player_id === playerId) return { label: 'Sua vez', tone: 'accent' }
  if (byBot) return { label: 'Bot jogando', tone: 'info' }
  if (base === 'ausente') return { label: 'Ausente', tone: 'warning' }
  if (connection !== 'conectado') return { label: 'Desconectado', tone: 'warning' }
  return { label: 'Aguardando', tone: 'muted' }
}

// The ring and the highlight already say whose turn it is, and "waiting" is everyone else:
// the badge only speaks up for the states worth a glance.
function shownStatus(p: {
  player_id: string
  status: string
  connection: string
  controlled_by_bot?: boolean
}) {
  const s = status(p.player_id, p.status, p.connection, p.controlled_by_bot)
  return s.tone === 'muted' || s.label === 'Sua vez' ? null : s
}
</script>

<template>
  <section class="players" aria-labelledby="players-title">
    <h2 id="players-title" class="label muted players__title">Jogadores</h2>
    <ol ref="list">
      <li
        v-for="p in ordered"
        :key="p.player_id"
        :data-player="p.player_id"
        class="player"
        @mouseenter="match.spotlight = p.suspect_id ?? null"
        @mouseleave="match.spotlight = null"
        :class="{
          'is-active': match.turn?.active_player_id === p.player_id,
          'is-me': p.player_id === match.myId,
        }"
        :aria-current="match.turn?.active_player_id === p.player_id ? 'step' : undefined"
      >
        <SuspectAvatar
          :suspect-id="p.suspect_id"
          :size="44"
          :active="match.turn?.active_player_id === p.player_id"
          :dimmed="p.status === 'eliminado'"
        />
        <div class="player__info">
          <span class="player__name">
            {{ p.name }}<span v-if="p.player_id === match.myId" class="muted"> · você</span>
          </span>
          <span class="body-sm muted player__suspect">
            <span
              v-if="p.intuition != null"
              class="player__intuition"
              :title="`Intuição ${p.intuition} · ${p.ability_count} habilidade(s)`"
              >✦{{ p.intuition }} ·
            </span>
            {{ p.suspect_id ? catalog.card(p.suspect_id).shortName : '' }} ·
            {{ p.hand_size }} cartas
            <template v-if="p.bot"> · {{ p.bot === 'facil' ? 'fácil' : 'normal' }}</template>
          </span>
          <span
            v-if="shownStatus(p)"
            class="player__status"
            :class="`tone--${shownStatus(p)!.tone}`"
          >
            <SvIcon v-if="p.connection !== 'conectado'" name="connection-lost" :size="12" />
            {{ shownStatus(p)!.label }}
          </span>
        </div>
        <TimerRing
          v-if="
            match.turn?.active_player_id === p.player_id && match.view?.phase === 'em_andamento'
          "
          :deadline="match.turn?.deadline"
          :total="match.view?.settings.turn_timer"
          :size="34"
          class="player__timer"
        />
      </li>
    </ol>
  </section>
</template>

<style scoped>
.players {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: var(--space-4);
}
.players__title {
  margin-bottom: var(--space-3);
}
ol {
  position: relative;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  /* The bar rides the panel's edge: the list reaches over the side padding and keeps a
     stable gutter, so its rows line up with the title whether or not it scrolls. */
  scrollbar-gutter: stable;
  margin: 0 calc(var(--space-4) * -1) 0 0;
  padding: 0 calc(var(--space-4) - 10px) 0 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.player {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  transition:
    border-color var(--dur-base) var(--ease-out),
    background var(--dur-base) var(--ease-out);
}
.player.is-active {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 7%, transparent);
}
.player__info {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}
.player__name {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 17px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.player__suspect {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.player__status {
  display: inline-flex;
  align-self: flex-start;
  align-items: center;
  gap: 4px;
  margin-top: 3px;
  padding: 1px 6px;
  border-radius: var(--radius-sm);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  white-space: nowrap;
}
.player__intuition {
  color: #b48ee0;
  font-weight: 600;
}
.player__timer :deep(.timer__label) {
  display: none;
}
.tone--accent {
  color: var(--accent);
  border: 1px solid var(--accent);
}
.tone--danger {
  color: var(--danger);
}
.tone--info {
  color: var(--info);
  border: 1px solid var(--info);
}
.tone--warning {
  color: var(--warning);
}
.tone--muted {
  color: var(--text-subtle);
}
</style>
