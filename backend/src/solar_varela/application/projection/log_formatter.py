"""Human log lines in pt-BR (GDD 7.5), from the viewer's perspective."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from solar_varela.domain import events as ev
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID
from solar_varela.domain.board import room_of
from solar_varela.domain.catalog import ROOMS_BY_ID, SUSPECTS_BY_ID, WEAPONS_BY_ID, card_name
from solar_varela.domain.state import MatchState

Formatter = Callable[[Any, "LogContext"], str | None]


class LogContext:
    def __init__(self, state: MatchState, viewer_id: str) -> None:
        self.state = state
        self.viewer_id = viewer_id

    def who(self, player_id: str) -> str:
        if player_id == self.viewer_id:
            return "Você"
        if self.state.is_spectator(player_id):
            return self.state.spectators[player_id]
        if not self.state.has_player(player_id):
            return "Alguém"
        return self.state.player(player_id).name

    def whom(self, player_id: str) -> str:
        return "você" if player_id == self.viewer_id else self.who(player_id)


def _suspect(sid: str) -> str:
    return SUSPECTS_BY_ID[sid].short_name


def _weapon(wid: str) -> str:
    return WEAPONS_BY_ID[wid].name.lower()


def _room(rid: str) -> str:
    return ROOMS_BY_ID[rid].name


def _verb(ctx: LogContext, player_id: str, mine: str, theirs: str) -> str:
    return mine if player_id == ctx.viewer_id else theirs


def _ability(aid: str) -> str:
    return ABILITIES_BY_ID[aid].name


def _used(e: ev.AbilityUsed, c: LogContext) -> str:
    on = f" em {c.whom(e.target_player_id)}" if e.target_player_id else ""
    return f"{c.who(e.player_id)} usou {_ability(e.ability_id)}{on}."


def _triggered(e: ev.EffectTriggered, c: LogContext) -> str | None:
    if e.kind == "immune":
        return f"A Imunidade de {c.whom(e.player_id)} manteve o peão no lugar."
    if e.kind == "second_chance":
        return f"{c.who(e.player_id)} tinha uma Segunda chance: continua no caso."
    return None


def _query(e: ev.QueryAnswered, c: LogContext) -> str:
    name = _ability(e.ability_id)
    if not e.card_id:
        return f"{name}: {c.who(e.about_player_id)} não tinha nada novo para mostrar."
    if not e.about_player_id:
        who = "Alguém à mesa" if e.answer else "Ninguém à mesa"
        return f"{name}: {who} tem {card_name(e.card_id)}."
    return (
        f"{name}: {c.who(e.about_player_id)} "
        f"{'tem' if e.answer else 'não tem'} {card_name(e.card_id)}."
    )


def _located(e: ev.CardLocated, c: LogContext) -> str:
    name = _ability(e.ability_id)
    if e.holder_id:
        return f"{name}: {c.who(e.holder_id)} tem {card_name(e.card_id)}."
    return f"{name}: ninguém tem {card_name(e.card_id)}. Está no envelope!"


def _refuters_known(e: ev.RefutersKnown, c: LogContext) -> str:
    if not e.refuter_ids:
        return "Leitura labial: ninguém podia refutar."
    names = ", ".join(c.who(p) for p in e.refuter_ids)
    return f"Leitura labial: podiam refutar {names}."


def _blocked(e: ev.AbilityBlocked, c: LogContext) -> str:
    return (
        f"{_ability(e.blocker_id)} de {c.whom(e.by_player_id)} anulou "
        f"{_ability(e.ability_id)} de {c.whom(e.player_id)}."
    )


def _bonus(e: ev.MovementBonus, c: LogContext) -> str:
    if e.amount < 0:
        return f"Atraso: {c.who(e.player_id)} anda só o valor de um dado ({-e.amount} a menos)."
    return f"{c.who(e.player_id)} ganhou +{e.amount} casas."


def _drawn(e: ev.AbilityDrawn, c: LogContext) -> str:
    name = _ability(e.ability_id)
    if e.reason == "acusacao":
        return f"Uma acusação errada agitou o caso: você recebeu {name}."
    if e.replaces:
        return f"Você trocou {_ability(e.replaces)} por {name}."
    return f"Você recebeu {name}."


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _auto_shown(e: ev.CardRevealed, c: LogContext) -> str:
    shown = f"{card_name(e.card_id)} foi mostrada automaticamente a {c.whom(e.suggester_id)}"
    if e.reason == "single":
        return f"{shown}: era sua única carta possível."
    if e.reason == "forced":
        return f"Escolha forçada: {shown}."
    return f"Tempo esgotado: {shown}."


_FORMATTERS: dict[type[ev.Event], Formatter] = {
    ev.PlayerJoined: lambda e, c: (
        f"{c.who(e.player_id)} {_verb(c, e.player_id, 'entrou', 'entrou')} na sala."
    ),
    ev.BotJoined: lambda e, c: f"{e.name} entrou na sala.",
    ev.PlayerLeft: lambda e, c: f"{c.who(e.player_id)} saiu da sala.",
    ev.BotTookOver: lambda e, c: (
        (
            "Um bot está jogando por você."
            if e.voluntary
            else "Você caiu; um bot está jogando por você."
        )
        if e.player_id == c.viewer_id
        else f"Um bot está jogando por {c.who(e.player_id)}."
        if e.voluntary
        else f"{c.who(e.player_id)} caiu; um bot assumiu a vez."
    ),
    ev.PlayerResumedControl: lambda e, c: (
        "Você voltou ao controle."
        if e.player_id == c.viewer_id
        else f"{c.who(e.player_id)} voltou ao controle."
    ),
    ev.HostChanged: lambda e, c: f"{c.who(e.player_id)} agora é o anfitrião.",
    ev.SpectatorJoined: lambda e, c: f"{c.who(e.player_id)} está assistindo.",
    ev.SpectatorLeft: lambda e, c: "Um espectador saiu.",
    ev.MatchStarted: lambda e, c: "A partida começou.",
    ev.HandDealt: lambda e, c: f"Você recebeu {len(e.cards)} cartas.",
    ev.TurnStarted: lambda e, c: (
        "Sua vez." if e.player_id == c.viewer_id else f"Vez de {c.who(e.player_id)}."
    ),
    ev.TurnSkipped: lambda e, c: f"{c.who(e.player_id)} está ausente; vez pulada.",
    ev.TurnTimedOut: lambda e, c: f"Tempo esgotado para {c.whom(e.player_id)}.",
    ev.PlayerWentAway: lambda e, c: f"{c.who(e.player_id)} foi marcado como ausente.",
    ev.PlayerReturned: lambda e, c: f"{c.who(e.player_id)} voltou.",
    ev.DiceRolled: lambda e, c: (
        f"{c.who(e.player_id)} {_verb(c, e.player_id, 'tirou', 'tirou')} {sum(e.dice)}."
    ),
    ev.PawnMoved: lambda e, c: (
        f"{_suspect(e.suspect_id)} foi para {_room(r)}." if (r := room_of(e.to)) else None
    ),
    ev.PawnSummoned: lambda e, c: (
        f"{_suspect(e.suspect_id)} foi levado(a) até {_room(e.to_room)} pelo palpite."
    ),
    ev.SecretPassageUsed: lambda e, c: (
        f"{c.who(e.player_id)} usou a passagem secreta para {_room(e.to_room)}."
    ),
    ev.StayedInRoom: lambda e, c: f"{c.who(e.player_id)} permaneceu em {_room(e.room_id)}.",
    ev.SuggestionMade: lambda e, c: (
        f"{c.who(e.player_id)} {_verb(c, e.player_id, 'sugeriu', 'sugere')}: "
        f"{_suspect(e.suspect_id)}, com {_weapon(e.weapon_id)}, em {_room(e.room_id)}."
    ),
    ev.PlayerCouldNotRefute: lambda e, c: f"{c.who(e.player_id)} não pôde refutar.",
    ev.RefutationRequested: lambda e, c: (
        "Você precisa mostrar uma carta."
        if e.refuter_id == c.viewer_id
        else f"{c.who(e.refuter_id)} vai refutar."
    ),
    ev.CardRevealed: lambda e, c: (
        f"{c.who(e.refuter_id)} lhe mostrou: {card_name(e.card_id)}."
        + (" (escolha automática)" if e.automatic else "")
        if e.suggester_id == c.viewer_id
        else _auto_shown(e, c)
        if e.automatic
        else f"Você mostrou {card_name(e.card_id)} a {c.whom(e.suggester_id)}."
    ),
    ev.CardShown: lambda e, c: (
        None
        if c.viewer_id in (e.refuter_id, e.suggester_id)
        else f"{c.who(e.refuter_id)} mostrou uma carta a {c.whom(e.suggester_id)}."
    ),
    ev.SuggestionUnrefuted: lambda e, c: "Ninguém pôde refutar.",
    ev.AccusationOpened: lambda e, c: (
        None if e.player_id == c.viewer_id else f"{c.who(e.player_id)} está fazendo uma acusação…"
    ),
    ev.AccusationCancelled: lambda e, c: (
        f"{c.who(e.player_id)} desistiu da acusação."
        if not e.timed_out
        else "Acusação cancelada por tempo."
    ),
    ev.AccusationMade: lambda e, c: (
        f"{c.who(e.player_id)} {_verb(c, e.player_id, 'acusou', 'acusa')}: "
        f"{_suspect(e.suspect_id)}, com {_weapon(e.weapon_id)}, em {_room(e.room_id)}."
    ),
    ev.AccusationFailed: lambda e, c: f"{c.who(e.player_id)} errou a acusação.",
    ev.EnvelopeRevealed: lambda e, c: (
        f"A solução era: {_suspect(e.suspect_id)}, com {_weapon(e.weapon_id)}, "
        f"em {_room(e.room_id)}."
    ),
    ev.PlayerEliminated: lambda e, c: (
        "Você está fora — continue refutando."
        if e.player_id == c.viewer_id
        else f"{c.who(e.player_id)} está fora."
    ),
    ev.MatchWon: lambda e, c: f"{c.who(e.winner_id)} resolveu o caso.",
    ev.MatchEndedNoWinner: lambda e, c: "Ninguém resolveu o caso.",
    ev.MatchClosed: lambda e, c: "A sala foi fechada.",
    ev.AbilitiesOffered: lambda e, c: "Escolha sua habilidade entre as três sorteadas.",
    ev.AbilityChosen: lambda e, c: (
        f"Você ficou com {_ability(e.ability_id)}"
        + (" (escolha automática)." if e.automatic else ".")
    ),
    ev.AbilityDrawn: _drawn,
    ev.AbilitiesDealt: lambda e, c: (
        "Quem ainda está no caso recebeu uma habilidade nova." if e.reason == "acusacao" else None
    ),
    ev.AbilityUsed: _used,
    ev.EffectTriggered: _triggered,
    ev.CardDisclosed: lambda e, c: (
        f"{_ability(e.ability_id)}: {c.who(e.from_player_id)} tem {card_name(e.card_id)}."
        if e.from_player_id
        else f"{_ability(e.ability_id)}: {card_name(e.card_id)} não está no envelope."
    ),
    ev.QueryAnswered: _query,
    ev.CardLocated: _located,
    ev.RefutersKnown: _refuters_known,
    ev.SuggestionBarred: lambda e, c: f"{c.who(e.player_id)} não pode palpitar neste turno.",
    ev.HandProfiled: lambda e, c: (
        f"Dossiê de {c.who(e.about_player_id)}: {_plural(e.suspects, 'suspeito', 'suspeitos')}, "
        f"{_plural(e.weapons, 'arma', 'armas')}, {_plural(e.rooms, 'cômodo', 'cômodos')}."
    ),
    ev.TheoryScored: lambda e, c: (
        f"Teoria do crime ({_suspect(e.suspect_id)}, {_weapon(e.weapon_id)}, "
        f"{_room(e.room_id)}): {e.hits} de 3 certas."
    ),
    ev.MovementBonus: _bonus,
    ev.SuggestionHidden: lambda e, c: (
        f"{c.who(e.player_id)} fez um palpite sob uma cortina de fumaça."
    ),
    ev.RefutationSkipped: lambda e, c: f"{c.who(e.player_id)} tinha um álibi e passou a vez.",
    ev.SuggestionLockLifted: lambda e, c: (
        f"{c.who(e.player_id)} insistiu: pode palpitar de novo neste cômodo."
    ),
    ev.SuggestionGranted: lambda e, c: f"{c.who(e.player_id)} pode fazer mais um palpite.",
    ev.AbilityBlocked: _blocked,
    ev.CooldownReduced: lambda e, c: "Inspiração: suas outras habilidades recarregam mais rápido.",
    ev.IntuitionCapRaised: lambda e, c: (
        f"O máximo de Intuição de {c.whom(e.player_id)} subiu {e.amount}."
    ),
    ev.MovementForfeited: lambda e, c: f"{c.who(e.player_id)} não se moveu neste turno.",
}


def format_event(event: ev.Event, ctx: LogContext) -> str | None:
    formatter = _FORMATTERS.get(type(event))
    return formatter(event, ctx) if formatter else None
