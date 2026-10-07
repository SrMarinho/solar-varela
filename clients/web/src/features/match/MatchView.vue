<script setup lang="ts">
import { createReusableTemplate, useBreakpoints } from '@vueuse/core'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import GameBoard from '@/board/GameBoard.vue'
import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import TimerRing from '@/design-system/TimerRing.vue'
import AccusationFlow from '@/features/accusation/AccusationFlow.vue'
import AbilityBar from '@/features/abilities/AbilityBar.vue'
import AbilityActivation from '@/features/abilities/AbilityActivation.vue'
import AccusationReveal from '@/features/accusation/AccusationReveal.vue'
import AppHeader from '@/features/common/AppHeader.vue'
import CardRevealOverlay from '@/features/refutation/CardRevealOverlay.vue'
import RefutationTrack from '@/features/refutation/RefutationTrack.vue'
import RefuterModal from '@/features/refutation/RefuterModal.vue'
import MatchReportModal from '@/features/result/MatchReportModal.vue'
import ResultOverlay from '@/features/result/ResultOverlay.vue'
import SuggestionPanel from '@/features/suggestion/SuggestionPanel.vue'
import SuggestionScene from '@/features/suggestion/SuggestionScene.vue'
import { useMatchStore } from '@/stores/match'

import ActionBar from './ActionBar.vue'
import AutoPlayToggle from './AutoPlayToggle.vue'
import GameLog from './GameLog.vue'
import HandPanel from './HandPanel.vue'
import HandToggle from './HandToggle.vue'
import NotebookPanel from './NotebookPanel.vue'
import PlayersPanel from './PlayersPanel.vue'
import StatusBanners from './StatusBanners.vue'
import WatchPanel from './WatchPanel.vue'

// The title sits in the page header on desktop, freeing that height for the board.
const [DefineHead, ReuseHead] = createReusableTemplate()

const match = useMatchStore()
const router = useRouter()
const breakpoints = useBreakpoints({ tablet: 768, desktop: 1200 })
const isDesktop = breakpoints.greaterOrEqual('desktop')
const isMobile = breakpoints.smaller('tablet')

const suggesting = ref(false)
const sheet = ref<'notebook' | 'log' | 'players' | null>(null)
const tablet = ref<'notebook' | 'log'>('notebook')
const resultOpen = ref(false)
const reportOpen = ref(false)
const handOpen = ref(false)
const finished = computed(() => match.view?.phase === 'finalizada')
// Spectators watch: no hand, no actions, no notebook of their own.
const watching = computed(() => !!match.view?.me.spectator)
const abilitiesMode = computed(
  () =>
    match.view?.settings.mode === 'habilidades' &&
    match.view?.phase === 'em_andamento' &&
    !watching.value,
)
const ACCUSATION = new Set(['AccusationMade', 'AccusationFailed'])
// A finished match has no turn: the header keeps the last one played.
const turnNumber = ref(0)
watch(
  () => match.turn?.number,
  (n) => n !== undefined && (turnNumber.value = n),
  { immediate: true },
)

function openReport() {
  resultOpen.value = false
  reportOpen.value = true
}

const title = computed(() => {
  const view = match.view
  if (!view) return ''
  if (view.phase === 'finalizada') return 'Caso encerrado'
  if (!match.isMyTurn) return `Vez de ${match.playerName(view.turn?.active_player_id)}`
  switch (view.turn?.state) {
    case 'escolhendo_movimento':
      return 'Explore o solar'
    case 'movendo':
      return 'Escolha seu destino'
    case 'no_comodo':
      return 'Investigue o cômodo'
    case 'aguardando_refutacao':
      return 'Aguardando refutação'
    case 'pos_palpite':
      return 'Reflita sobre a pista'
    default:
      return 'Sua vez'
  }
})

watch(
  () => match.view?.phase,
  (phase, previous) => {
    if (phase !== 'finalizada') return
    // A live accusation first plays the envelope reveal, which opens the result itself.
    const sinceTurn = match.events.slice(
      match.events.map((e) => e.type).lastIndexOf('TurnStarted') + 1,
    )
    const accused = sinceTurn.some((e) => ACCUSATION.has(e.type))
    if (previous === 'em_andamento' && accused) return
    window.setTimeout(() => (resultOpen.value = true), previous ? 900 : 0)
  },
  { immediate: true },
)

