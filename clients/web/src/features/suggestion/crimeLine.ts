/** "Celeste, com castiçal, em Biblioteca": a suggestion or accusation read out as a sentence. */
export function crimeLine(suspect: string, weapon: string, room: string): string {
  return `${suspect}, com ${weapon.charAt(0).toLowerCase()}${weapon.slice(1)}, em ${room}`
}
