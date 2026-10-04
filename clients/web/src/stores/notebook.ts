import { useDebounceFn } from '@vueuse/core'
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import { api } from '@/api/client'
import type { Mark, NotebookData } from '@/api/types'
import {
  collectOneOfs,
  deriveAutoMarks,
  ENVELOPE,
  resolveNotebook,
  type MarkGrid,
} from '@/domain/notebook'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'

export interface CellView {
  mark: Mark
  auto: boolean
}

const CYCLE: Mark[] = ['vazio', 'nao_tem', 'tem', 'talvez']

/** Local-first private notebook (GDD 3.10). Manual marks sync only with the owner. */
export const useNotebookStore = defineStore('notebook', () => {
  const match = useMatchStore()
  const session = useSessionStore()
  const preferences = usePreferencesStore()
  const catalog = useCatalogStore()

  const manual = ref<Record<string, Record<string, Mark>>>({})
  const notes = ref<Record<string, string>>({})
  const generalNotes = ref('')
  const loadedFor = ref<string | null>(null)
  const saving = ref(false)

  const columns = computed(() =>
    match.view?.turn_order.length ? match.view.turn_order : match.players.map((p) => p.player_id),
  )

  /** Card groups (suspects, weapons, rooms) used to deduce the envelope by elimination. */
  const groups = computed(() =>
    [catalog.suspects, catalog.weapons, catalog.rooms].map((cards) => cards.map((c) => c.id)),
  )

  /** Event-derived marks, overridden by the player's own, then chained to a fixpoint. */
  const resolved = computed(() => {
    const view = match.view
    const own: MarkGrid = {}
    for (const [card, row] of Object.entries(manual.value)) {
      for (const [column, mark] of Object.entries(row)) {
        if (mark !== 'vazio') (own[card] ??= {})[column] = mark
      }
    }
    if (!view || !preferences.notebookAutoMark || view.phase === 'lobby')
      return { grid: own, pending: [] }
    const base = deriveAutoMarks(match.events, view.me.player_id, columns.value, view.public_cards)
    for (const [card, row] of Object.entries(own)) base[card] = { ...base[card], ...row }
    const handSizes = Object.fromEntries(view.players.map((p) => [p.player_id, p.hand_size]))
    return resolveNotebook(
      base,
      collectOneOfs(match.events, view.me.player_id),
      columns.value,
      groups.value,
      handSizes,
    )
  })

  function cell(card: string, column: string): CellView {
    const own = manual.value[card]?.[column]
    if (own && own !== 'vazio') return { mark: own, auto: false }
    const derived = resolved.value.grid[card]?.[column]
    return derived ? { mark: derived, auto: true } : { mark: 'vazio', auto: false }
  }

  /** Player known to hold the card (deduced or noted by hand), if any. */
  function holder(card: string): string | null {
    return columns.value.find((column) => cell(card, column).mark === 'tem') ?? null
  }

  /** Players known not to hold the card. */
  function nonHolders(card: string): string[] {
    return columns.value.filter((column) => cell(card, column).mark === 'nao_tem')
  }

  /** Manually set who holds a card: cycles none -> each other player -> none. */
  function cycleHolder(card: string) {
    const me = match.view?.me.player_id
    const others = columns.value.filter((c) => c !== me)
    const current = others.find((c) => manual.value[card]?.[c] === 'tem')
    const next = others[(current ? others.indexOf(current) : -1) + 1] ?? null
    const row = { ...manual.value[card] }
    if (current) delete row[current]
    if (next) row[next] = 'tem'
    manual.value = { ...manual.value, [card]: row }
    persist()
  }

  const pending = computed(() => resolved.value.pending)

  function cycle(card: string, column: string) {
    const current = cell(card, column).mark
    const next = CYCLE[(CYCLE.indexOf(current) + 1) % CYCLE.length] ?? 'vazio'
    setMark(card, column, next)
  }

  function setMark(card: string, column: string, mark: Mark) {
    const row = { ...manual.value[card] }
    if (mark === 'vazio') delete row[column]
    else row[column] = mark
    manual.value = { ...manual.value, [card]: row }
    persist()
  }

  function setNote(card: string, text: string) {
    notes.value = { ...notes.value, [card]: text.slice(0, 280) }
    persist()
  }

  function setGeneralNotes(text: string) {
    generalNotes.value = text.slice(0, 2000)
    persist()
  }

  /** Card the player believes is in the envelope (used to prefill the accusation). */
  function envelopeGuess(cards: string[]): string | null {
    return cards.find((c) => cell(c, ENVELOPE).mark === 'tem') ?? null
  }

  function toPayload(): NotebookData {
    const marks: NotebookData['marks'] = {}
    for (const [card, row] of Object.entries(manual.value)) {
      const entries = Object.entries(row).filter(([, m]) => m !== 'vazio')
      if (entries.length)
        marks[card] = Object.fromEntries(entries.map(([k, m]) => [k, { mark: m, auto: false }]))
    }
    const cleanNotes = Object.fromEntries(Object.entries(notes.value).filter(([, t]) => t.trim()))
    return {
      marks,
      notes: cleanNotes,
      general_notes: generalNotes.value,
      auto_mark: preferences.notebookAutoMark,
    }
  }

  const persist = useDebounceFn(async () => {
    const matchId = session.matchId
    if (!matchId || match.view?.phase === 'lobby') return
    saving.value = true
    try {
      await api.saveNotebook(matchId, toPayload())
    } catch {
      // Local-first: keep editing; the next change retries the sync.
    } finally {
      saving.value = false
    }
  }, 800)

  async function load(matchId: string) {
    if (loadedFor.value === matchId) return
    loadedFor.value = matchId
    try {
      const data = await api.notebook(matchId)
      manual.value = Object.fromEntries(
        Object.entries(data.marks ?? {}).map(([card, row]) => [
          card,
          Object.fromEntries(Object.entries(row).map(([col, c]) => [col, c.mark])),
        ]),
      )
      notes.value = { ...data.notes }
      generalNotes.value = data.general_notes ?? ''
    } catch {
      loadedFor.value = null
    }
  }

  watch(
    () => [session.matchId, match.view?.round_start_version] as const,
    ([id, round], previous) => {
      if (id !== loadedFor.value || round !== previous?.[1]) {
        manual.value = {}
        notes.value = {}
        generalNotes.value = ''
        loadedFor.value = null
      }
    },
    { flush: 'sync' },
  )

  return {
    columns,
    notes,
    generalNotes,
    saving,
    cell,
    holder,
    nonHolders,
    cycleHolder,
    pending,
    cycle,
    setMark,
    setNote,
    setGeneralNotes,
    envelopeGuess,
    load,
  }
})
