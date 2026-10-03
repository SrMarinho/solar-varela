import { describe, expect, it } from 'vitest'

import type { EventView } from '@/api/types'
import { toKey, tileOf } from '@/board/positions'
import { deriveAutoMarks, ENVELOPE } from '@/domain/notebook'

let version = 0
const ev = (type: string, data: Record<string, unknown>): EventView => ({
  version: ++version,
  at: 0,
  type,
  data,
  private: false,
  text: null,
})

const ME = 'me'
const COLUMNS = [ME, 'ana', 'bia']

describe('deriveAutoMarks', () => {
  it('marks own hand and public cards', () => {
    const grid = deriveAutoMarks(
      [ev('HandDealt', { player_id: ME, cards: ['revolver'] })],
      ME,
      COLUMNS,
      ['salao'],
    )
    expect(grid.revolver).toEqual({
      me: 'tem',
      ana: 'nao_tem',
      bia: 'nao_tem',
      [ENVELOPE]: 'nao_tem',
    })
    expect(grid.salao?.[ENVELOPE]).toBe('nao_tem')
    expect(grid.salao?.me).toBe('nao_tem')
  })

  it('ignores hands dealt to other players', () => {
    const grid = deriveAutoMarks(
      [ev('HandDealt', { player_id: 'ana', cards: ['revolver'] })],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.revolver).toBeUndefined()
  })

  it('marks players who could not refute and the card shown to me', () => {
    const grid = deriveAutoMarks(
      [
        ev('SuggestionMade', {
          player_id: ME,
          suspect_id: 'iris',
          weapon_id: 'cordao',
          room_id: 'adega',
        }),
        ev('PlayerCouldNotRefute', { player_id: 'ana' }),
        ev('CardRevealed', { card_id: 'cordao', refuter_id: 'bia', suggester_id: ME }),
      ],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.iris?.ana).toBe('nao_tem')
    expect(grid.adega?.ana).toBe('nao_tem')
    expect(grid.cordao?.bia).toBe('tem')
    expect(grid.cordao?.[ENVELOPE]).toBe('nao_tem')
  })

  it('does not learn cards revealed to someone else', () => {
    const grid = deriveAutoMarks(
      [ev('CardRevealed', { card_id: 'cordao', refuter_id: 'bia', suggester_id: 'ana' })],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.cordao).toBeUndefined()
  })

  it('fills the envelope column after a private reveal', () => {
    const grid = deriveAutoMarks(
      [
        ev('EnvelopeRevealed', {
          player_id: ME,
          suspect_id: 'bento',
          weapon_id: 'abridor',
          room_id: 'galeria',
        }),
      ],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.bento?.[ENVELOPE]).toBe('tem')
    expect(grid.galeria?.ana).toBe('nao_tem')
  })
})

describe('positions', () => {
  it('round-trips keys', () => {
    expect(toKey({ kind: 'room', room: 'adega' })).toBe('@adega')
    expect(toKey({ kind: 'tile', x: 3, y: 7 })).toBe('3,7')
    expect(tileOf('3,7')).toEqual([3, 7])
  })
})
