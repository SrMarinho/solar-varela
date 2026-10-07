<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'

import SvIcon from '@/design-system/SvIcon.vue'
import { useAnimationStore } from '@/stores/animation'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'

import { BoardRenderer, readColors, type BoardSnapshot } from './BoardRenderer'
import { isRoomKey, roomOf, tileOf, toKey, type PosKey } from './positions'
import { roomDistances } from './routes'

const emit = defineEmits<{ move: [path: PosKey[]] }>()

const host = ref<HTMLDivElement | null>(null)
const renderer = shallowRef<BoardRenderer | null>(null)
const match = useMatchStore()
const catalog = useCatalogStore()
const animation = useAnimationStore()
const preferences = usePreferencesStore()
const focusIndex = ref(-1)

const reachable = computed(() => {
  const map = new Map<PosKey, PosKey[]>()
  const list = match.affordances?.reachable ?? null
  if (!list || !match.isMyTurn || animation.blocking) return map
  for (const target of list) map.set(toKey(target.to), target.path.map(toKey))
  return map
})
const distances = computed(() => (catalog.data ? roomDistances(catalog.data.board) : new Map()))

interface Destination {
  key: PosKey
  steps: number
  label: string
  /** Steps still missing to enter the room after this move (approach entries only). */
  remaining?: number
}

/**
 * Reachable rooms first, then, for each room out of reach, the reachable square that
 * gets closest to it. Plain corridor squares stay clickable on the board only.
 */
const destinations = computed<Destination[]>(() => {
  const rooms: Destination[] = []
  const approach: Destination[] = []
  const reachableRooms = new Set<string>()
  for (const [key, path] of reachable.value) {
    const room = roomOf(key)
    if (!room) continue
    reachableRooms.add(room)
    rooms.push({ key, steps: path.length, label: describe(key) })
  }
  const mine = match.view?.me.suspect_id
  const pawn = mine ? match.view?.board?.pawns[mine] : undefined
  const current = pawn ? roomOf(toKey(pawn)) : null
  for (const [room, dist] of distances.value) {
    if (reachableRooms.has(room) || room === current) continue
    let best: Destination | null = null
    for (const [key, path] of reachable.value) {
      if (isRoomKey(key)) continue
      const remaining = dist.get(key)
      if (remaining == null) continue
      if (
        !best ||
        remaining < best.remaining! ||
        (remaining === best.remaining && path.length < best.steps)
      )
        best = { key, steps: path.length, remaining, label: `Rumo a ${catalog.card(room).name}` }
    }
    if (best) approach.push(best)
  }
  rooms.sort((a, b) => a.steps - b.steps)
  approach.sort((a, b) => a.remaining! - b.remaining!)
  return [...rooms, ...approach]
})

const pendingPieces = computed(() => {
  const set = new Set<string>()
  const queued = animation.current ? [animation.current, ...animation.queue] : animation.queue
  for (const e of queued) {
    if (e.type === 'WeaponMoved') set.add(`weapon:${e.data.weapon_id as string}`)
    else if (e.data.suspect_id) set.add(`pawn:${e.data.suspect_id as string}`)
  }
  return set
})

function describe(key: PosKey): string {
  const room = roomOf(key)
  if (room) return catalog.card(room).name
  const [x, y] = tileOf(key)
  return `Corredor ${String.fromCharCode(65 + x)}${y + 1}`
}

const snapshot = computed<BoardSnapshot | null>(() => {
  const view = match.view
  if (!view?.board) return null
  const inactive = new Set<string>()
  for (const p of view.players) {
    if (p.suspect_id && (p.status === 'eliminado' || p.connection === 'desconectado'))
      inactive.add(p.suspect_id)
  }
  const active = view.turn
    ? view.players.find((p) => p.player_id === view.turn!.active_player_id)
    : null
  return {
    pawns: Object.fromEntries(Object.entries(view.board.pawns).map(([k, v]) => [k, toKey(v)])),
    weapons: Object.fromEntries(Object.entries(view.board.weapons).map(([k, v]) => [k, toKey(v)])),
    reachable: reachable.value,
    activeSuspect: active?.suspect_id ?? null,
    mySuspect: view.me.suspect_id,
    inactiveSuspects: inactive,
    roomNames: Object.fromEntries(catalog.rooms.map((r) => [r.id, r.name])),
    pending: pendingPieces.value,
  }
})