function move(path: string[]) {
  void match.send({ type: 'MoveTo', path })
}

async function openAccusation() {
  await match.send({ type: 'OpenAccusation' })
}
</script>

<template>
  <div class="match">
    <DefineHead>
      <h1 class="display-lg">{{ title }}</h1>
      <span v-if="match.isMyTurn && match.view?.phase === 'em_andamento'" class="turn-timer">
        <TimerRing
          :deadline="match.turn?.deadline"
          :total="match.view?.settings.turn_timer"
          :size="36"
        />
      </span>
      <div v-if="finished" class="center__actions">
        <BaseButton size="sm" variant="ghost" @click="resultOpen = true">Resultado</BaseButton>
        <BaseButton size="sm" variant="primary" @click="openReport">
          Relatório da partida
        </BaseButton>
      </div>
    </DefineHead>

    <AppHeader
      :meta="`Sala ${match.view?.code} · Turno ${String(turnNumber).padStart(2, '0')}`"
      @leave="router.push({ name: 'menu' })"
    >
      <template v-if="isDesktop" #title><ReuseHead /></template>
      <AutoPlayToggle v-if="!watching" />
    </AppHeader>

    <div class="layout" :class="{ 'layout--desktop': isDesktop, 'layout--mobile': isMobile }">
      <aside v-if="isDesktop" class="col col--left">
        <PlayersPanel class="panel" />
        <GameLog class="panel log-panel" />
        <ActionBar
          v-if="!watching"
          class="panel"
          docked
          @suggest="suggesting = true"
          @accuse="openAccusation"
        />
      </aside>

      <main class="center">
        <div v-if="!isDesktop" class="center__head"><ReuseHead /></div>
        <StatusBanners />
        <!-- Phones have one column: the track sits above the board there. -->
        <RefutationTrack v-if="isMobile" />
        <div class="board-wrap">
          <GameBoard @move="move" />
          <HandToggle
            v-if="isDesktop && !watching"
            class="board-hand"
            compact
            :open="handOpen"
            tutorial="hand"
            @click="handOpen = !handOpen"
          />
        </div>
        <ActionBar
          v-if="!isDesktop && !watching"
          class="panel action-bar"
          :hand-open="handOpen"
          @hand="handOpen = !handOpen"
          @suggest="suggesting = true"
          @accuse="openAccusation"
        />
        <AbilityBar v-if="abilitiesMode && !isDesktop" class="panel" />
      </main>

      <!-- Side columns have a fixed height: docking the suggestion track there keeps the
           board from jumping whenever a suggestion starts or ends. -->
      <aside v-if="isDesktop" class="col col--right panel">
        <AbilityBar v-if="abilitiesMode" class="ability-panel" />
        <WatchPanel v-if="watching" />
        <NotebookPanel v-else />
        <RefutationTrack docked />
      </aside>
      <aside v-else-if="!isMobile" class="col col--tabs panel">
        <div class="tabs" role="tablist">
          <button role="tab" :aria-selected="tablet === 'notebook'" @click="tablet = 'notebook'">
            Bloco
          </button>
          <button role="tab" :aria-selected="tablet === 'log'" @click="tablet = 'log'">
            Registro
          </button>
        </div>
        <WatchPanel v-if="tablet === 'notebook' && watching" />
        <NotebookPanel v-else-if="tablet === 'notebook'" />
        <template v-else>
          <PlayersPanel />
          <GameLog />
        </template>
        <RefutationTrack docked />
      </aside>
    </div>

    <nav v-if="isMobile" class="fab" aria-label="Painéis">
      <button aria-label="Jogadores" @click="sheet = 'players'"><SvIcon name="host" /></button>
      <button aria-label="Bloco do detetive" data-tutorial="notebook" @click="sheet = 'notebook'">
        <SvIcon name="notebook" />
      </button>
      <button aria-label="Registro" @click="sheet = 'log'"><SvIcon name="log" /></button>
    </nav>
    <AppModal
      v-if="isMobile"
      :open="sheet !== null"
      :title="
        sheet === 'notebook' ? 'Bloco do detetive' : sheet === 'log' ? 'Registro' : 'Jogadores'
      "
      @update:open="(v) => !v && (sheet = null)"
    >
      <WatchPanel v-if="sheet === 'notebook' && watching" />
      <NotebookPanel v-else-if="sheet === 'notebook'" />
      <GameLog v-else-if="sheet === 'log'" />
      <PlayersPanel v-else />
    </AppModal>

    <HandPanel v-if="!watching" v-model:open="handOpen" />
    <SuggestionPanel v-model:open="suggesting" />
    <RefuterModal />
    <CardRevealOverlay />
    <AccusationFlow />
    <SuggestionScene />
    <AbilityActivation />
    <AccusationReveal @finished="finished && (resultOpen = true)" />
    <ResultOverlay v-model:open="resultOpen" @report="openReport" />
    <MatchReportModal v-model:open="reportOpen" />
  </div>
