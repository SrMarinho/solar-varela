import { describe, expect, it } from 'vitest'

import { crimeLine } from '@/features/suggestion/crimeLine'

describe('crimeLine', () => {
  it('reads the trio as a sentence, the weapon in lower case', () => {
    expect(crimeLine('Celeste', 'Castiçal', 'Biblioteca')).toBe(
      'Celeste, com castiçal, em Biblioteca',
    )
  })
})
