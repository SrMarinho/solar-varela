import { useDebounceFn } from '@vueuse/core'
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import { api } from '@/api/client'
import type { Mark, NotebookData } from '@/api/types'
import { deriveAutoMarks, ENVELOPE } from '@/domain/notebook'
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

  const auto = computed(() => {
    const view = match.view
    if (!view || !preferences.notebookAutoMark || view.phase === 'lobby') return {}
    return deriveAutoMarks(match.events, view.me.player_id, columns.value, view.public_cards)
  })

  function baseCell(card: string, column: string): CellView {
    const own = manual.value[card]?.[column]
    if (own && own !== 'vazio') return { mark: own, auto: false }
    const derived = auto.value[card]?.[column]
    return derived ? { mark: derived, auto: true } : { mark: 'vazio', auto: false }
  }

  /** Card groups (suspects, weapons, rooms) used to deduce the envelope by elimination. */
  const groups = computed(() =>
    [catalog.suspects, catalog.weapons, catalog.rooms].map((cards) => cards.map((c) => c.id)),
  )

  function cell(card: string, column: string): CellView {
    const base = baseCell(card, column)
    if (column !== ENVELOPE || base.mark !== 'vazio' || !preferences.notebookAutoMark) return base
    // Only card of its group not ruled out -> it must be in the envelope.
    const group = groups.value.find((g) => g.includes(card))
    const ruledOutOthers = group?.every(
      (other) => other === card || baseCell(other, ENVELOPE).mark === 'nao_tem',
    )
    return ruledOutOthers ? { mark: 'tem', auto: true } : base
  }

  /** Player known to hold the card (auto-marked or noted by hand), if any. */
  function holder(card: string): string | null {
    return columns.value.find((column) => cell(card, column).mark === 'tem') ?? null
  }

  function cycle(card: string, column: string) {
    const current = cell(card, column).mark
    const next = CYCLE[(CYCLE.indexOf(current) + 1) % CYCLE.length] ?? 'vazio'
    setMark(card, column, next)
  }

  function setMark(card: string, column: string, mark: Mark) {
    const row = { ...(manual.value[card] ?? {}) }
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
    if (!matchId) return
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
      notes.value = { ...(data.notes ?? {}) }
      generalNotes.value = data.general_notes ?? ''
    } catch {
      loadedFor.value = null
    }
  }

  watch(
    () => session.matchId,
    (id) => {
      if (id !== loadedFor.value) {
        manual.value = {}
        notes.value = {}
        generalNotes.value = ''
        loadedFor.value = null
      }
    },
  )

  return {
    columns,
    notes,
    generalNotes,
    saving,
    cell,
    holder,
    cycle,
    setMark,
    setNote,
    setGeneralNotes,
    envelopeGuess,
    load,
  }
})
