"""Human log lines in pt-BR (GDD 7.5), from the viewer's perspective."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from solar_varela.domain import events as ev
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


def _auto_shown(e: ev.CardRevealed, c: LogContext) -> str:
    shown = f"{card_name(e.card_id)} foi mostrada automaticamente a {c.whom(e.suggester_id)}"
    if e.reason == "single":
        return f"{shown}: era sua única carta possível."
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
}


def format_event(event: ev.Event, ctx: LogContext) -> str | None:
    formatter = _FORMATTERS.get(type(event))
    return formatter(event, ctx) if formatter else None
