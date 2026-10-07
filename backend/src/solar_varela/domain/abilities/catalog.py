"""Abilities of the "Habilidades" mode: static data only (costs, targets, texts).

What each ability does lives in ``effects.py``; an ability is offered and drawn only
once it has an effect there, so the catalog can describe the whole set up front.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

MODE_CLASSIC = "classico"
MODE_ABILITIES = "habilidades"
MODES = (MODE_CLASSIC, MODE_ABILITIES)

INTUITION_START = 1
INTUITION_CAP = 6
INTUITION_PER_TURN = 1
MAX_ABILITIES = 3
OFFER_SIZE = 3
COFFEE_BONUS = 2
CAP_RAISE = 2
COOLDOWN_CUT = 2
TIME_BONUS = 60


class AbilityCategory(StrEnum):
    INVESTIGACAO = "investigacao"
    MOVIMENTO = "movimento"
    PALPITE = "palpite"
    DEFESA = "defesa"
    INTUICAO = "intuicao"


class TargetKind(StrEnum):
    NONE = "none"
    PLAYER = "player"
    PLAYER_CARD = "player_card"
    CARD = "card"
    SUSPECT = "suspect"
    WEAPON = "weapon"
    ROOM = "room"
    VALUE = "value"
    TRIO = "trio"
    ABILITY = "ability"


@dataclass(frozen=True, slots=True)
class Ability:
    id: str
    name: str
    category: AbilityCategory
    cost: int
    # In the owner's own turns: 1 means usable again on their next turn.
    cooldown: int
    target: TargetKind
    description: str
    uses: int | None = None
    # Higher is picked first by bots when choosing among an offer.
    bot_priority: int = 5
    # Pure Intuition economy: worthless without another ability to spend it on, so it is
    # never offered at the start nor drawn by someone who has nothing else to use.
    needs_spender: bool = False


_I, _M, _P, _D, _N = (
    AbilityCategory.INVESTIGACAO,
    AbilityCategory.MOVIMENTO,
    AbilityCategory.PALPITE,
    AbilityCategory.DEFESA,
    AbilityCategory.INTUICAO,
)
_T = TargetKind

ABILITIES: tuple[Ability, ...] = (
    # -- investigação ---------------------------------------------------------
    Ability(
        "lupa",
        "Lupa",
        _I,
        4,
        3,
        _T.PLAYER,
        "Veja uma carta aleatória da mão de um jogador.",
        bot_priority=8,
    ),
    Ability(
        "interrogatorio",
        "Interrogatório",
        _I,
        4,
        3,
        _T.PLAYER_CARD,
        "Pergunte em segredo se um jogador tem uma carta. Só você ouve a resposta.",
        bot_priority=7,
    ),
    Ability(
        "boato",
        "Boato na festa",
        _I,
        5,
        4,
        _T.CARD,
        "Descubra se alguém à mesa tem uma carta (sim ou não).",
        bot_priority=6,
    ),
    Ability(
        "dossie",
        "Dossiê",
        _I,
        2,
        3,
        _T.PLAYER,
        "Saiba quantos suspeitos, armas e cômodos um jogador tem na mão.",
        bot_priority=4,
    ),
    Ability(
        "olhar_atento",
        "Olhar atento",
        _I,
        2,
        2,
        _T.NONE,
        "Veja a carta mostrada no próximo palpite de outro jogador.",
    ),
    Ability(
        "grampo",
        "Grampo telefônico",
        _I,
        3,
        4,
        _T.PLAYER,
        "Até seu próximo turno, veja toda carta que esse jogador mostrar.",
    ),
    Ability(
        "diario",
        "Diário do Barão",
        _I,
        6,
        1,
        _T.NONE,
        "Revela uma carta que não está no envelope e que você ainda não viu.",
        uses=1,
        bot_priority=7,
    ),
    Ability(
        "contraprova",
        "Contraprova",
        _I,
        3,
        2,
        _T.NONE,
        "Após seu palpite ser refutado, veja também uma carta do próximo que poderia refutar.",
    ),
    Ability(
        "leitura_labial",
        "Leitura labial",
        _I,
        3,
        3,
        _T.NONE,
        "No seu próximo palpite, saiba todos que poderiam refutar, não só o primeiro.",
    ),
    Ability(
        "retrato",
        "Retrato falado",
        _I,
        6,
        1,
        _T.SUSPECT,
        "Descubra quem tem a carta de um suspeito, ou se ninguém tem.",
        uses=1,
    ),
    Ability(
        "laudo",
        "Laudo balístico",
        _I,
        5,
        1,
        _T.WEAPON,
        "Descubra quem tem a carta de uma arma, ou se ninguém tem.",
        uses=1,
    ),
    Ability(
        "planta",
        "Planta da casa",
        _I,
        5,
        1,
        _T.ROOM,
        "Descubra quem tem a carta de um cômodo, ou se ninguém tem.",
        uses=1,
    ),
    Ability(
        "testemunho",
        "Testemunho anônimo",
        _I,
        4,
        3,
        _T.NONE,
        "Um jogador sorteado mostra a você uma carta que você ainda não viu.",
    ),
    Ability(
        "fofoca",
        "Fofoca",
        _I,
        2,
        3,
        _T.PLAYER,
        "Veja a última carta que esse jogador recebeu numa refutação.",
        bot_priority=2,
    ),
    Ability(
        "teoria",
        "Teoria do crime",
        _I,
        5,
        1,
        _T.TRIO,
        "Teste uma hipótese: saiba quantas das três cartas estão certas.",
        uses=1,
        bot_priority=6,
    ),
    # -- movimento ------------------------------------------------------------
    Ability(
        "atalho", "Atalho", _M, 1, 2, _T.NONE, "Some 2 ao resultado dos dados.", bot_priority=5
    ),
    Ability(
        "segundo_folego",
        "Segundo fôlego",
        _M,
        1,
        2,
        _T.NONE,
        "Role os dados de novo.",
        bot_priority=4,
    ),
    Ability("dado_viciado", "Dado viciado", _M, 3, 4, _T.VALUE, "Escolha o valor de um dos dados."),
    Ability(
        "chave_mestra",
        "Chave mestra",
        _M,
        4,
        4,
        _T.ROOM,
        "Vá a qualquer cômodo, mas sem palpite neste turno.",
        bot_priority=2,
    ),
    Ability(
        "passos_leves",
        "Passos leves",
        _M,
        2,
        3,
        _T.NONE,
        "Neste turno, atravesse casas ocupadas por peões.",
        bot_priority=3,
    ),
    Ability(
        "carona",
        "Carona",
        _M,
        2,
        3,
        _T.PLAYER,
        "Vá ao cômodo onde está o peão desse jogador.",
        bot_priority=2,
    ),
    Ability(
        "convocacao",
        "Convocação",
        _M,
        2,
        3,
        _T.SUSPECT,
        "Traga o peão de um suspeito ao seu cômodo.",
        bot_priority=2,
    ),
    Ability(
        "porta_trancada",
        "Porta trancada",
        _M,
        3,
        4,
        _T.ROOM,
        "Até seu próximo turno, ninguém entra nesse cômodo andando.",
        bot_priority=2,
    ),
    Ability("corrida", "Corrida", _M, 3, 4, _T.NONE, "Role três dados neste turno."),
    Ability(
        "atalho_secreto",
        "Atalho secreto",
        _M,
        3,
        4,
        _T.ROOM,
        "De um cômodo com passagem, vá a qualquer outro que tenha passagem.",
        bot_priority=2,
    ),
    # -- palpite e refutação --------------------------------------------------
    Ability(
        "insistencia",
        "Insistência",
        _P,
        2,
        3,
        _T.NONE,
        "Pode palpitar no mesmo cômodo do turno anterior.",
        bot_priority=3,
    ),
    Ability(
        "distancia",
        "Palpite à distância",
        _P,
        4,
        4,
        _T.TRIO,
        "Palpite sobre qualquer cômodo sem estar nele; nenhuma peça se move. Use no lugar de"
        " andar ou depois de andar.",
    ),
    Ability(
        "segundo_palpite", "Segundo palpite", _P, 4, 4, _T.NONE, "Faça mais um palpite neste turno."
    ),
    Ability(
        "pressao",
        "Pressão",
        _P,
        2,
        3,
        _T.PLAYER,
        "No seu próximo palpite, a refutação começa por esse jogador.",
        bot_priority=4,
    ),
    Ability(
        "testemunha_chave",
        "Testemunha-chave",
        _P,
        1,
        4,
        _T.PLAYER,
        "No seu próximo palpite, só esse jogador pode refutar.",
    ),
    Ability(
        "escolha_forcada",
        "Escolha forçada",
        _P,
        3,
        4,
        _T.CARD,
        "Escolha uma carta: no seu próximo palpite, quem refutar mostra essa, se a tiver.",
    ),
    Ability(
        "grupo",
        "Interrogatório em grupo",
        _P,
        4,
        5,
        _T.NONE,
        "No seu próximo palpite, todos que puderem refutar mostram uma carta.",
    ),
    Ability(
        "alibi", "Álibi", _P, 3, 4, _T.NONE, "Na próxima vez que precisar refutar, você passa."
    ),
    Ability(
        "imunidade",
        "Imunidade",
        _P,
        1,
        2,
        _T.NONE,
        "Até seu próximo turno, seu peão não é levado por palpites.",
        bot_priority=2,
    ),
    Ability(
        "plantar",
        "Plantar evidência",
        _P,
        2,
        3,
        _T.WEAPON,
        "Traga uma arma para o cômodo onde você está.",
        bot_priority=1,
    ),
    Ability(
        "fumaca",
        "Cortina de fumaça",
        _P,
        2,
        3,
        _T.NONE,
        "No seu próximo palpite, os outros não veem a combinação e nenhuma peça se move.",
    ),
    # -- defesa e sabotagem ---------------------------------------------------
    Ability(
        "disfarce",
        "Disfarce",
        _D,
        2,
        3,
        _T.NONE,
        "Até seu próximo turno, habilidades de investigação contra você falham.",
    ),
    Ability(
        "contraespionagem",
        "Contraespionagem",
        _D,
        3,
        4,
        _T.NONE,
        "Anula a próxima habilidade usada contra você e revela quem a usou.",
    ),
    Ability(
        "furto",
        "Furto",
        _D,
        3,
        4,
        _T.PLAYER,
        "Tire 2 de Intuição de um jogador e fique com elas.",
        bot_priority=4,
    ),
    Ability(
        "atraso",
        "Atraso",
        _D,
        1,
        3,
        _T.PLAYER,
        "No próximo turno, esse jogador anda só o valor de um dado.",
    ),
    Ability(
        "bloqueio",
        "Bloqueio",
        _D,
        3,
        4,
        _T.PLAYER,
        "No próximo turno, esse jogador não usa habilidades.",
    ),
    Ability(
        "trancar_passagens",
        "Trancar passagens",
        _D,
        2,
        3,
        _T.NONE,
        "Passagens secretas ficam desativadas até seu próximo turno.",
        bot_priority=2,
    ),
    # -- intuição e tempo -----------------------------------------------------
    Ability(
        "meditacao",
        "Meditação",
        _N,
        0,
        3,
        _T.NONE,
        "Ganhe 2 de Intuição, mas não se mova neste turno.",
        bot_priority=3,
        needs_spender=True,
    ),
    Ability(
        "inspiracao",
        "Inspiração",
        _N,
        1,
        4,
        _T.NONE,
        "Ganhe 1 de Intuição e reduza em 2 a recarga das suas outras habilidades.",
        needs_spender=True,
    ),
    Ability(
        "cronometrista",
        "Cronometrista",
        _N,
        1,
        2,
        _T.NONE,
        "Ganhe 60 segundos no seu turno.",
        bot_priority=1,
    ),
    Ability(
        "cafe",
        "Café forte",
        _N,
        2,
        4,
        _T.NONE,
        "No seu próximo turno, ganhe 2 de Intuição a mais.",
        needs_spender=True,
    ),
    Ability(
        "concentracao",
        "Concentração",
        _N,
        3,
        1,
        _T.NONE,
        "Seu máximo de Intuição sobe 2.",
        uses=1,
        needs_spender=True,
    ),
    Ability(
        "heranca",
        "Herança do Barão",
        _N,
        4,
        1,
        _T.NONE,
        "Sorteie mais uma habilidade (respeitando o máximo de 3).",
        uses=1,
    ),
    Ability(
        "troca",
        "Troca",
        _N,
        2,
        5,
        _T.ABILITY,
        "Troque uma das suas habilidades (esta também) por outra, sorteada.",
    ),
    Ability(
        "segunda_chance",
        "Segunda chance",
        _N,
        5,
        1,
        _T.NONE,
        "Se sua próxima acusação errar, você não é eliminado nem vê o envelope.",
        uses=1,
        bot_priority=6,
    ),
)

ABILITIES_BY_ID: dict[str, Ability] = {a.id: a for a in ABILITIES}
assert len(ABILITIES) == 50 and len(ABILITIES_BY_ID) == 50
