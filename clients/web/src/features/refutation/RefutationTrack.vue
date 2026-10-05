<script setup lang="ts">
import { computed, ref } from 'vue'

import AppModal from '@/design-system/AppModal.vue'
import GameCard from '@/design-system/GameCard.vue'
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
    // Cortina de fumaça: the suggester alone sees the trio (their SuggestionMade comes after).
    if (e.type === 'SuggestionHidden') return null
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
  let turnStart: (typeof events)[number] | undefined
  for (let i = start - 1; i >= 0 && !turnStart; i--) {
    if (events[i]!.type === 'TurnStarted') turnStart = events[i]
  }
  const order = view.turn_order
  const idx = order.indexOf(suggester)
  const consulted = order.slice(idx + 1).concat(order.slice(0, idx))
  return {
    live,
    turn: (turnStart?.data.number as number | undefined) ?? null,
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
  passed: 'não tem nenhuma das 3 cartas',
  shown: 'mostrou uma carta',
  thinking: 'decidindo',
  idle: 'aguardando',
} as const

const expanded = ref(false)
const title = computed(() =>
  current.value?.live === false ? 'Último palpite' : 'Palpite em andamento',
)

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
    <button
      v-if="docked"
      class="track__open"
      :aria-label="`Ampliar ${title.toLowerCase()}`"
      title="Clique para ver em detalhe"
      @click="expanded = true"
    />
    <p class="track__who">
      <span v-if="!current.live" class="track__tag">Último palpite</span>
      <strong>{{ whom(current.suggester) === 'você' ? 'Você' : whom(current.suggester) }}</strong>
      <span class="subtle">{{ current.live ? 'sugere' : 'sugeriu' }}</span>
    </p>
    <ul class="track__cards" aria-label="Cartas do palpite">
      <!-- Docked there is room for the card art, which is quicker to recognise. -->
      <template v-if="docked">
        <li v-for="card in current.cards" :key="card" :title="catalog.card(card).name">
          <GameCard :card-id="card" size="xs" :highlighted="card === current.revealedCard" />
        </li>
      </template>
      <template v-else>
        <li
          v-for="card in current.cards"
          :key="card"
          class="chip"
          :class="{ 'chip--revealed': card === current.revealedCard }"
          :title="catalog.card(card).name"
        >
          {{ catalog.card(card).shortName }}
        </li>
      </template>
    </ul>
    <!-- Docked, the order and the outcome only show in the enlarged view (click). -->
    <ol v-if="!docked" class="track__line" aria-label="Ordem de refutação">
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
    <p v-if="!docked" class="track__result body-sm">
      <span v-if="current.unrefuted" class="banner">Ninguém pôde refutar</span>
      <template v-else-if="current.done && current.refuter">
        <template v-if="current.revealedCard && current.suggester === match.myId">
          {{ match.playerName(current.refuter) }} lhe mostrou
          <span class="chip chip--revealed">{{
            catalog.card(current.revealedCard).shortName
          }}</span>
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
  <AppModal
    v-if="docked && current"
    v-model:open="expanded"
    :title="title"
    :description="`${whom(current.suggester) === 'você' ? 'Você' : whom(current.suggester)} ${current.live ? 'sugere' : 'sugeriu'}${current.turn ? ` no turno ${current.turn}` : ''}.`"
    width="680px"
  >
    <div class="detail">
      <ul class="detail__cards" aria-label="Cartas do palpite">
        <li v-for="card in current.cards" :key="card">
          <GameCard :card-id="card" size="md" :highlighted="card === current.revealedCard" />
          <span class="detail__card-name">{{ catalog.card(card).name }}</span>
        </li>
      </ul>
      <ol class="detail__line" aria-label="Ordem de refutação">
        <li v-for="id in current.consulted" :key="id" :class="`is-${state(id)}`">
          <SuspectAvatar
            :suspect-id="match.playersById.get(id)?.suspect_id"
            :size="32"
            :dimmed="state(id) === 'passed'"
          />
          <span class="detail__name">{{ whom(id) === 'você' ? 'Você' : whom(id) }}</span>
          <span class="detail__state">
            <b v-if="MARK[state(id)]" class="mark-inline" aria-hidden="true">{{
              MARK[state(id)]
            }}</b>
            {{ STATE_LABEL[state(id)] }}
          </span>
        </li>
      </ol>
    </div>
  </AppModal>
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
  position: relative;
  flex: none;
  /* Fixed slot: the notebook above never changes size as suggestions come and go. */
  height: 140px;
  overflow: hidden;
  flex-direction: column;
  flex-wrap: nowrap;
  align-items: flex-start;
  gap: var(--space-2);
  margin: 0 var(--space-3) var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-color: var(--border-strong);
}
.track--past > * {
  opacity: 0.7;
}
.track--empty {
  align-items: center;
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
.track--docked .track__cards {
  align-self: center;
  flex-wrap: nowrap;
  gap: var(--space-2);
}
.track--docked.track--empty {
  display: flex;
}
.track__open {
  position: absolute;
  inset: 0;
  z-index: 1;
  border: 0;
  border-radius: inherit;
  background: transparent;
  cursor: zoom-in;
}
.track__open:hover {
  background: color-mix(in srgb, var(--accent) 6%, transparent);
}
.track--docked:has(.track__open:hover) {
  border-color: var(--accent);
}
.detail {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.detail__cards {
  justify-content: center;
  flex-wrap: wrap;
  gap: var(--space-3);
}
.detail__line {
  flex-direction: column;
  align-items: stretch;
  gap: var(--space-1);
}
.detail__line li {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-md);
  background: var(--surface-1);
}
.detail__cards li {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-1);
  max-width: 150px;
}
.detail__card-name {
  font-size: 13px;
  text-align: center;
  color: var(--text-muted);
}
.detail__name {
  font-weight: 600;
}
.detail__state {
  margin-left: auto;
  color: var(--text-muted);
  font-size: 13px;
}
.mark-inline {
  margin-right: 4px;
}
.detail__line .is-passed .mark-inline,
.detail__line li.is-passed .mark-inline {
  color: var(--danger);
}
.detail__line li.is-shown .mark-inline {
  color: var(--success);
}
.detail__line li.is-thinking .mark-inline {
  color: var(--info);
}
.detail__line li.is-shown {
  outline: 1px solid var(--success);
}
@keyframes glow {
  50% {
    box-shadow: 0 0 12px rgb(79 163 165 / 0.45);
  }
}
</style>