</template>

<style scoped>
.match {
  height: 100dvh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 1fr minmax(300px, 340px);
  gap: var(--space-4);
  padding: var(--space-4);
}
/* Slim sides: the board is square, so every pixel they give up widens it. */
.layout--desktop {
  grid-template-columns: 250px minmax(0, 1fr) 320px;
  gap: var(--space-3);
  padding: var(--space-3);
}
.layout--mobile {
  grid-template-columns: 1fr;
  padding: var(--space-2);
}
.col {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  min-height: 0;
  overflow: auto;
}
.col--right {
  gap: 0;
}
.col--right > .notebook,
.col--tabs > .notebook {
  flex: 1;
  height: auto;
}
/* The left column never scrolls as a whole: the log takes what is left and, once it is
   down to its minimum, the player list shrinks and scrolls on its own. */
.col--left {
  overflow: hidden;
}
.col--left > .players {
  flex: 0 1 auto;
}
.col--right > .ability-panel {
  flex-shrink: 0;
  border-bottom: 1px solid var(--border);
}
.col--left > .action-bar,
.col--left > :last-child {
  flex-shrink: 0;
}
.log-panel {
  flex: 1 1 0;
  min-height: 160px;
}
.center {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  min-width: 0;
  min-height: 0;
}
.center__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2) var(--space-3);
}
.center__head h1 {
  white-space: nowrap;
}
/* The title in the page header. */
.header__title h1 {
  overflow: hidden;
  font-size: 26px;
  line-height: 30px;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.center__actions {
  display: flex;
  flex-wrap: nowrap;
  gap: var(--space-2);
}
.board-wrap {
  position: relative;
  flex: 1;
  min-height: 320px;
  border-radius: var(--radius-lg);
  overflow: hidden;
}
.action-bar {
  flex: none;
}
.board-hand {
  position: absolute;
  right: var(--space-2);
  bottom: var(--space-2);
  z-index: 2;
}
.col--tabs .tabs {
  display: flex;
  border-bottom: 1px solid var(--border);
}
.col--tabs .tabs button {
  flex: 1;
  min-height: var(--touch);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.col--tabs .tabs button[aria-selected='true'] {
  color: var(--accent);
  border-bottom-color: var(--accent);
}
.fab {
  position: fixed;
  right: var(--space-3);
  top: 72px;
  z-index: 20;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.fab button {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-full);
  corner-shape: round;
  background: var(--surface-2);
  color: var(--text);
  box-shadow: var(--shadow-2);
  cursor: pointer;
}
@media (max-width: 767px) {
  .match {
    height: auto;
    min-height: 100dvh;
    overflow: visible;
  }
  .center__head h1 {
    font-size: 24px;
    line-height: 28px;
  }
  .board-wrap {
    min-height: 62dvh;
  }
  .action-bar {
    position: sticky;
    bottom: 0;
    z-index: 10;
  }
}
</style>
