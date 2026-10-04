<script setup lang="ts">
import { computed } from 'vue'

import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

const props = defineProps<{ docked?: boolean }>()

const match = useMatchStore()
const catalog = useCatalogStore()

/**
 * The latest suggestion and how the consultation went (all public information).
 * ``live`` while it belongs to the current turn; docked, the last one stays on screen.
 */
const current = computed(() => {
  const view = match.view
  if (!view || (!view.turn && !props.docked)) return null
  const events = match.events
  let start = -1
  let live = view.phase === 'em_andamento'
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i]!
    if (e.type === 'TurnStarted') {
      if (!props.docked) break
      live = false
    }
    if (e.type === 'SuggestionMade') {
      start = i
      break
    }
  }
  if (start < 0) return null
  const made = events[start]!
  const after = events.slice(start + 1)
  const passed = new Set(
    after.filter((e) => e.type === 'PlayerCouldNotRefute').map((e) => e.data.player_id as string),
  )
  const shown = after.find((e) => e.type === 'CardShown')
  const revealed = after.find((e) => e.type === 'CardRevealed')
  const unrefuted = after.some((e) => e.type === 'SuggestionUnrefuted')
  const suggester = made.data.player_id as string
  const order = view.turn_order
  const idx = order.indexOf(suggester)
  const consulted = order.slice(idx + 1).concat(order.slice(0, idx))
  return {
    live,
    suggester,
    cards: [made.data.suspect_id, made.data.weapon_id, made.data.room_id] as string[],
    consulted,
    passed,
    refuter: (shown?.data.refuter_id as string | undefined) ?? view.refutation?.refuter_id ?? null,
    done: !!shown || unrefuted,
    unrefuted,
    revealedCard: (revealed?.data.card_id as string | undefined) ?? null,
  }
})

function whom(playerId: string) {
  return playerId === match.myId ? 'você' : match.playerName(playerId)
}

const MARK = { passed: '✗', shown: '✓', thinking: '…', idle: '' } as const
const STATE_LABEL = {
  passed: 'não pôde refutar',
  shown: 'mostrou uma carta',
  thinking: 'decidindo',
  idle: 'aguardando',
} as const

function state(playerId: string): keyof typeof MARK {
  const c = current.value!
  if (c.passed.has(playerId)) return 'passed'
  if (c.refuter === playerId) return c.done ? 'shown' : 'thinking'
  return 'idle'
}
</script>

<template>
  <!-- One compact row: the board below must keep its room (wraps only on narrow screens). -->
  <section
    v-if="current"
    class="track"
    :class="{ 'track--docked': docked, 'track--past': !current.live }"
    aria-live="polite"
    :aria-label="current.live ? 'Palpite em andamento' : 'Último palpite'"
  >
    <p class="track__who">
      <span v-if="!current.live" class="track__tag">Último palpite</span>
      <strong>{{ whom(current.suggester) === 'você' ? 'Você' : whom(current.suggester) }}</strong>
      <span class="subtle">{{ current.live ? 'sugere' : 'sugeriu' }}</span>
    </p>
    <ul class="track__cards" aria-label="Cartas do palpite">
      <li
        v-for="card in current.cards"
        :key="card"
        class="chip"
        :class="{ 'chip--revealed': card === current.revealedCard }"
        :title="catalog.card(card).name"
      >
        {{ catalog.card(card).shortName }}
      </li>
    </ul>
    <ol class="track__line" aria-label="Ordem de refutação">
      <li
        v-for="id in current.consulted"
        :key="id"
        :class="`is-${state(id)}`"
        :title="`${match.playerName(id)}: ${STATE_LABEL[state(id)]}`"
        :aria-label="`${match.playerName(id)}: ${STATE_LABEL[state(id)]}`"
      >
        <SuspectAvatar
          :suspect-id="match.playersById.get(id)?.suspect_id"
          :size="26"
          :dimmed="state(id) === 'passed'"
        />
        <TimerRing
          v-if="state(id) === 'thinking' && match.view?.refutation"
          class="track__timer"
          :deadline="match.view.refutation.deadline"
          :total="match.view.settings.refute_timer"
          :size="30"
        />
        <span v-if="MARK[state(id)]" class="mark" aria-hidden="true">{{ MARK[state(id)] }}</span>
      </li>
    </ol>
    <p class="track__result body-sm">
      <span v-if="current.unrefuted" class="banner">Ninguém pôde refutar</span>
      <template v-else-if="current.done && current.refuter">
        <template v-if="current.revealedCard && current.suggester === match.myId">
          {{ match.playerName(current.refuter) }} lhe mostrou
          <span class="chip chip--revealed">{{ catalog.card(current.revealedCard).shortName }}</span>
        </template>
        <template v-else>
          {{ match.playerName(current.refuter) }} mostrou uma carta a
          {{ whom(current.suggester) }}
        </template>
      </template>
    </p>
  </section>
  <section v-else-if="docked" class="track track--docked track--empty" aria-label="Palpite">
    <p class="subtle body-sm">Nenhum palpite ainda. Eles aparecem aqui.</p>
  </section>
</template>

<style scoped>
.track {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  min-height: 44px;
  padding: var(--space-1) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
}
.track__who {
  display: flex;
  gap: var(--space-1);
  margin: 0;
  font-size: 13px;
  white-space: nowrap;
}
ul,
ol {
  display: flex;
  align-items: center;
  margin: 0;
  padding: 0;
  list-style: none;
}
.track__cards {
  flex-wrap: wrap;
  gap: var(--space-1);
}
.chip {
  padding: 2px var(--space-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-full);
  font-size: 12px;
  white-space: nowrap;
  background: var(--surface-1);
}
.chip--revealed {
  border-color: var(--accent);
  color: var(--accent);
}
.track__line {
  gap: var(--space-2);
}
.track__line li {
  position: relative;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
}
.track__timer {
  position: absolute;
  inset: 0;
  pointer-events: none;
}
.is-thinking {
  border-radius: var(--radius-full);
  animation: glow 1.2s ease-in-out infinite;
}
.mark {
  position: absolute;
  right: -4px;
  bottom: -4px;
  display: grid;
  place-items: center;
  width: 14px;
  height: 14px;
  border-radius: var(--radius-full);
  background: var(--surface-3);
  font-size: 10px;
  font-weight: 700;
  line-height: 1;
}
.is-passed .mark {
  color: var(--danger);
}
.is-shown .mark {
  color: var(--success);
}
.is-thinking .mark {
  color: var(--info);
}
.track__result {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
  margin: 0 0 0 auto;
  color: var(--text-muted);
}
.banner {
  padding: 2px var(--space-3);
  border: 1px solid var(--accent);
  border-radius: var(--radius-full);
  color: var(--accent);
  font-family: var(--font-display);
  font-size: 15px;
}
.track--docked {
  flex: none;
  /* Fixed slot: the notebook above never changes size as suggestions come and go. */
  height: 148px;
  overflow: auto;
  align-content: flex-start;
  margin: 0 var(--space-3) var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-color: var(--border-strong);
}
.track--past > * {
  opacity: 0.6;
}
.track--empty {
  align-content: center;
  justify-content: center;
  text-align: center;
}
.track__tag {
  margin-right: var(--space-1);
  color: var(--text-subtle);
  font-size: 11px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.track--docked .track__result {
  flex-basis: 100%;
  margin-left: 0;
}
@keyframes glow {
  50% {
    box-shadow: 0 0 12px rgb(79 163 165 / 0.45);
  }
}
</style>
