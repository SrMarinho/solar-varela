<script setup lang="ts">
import { computed } from 'vue'

import CardBack from '@/design-system/CardBack.vue'
import GameCard from '@/design-system/GameCard.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()

/** Current turn's suggestion and how the consultation went (all public information). */
const current = computed(() => {
  const view = match.view
  if (!view?.turn) return null
  const events = match.events
  let start = -1
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i]!
    if (e.type === 'TurnStarted') break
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

function state(playerId: string) {
  const c = current.value!
  if (c.passed.has(playerId)) return 'passed'
  if (c.refuter === playerId) return c.done ? 'shown' : 'thinking'
  return 'idle'
}
</script>

<template>
  <section v-if="current" class="track" aria-live="polite" aria-label="Palpite em andamento">
    <div class="track__suggestion">
      <span class="label subtle">{{ match.playerName(current.suggester) }} sugere</span>
      <div class="track__cards">
        <GameCard v-for="card in current.cards" :key="card" :card-id="card" size="xs" />
      </div>
    </div>
    <ol class="track__line">
      <li v-for="id in current.consulted" :key="id" :class="`is-${state(id)}`">
        <SuspectAvatar
          :suspect-id="match.playersById.get(id)?.suspect_id"
          :size="30"
          :dimmed="state(id) === 'passed'"
        />
        <span class="body-sm">{{ match.playerName(id) }}</span>
        <TimerRing
          v-if="state(id) === 'thinking' && match.view?.refutation"
          :deadline="match.view.refutation.deadline"
          :total="match.view.settings.refute_timer"
          :size="26"
        />
        <span class="mark" aria-hidden="true">
          {{
            state(id) === 'passed'
              ? '✗'
              : state(id) === 'shown'
                ? '✓'
                : state(id) === 'thinking'
                  ? '…'
                  : ''
          }}
        </span>
      </li>
    </ol>
    <div class="track__result">
      <p v-if="current.unrefuted" class="banner">Ninguém pôde refutar.</p>
      <p v-else-if="current.done && current.refuter" class="body-sm">
        <template v-if="current.revealedCard && current.suggester === match.myId">
          {{ match.playerName(current.refuter) }} lhe mostrou
        </template>
        <template v-else
          >{{ match.playerName(current.refuter) }} mostrou uma carta a
          {{ whom(current.suggester) }}</template
        >
      </p>
      <GameCard v-if="current.revealedCard" :card-id="current.revealedCard" size="xs" highlighted />
      <CardBack v-else-if="current.done && current.refuter" size="xs" />
    </div>
  </section>
</template>

<style scoped>
.track {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
}
.track__suggestion {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}
.track__cards {
  display: flex;
  gap: var(--space-1);
}
.track__line {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  list-style: none;
  margin: 0;
  padding: 0;
}
.track__line li {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
}
.is-thinking {
  border-color: var(--info) !important;
  animation: glow 1.2s ease-in-out infinite;
}
.is-shown {
  border-color: var(--success) !important;
}
.mark {
  font-weight: 700;
}
.is-passed .mark {
  color: var(--danger);
}
.is-shown .mark {
  color: var(--success);
}
.track__result {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-left: auto;
}
.banner {
  padding: var(--space-2) var(--space-4);
  border: 1px solid var(--accent);
  border-radius: var(--radius-sm);
  color: var(--accent);
  font-family: var(--font-display);
  font-size: 18px;
}
@keyframes glow {
  50% {
    box-shadow: 0 0 12px rgb(79 163 165 / 0.45);
  }
}
</style>