function select(key: PosKey) {
  const path = reachable.value.get(key)
  if (path) emit('move', path)
}

onMounted(async () => {
  if (!host.value || !catalog.data) return
  const instance = new BoardRenderer(
    host.value,
    catalog.data.board,
    readColors(),
    { onSelect: select, onHover: () => undefined },
    preferences.reducedMotion,
  )
  renderer.value = instance
  if (snapshot.value) instance.update(snapshot.value)
  instance.setFollowed(activeSuspect.value)
  instance.setSpotlight(match.spotlight)
  await instance.init()
})

/** Camera starts on the active player's pawn; the toggle switches to the whole board. */
const activeSuspect = computed(() => snapshot.value?.activeSuspect ?? null)
const cameraMode = ref<'follow' | 'overview'>('follow')

function toggleCamera() {
  const r = renderer.value
  if (!r) return
  if (cameraMode.value === 'follow') {
    r.showOverview()
    cameraMode.value = 'overview'
  } else {
    r.followPawn(activeSuspect.value)
    cameraMode.value = 'follow'
  }
}

watch(snapshot, (value) => value && renderer.value?.update(value))
watch(activeSuspect, (suspect) => renderer.value?.setFollowed(suspect))
watch(
  () => match.spotlight,
  (suspect) => renderer.value?.setSpotlight(suspect),
)
watch(
  () => preferences.resolvedTheme,
  () => requestAnimationFrame(() => renderer.value?.setTheme(readColors())),
)
watch(
  () => preferences.reducedMotion,
  (value) => renderer.value?.setReducedMotion(value),
)
watch(reachable, () => {
  focusIndex.value = -1
  renderer.value?.setFocus(null)
})

const unsubscribe = [
  animation.on('PawnMoved', async (e) => {
    await renderer.value?.animatePawnPath(e.data.suspect_id as string, e.data.path as string[])
  }),
  animation.on('SecretPassageUsed', async (e) => {
    await renderer.value?.animateFly(
      'pawn',
      e.data.suspect_id as string,
      `@${e.data.to_room as string}`,
    )
  }),
  animation.on('PawnSummoned', async (e) => {
    await renderer.value?.animateFly(
      'pawn',
      e.data.suspect_id as string,
      `@${e.data.to_room as string}`,
    )
  }),
  animation.on('WeaponMoved', async (e) => {
    await renderer.value?.animateFly(
      'weapon',
      e.data.weapon_id as string,
      `@${e.data.to_room as string}`,
    )
  }),
  animation.onSkip(() => renderer.value?.skip()),
]

onBeforeUnmount(() => {
  unsubscribe.forEach((off) => off())
  renderer.value?.destroy()
})

/** Keyboard navigation restricted to reachable destinations (GDD 7.8). */
function onKeydown(event: KeyboardEvent) {
  const list = destinations.value
  if (!list.length) return
  if (['ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowUp'].includes(event.key)) {
    event.preventDefault()
    const delta = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : -1
    focusIndex.value = (focusIndex.value + delta + list.length) % list.length
    renderer.value?.setFocus(list[focusIndex.value]!.key)
  } else if (event.key === 'Enter' && focusIndex.value >= 0) {
    event.preventDefault()
    select(list[focusIndex.value]!.key)
  }
}

function stepsText(item: Destination) {
  const steps = `${item.steps} ${item.steps === 1 ? 'passo' : 'passos'}`
  return item.remaining != null ? `${item.steps} → faltam ${item.remaining}` : steps
}

const focusedLabel = computed(() => {
  const item = destinations.value[focusIndex.value]
  return item ? `${item.label}, ${stepsText(item)}` : ''
})
</script>

