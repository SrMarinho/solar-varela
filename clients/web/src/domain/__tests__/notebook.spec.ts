import { describe, expect, it } from 'vitest'

import type { EventView } from '@/api/types'
import { toKey, tileOf } from '@/board/positions'
import { collectOneOfs, deriveAutoMarks, ENVELOPE, resolveNotebook } from '@/domain/notebook'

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
  it('learns from the abilities that locate a card', () => {
    const grid = deriveAutoMarks(
      [
        ev('CardLocated', { player_id: ME, card_id: 'revolver', holder_id: '' }),
        ev('CardLocated', { player_id: ME, card_id: 'celeste', holder_id: 'bia' }),
        ev('QueryAnswered', {
          player_id: ME,
          about_player_id: '',
          card_id: 'adega',
          answer: false,
        }),
      ],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.revolver?.[ENVELOPE]).toBe('tem')
    expect(grid.celeste?.bia).toBe('tem')
    expect(grid.celeste?.[ENVELOPE]).toBe('nao_tem')
    expect(grid.adega?.[ENVELOPE]).toBe('tem')
    expect(grid.adega?.ana).toBe('nao_tem')
  })

  it('learns nothing from passes on a hidden suggestion', () => {
    const grid = deriveAutoMarks(
      [
        ev('SuggestionMade', { suspect_id: 'bento', weapon_id: 'cordao', room_id: 'salao' }),
        ev('SuggestionHidden', { player_id: 'ana' }),
        ev('PlayerCouldNotRefute', { player_id: 'bia' }),
      ],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.bento?.bia).toBeUndefined()
  })

  it('rules out whoever lip reading says could not refute', () => {
    const grid = deriveAutoMarks(
      [
        ev('SuggestionMade', { suspect_id: 'bento', weapon_id: 'cordao', room_id: 'salao' }),
        ev('RefutersKnown', { player_id: ME, refuter_ids: ['ana'] }),
      ],
      ME,
      COLUMNS,
      [],
    )
    expect(grid.bento?.bia).toBe('nao_tem')
    expect(grid.bento?.ana).toBeUndefined()
  })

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

describe('resolveNotebook', () => {
  const GROUPS = [
    ['celeste', 'otavio', 'henrique'],
    ['revolver', 'corda'],
  ]

  it('resolves "one of" once the other cards are ruled out for that player', () => {
    const base = { otavio: { ana: 'nao_tem' as const }, revolver: { ana: 'nao_tem' as const } }
    const { grid, pending } = resolveNotebook(
      base,
      [{ player: 'ana', cards: ['otavio', 'revolver', 'celeste'] }],
      COLUMNS,
      GROUPS,
    )
    expect(grid.celeste?.ana).toBe('tem')
    expect(grid.celeste?.[ENVELOPE]).toBe('nao_tem')
    expect(grid.celeste?.bia).toBe('nao_tem')
    expect(pending).toEqual([])
  })

  it('puts a card nobody holds in the envelope and closes the group', () => {
    const base = {
      corda: { me: 'nao_tem' as const, ana: 'nao_tem' as const, bia: 'nao_tem' as const },
    }
    const { grid } = resolveNotebook(base, [], COLUMNS, GROUPS)
    expect(grid.corda?.[ENVELOPE]).toBe('tem')
    expect(grid.revolver?.[ENVELOPE]).toBeUndefined()
  })

  it('rules out the rest once a hand is full and keeps open clues pending', () => {
    const base = { revolver: { bia: 'tem' as const } }
    const clue = { player: 'ana', cards: ['celeste', 'otavio'] }
    const { grid, pending } = resolveNotebook(base, [clue], COLUMNS, GROUPS, { bia: 1 })
    expect(grid.celeste?.bia).toBe('nao_tem')
    expect(grid.revolver?.[ENVELOPE]).toBe('nao_tem')
    expect(grid.corda?.[ENVELOPE]).toBe('tem')
    expect(pending).toEqual([clue])
  })
})

describe('collectOneOfs', () => {
  it('records cards shown between other players only', () => {
    const events = [
      ev('SuggestionMade', {
        player_id: 'ana',
        suspect_id: 'celeste',
        weapon_id: 'corda',
        room_id: 'adega',
      }),
      ev('CardShown', { refuter_id: 'bia', suggester_id: 'ana' }),
      ev('SuggestionMade', {
        player_id: ME,
        suspect_id: 'otavio',
        weapon_id: 'corda',
        room_id: 'adega',
      }),
      ev('CardShown', { refuter_id: 'bia', suggester_id: ME }),
    ]
    expect(collectOneOfs(events, ME)).toEqual([
      { player: 'bia', cards: ['celeste', 'corda', 'adega'] },
    ])
  })
})
