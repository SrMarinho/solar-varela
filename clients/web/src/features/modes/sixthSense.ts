/** The "Sexto Sentido" mode (server id ``habilidades``): how it plays, in short. */

export const CATEGORIES = [
  { id: 'investigacao', label: 'Investigação' },
  { id: 'movimento', label: 'Movimento' },
  { id: 'palpite', label: 'Palpite' },
  { id: 'defesa', label: 'Defesa' },
  { id: 'intuicao', label: 'Intuição' },
]

export const RULES = [
  {
    title: 'Intuição',
    text: 'É o recurso que paga os trunfos. Começa em 1, ganha +1 no início de cada turno seu e vai até 6. Todos veem quanto cada um tem.',
  },
  {
    title: 'Escolha inicial',
    text: 'No começo, cada detetive recebe três trunfos sorteados e fica com um. Dá para escolher a qualquer momento; quem encerra o turno sem escolher fica com um deles ao acaso.',
  },
  {
    title: 'Usar',
    text: 'Só na sua vez, fora de refutação e de acusação. Cada trunfo custa Intuição e precisa de alguns turnos seus para recarregar; alguns valem uma vez por partida.',
  },
  {
    title: 'Reações',
    text: 'Alguns são armados na sua vez e disparam depois, quando acontece o que eles esperam (ex.: Imunidade, Segunda chance, Contraespionagem).',
  },
  {
    title: 'Mais trunfos',
    text: 'Cada acusação errada agita o caso: quem ainda está no jogo sorteia mais um (até três). Herança do Barão e Troca também sorteiam. Os de pura Intuição (Café forte, Meditação, Inspiração, Concentração) só vêm para quem tem outro onde gastar.',
  },
  {
    title: 'Segredo',
    text: 'Todos veem quem usou qual trunfo e em quem. O que ele revela, só quem usou. Quais trunfos você guarda também é segredo: os outros só sabem quantas.',
  },
]
