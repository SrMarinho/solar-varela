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
    text: 'É o recurso que paga as habilidades. Começa em 1, ganha +1 no início de cada turno seu e vai até 6. Todos veem quanto cada um tem.',
  },
  {
    title: 'Escolha inicial',
    text: 'No começo, cada detetive recebe três habilidades sorteadas e fica com uma. Dá para escolher a qualquer momento; quem encerra o turno sem escolher fica com uma delas ao acaso.',
  },
  {
    title: 'Usar',
    text: 'Só na sua vez, fora de refutação e de acusação. Cada habilidade custa Intuição e precisa de alguns turnos seus para recarregar; algumas valem uma vez por partida.',
  },
  {
    title: 'Reações',
    text: 'Algumas são armadas na sua vez e disparam depois, quando acontece o que elas esperam (ex.: Imunidade, Segunda chance, Contraespionagem).',
  },
  {
    title: 'Mais habilidades',
    text: 'Cada acusação errada agita o caso: quem ainda está no jogo sorteia mais uma (até três). Herança do Barão e Troca também sorteiam. As de pura Intuição (Café forte, Meditação, Inspiração, Concentração) só vêm para quem tem outra onde gastar.',
  },
  {
    title: 'Segredo',
    text: 'Todos veem quem usou qual habilidade e em quem. O que ela revela, só quem usou. Quais habilidades você guarda também é segredo: os outros só sabem quantas.',
  },
]