<template>
  <div class="board" data-tutorial="move">
    <div
      ref="host"
      class="board__canvas"
      tabindex="0"
      role="application"
      aria-roledescription="tabuleiro"
      :aria-label="
        destinations.length
          ? `Tabuleiro. ${destinations.length} destinos possíveis. Use as setas para escolher e Enter para mover.`
          : 'Tabuleiro do Solar Varela'
      "
      @keydown="onKeydown"
    />
    <p class="sr-only" aria-live="polite">{{ focusedLabel }}</p>

    <div class="board__tools" role="toolbar" aria-label="Controles do tabuleiro">
      <button aria-label="Aproximar" title="Aproximar" @click="renderer?.zoom(0.25)">
        <SvIcon name="zoom-in" :size="16" />
      </button>
      <button aria-label="Afastar" title="Afastar" @click="renderer?.zoom(-0.2)">
        <SvIcon name="zoom-out" :size="16" />
      </button>
      <button
        class="camera-toggle"
        :aria-label="cameraMode === 'follow' ? 'Ver tabuleiro todo' : 'Aproximar do peão da vez'"
        :title="cameraMode === 'follow' ? 'Ver tabuleiro todo' : 'Aproximar do peão da vez'"
        @click="toggleCamera"
      >
        <SvIcon :name="cameraMode === 'follow' ? 'recenter' : 'move'" :size="16" />
      </button>
    </div>

    <details v-if="destinations.length" class="board__list">
      <summary class="label">Para onde ir ({{ destinations.length }})</summary>
      <ul>
        <li v-for="item in destinations" :key="item.key">
          <button @click="select(item.key)" @focus="renderer?.setFocus(item.key)">
            {{ item.label }}
            <span class="muted">· {{ stepsText(item) }}</span>
          </button>
        </li>
      </ul>
    </details>
  </div>
</template>

<style scoped>
.board {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 320px;
  border-radius: var(--radius-lg);
  overflow: hidden;
  background: var(--surface-1);
  border: 1px solid var(--border);
}
.board__canvas {
  position: absolute;
  inset: 0;
  touch-action: none;
}
.board__canvas:focus-visible {
  outline-offset: -3px;
}
/* Small floating pill: it must not cover the board. */
.board__tools {
  position: absolute;
  right: var(--space-2);
  bottom: var(--space-2);
  display: flex;
  gap: 2px;
  padding: 2px;
  border-radius: var(--radius-full);
  background: color-mix(in srgb, var(--surface-2) 70%, transparent);
  backdrop-filter: blur(8px);
  border: 1px solid var(--border);
  opacity: 0.85;
  transition: opacity var(--dur-fast);
}
/* A column in the top corner fits in the margin the square board leaves on wide screens.
   Phones keep it at the bottom: the panel buttons float over the top corner there. */
@media (min-width: 768px) {
  .board__tools {
    top: var(--space-2);
    bottom: auto;
    flex-direction: column;
  }
}
.board__tools:hover,
.board__tools:focus-within {
  opacity: 1;
}
.board__tools button {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: var(--radius-full);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
/* Fingers need bigger targets. */
@media (pointer: coarse) {
  .board__tools button {
    width: 40px;
    height: 40px;
  }
}
.board__tools button:hover {
  background: var(--surface-3);
  color: var(--text);
}
.board__list {
  position: absolute;
  left: var(--space-3);
  bottom: var(--space-3);
  max-width: min(320px, 60%);
  max-height: 50%;
  overflow: auto;
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--surface-2) 94%, transparent);
  border: 1px solid var(--border);
}
.board__list summary {
  padding: var(--space-2) var(--space-3);
  cursor: pointer;
  color: var(--accent);
}
.board__list ul {
  list-style: none;
  margin: 0;
  padding: 0 var(--space-2) var(--space-2);
}
.board__list li button {
  width: 100%;
  min-height: 36px;
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  font-size: 14px;
  cursor: pointer;
}
.board__list li button:hover,
.board__list li button:focus-visible {
  background: var(--surface-3);
}
</style>
