import { defineStore } from 'pinia'
import { computed, shallowRef } from 'vue'

import { api } from '@/api/client'
import type { AbilityInfo, Catalog, CardKind } from '@/api/types'

export interface CardInfo {
  id: string
  kind: CardKind
  name: string
  shortName: string
  image: string
  /** Ambient illustration, used where a card is shown large (e.g. a revealed clue). */
  sceneImage?: string
  color?: string
}

const KIND_LABEL: Record<CardKind, string> = {
  suspect: 'Suspeito',
  weapon: 'Arma',
  room: 'Cômodo',
}

export const kindLabel = (kind: CardKind) => KIND_LABEL[kind]

export const assetUrl = (path: string) => `/assets/${path}`

export const useCatalogStore = defineStore('catalog', () => {
  const data = shallowRef<Catalog | null>(null)
  let loading: Promise<void> | null = null

  async function ensureLoaded(): Promise<void> {
    if (data.value) return
    loading ??= api.catalog().then((catalog) => {
      data.value = catalog
    })
    try {
      await loading
    } finally {
      loading = null
    }
  }

  const cards = computed<CardInfo[]>(() => {
    const c = data.value
    if (!c) return []
    return [
      ...c.suspects.map((s) => ({
        id: s.id,
        kind: 'suspect' as const,
        name: s.name,
        shortName: s.short_name,
        image: assetUrl(`suspects/${s.id}.webp`),
        sceneImage: assetUrl(`suspects/scene-${s.id}.webp`),
        color: s.color,
      })),
      ...c.weapons.map((w) => ({
        id: w.id,
        kind: 'weapon' as const,
        name: w.name,
        shortName: w.name,
        image: assetUrl(`weapons/token-${w.id}.webp`),
        sceneImage: assetUrl(`weapons/${w.id}.webp`),
      })),
      ...c.rooms.map((r) => ({
        id: r.id,
        kind: 'room' as const,
        name: r.name,
        shortName: r.name,
        image: assetUrl(`board/${r.id}.webp`),
      })),
    ]
  })

  const byId = computed(() => new Map(cards.value.map((card) => [card.id, card])))

  function card(id: string): CardInfo {
    return (
      byId.value.get(id) ?? { id, kind: 'suspect', name: id, shortName: id, image: '', color: '' }
    )
  }

  const suspects = computed(() => cards.value.filter((c) => c.kind === 'suspect'))
  const weapons = computed(() => cards.value.filter((c) => c.kind === 'weapon'))
  const rooms = computed(() => cards.value.filter((c) => c.kind === 'room'))

  const abilities = computed(
    () => new Map<string, AbilityInfo>((data.value?.abilities ?? []).map((a) => [a.id, a])),
  )

  function ability(id: string): AbilityInfo {
    return (
      abilities.value.get(id) ?? {
        id,
        name: id,
        category: '',
        cost: 0,
        cooldown: 0,
        target: 'none',
        description: '',
        uses: null,
      }
    )
  }

  function suspectColor(id: string | null | undefined): string {
    return id ? `var(--suspect-${id})` : 'var(--border-strong)'
  }

  return {
    data,
    ensureLoaded,
    cards,
    card,
    suspects,
    weapons,
    rooms,
    abilities,
    ability,
    suspectColor,
  }
})
