"""End-of-match report built from the full event log (GDD 3.8).

Only called once the match is over, so it may read hidden events (hands, shown cards):
nothing is secret any more. Pure: one pass over the log, no I/O.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from statistics import mean
from typing import Any, Literal

from solar_varela.application.projection.view import SolutionView
from solar_varela.application.report.view import (
    CardCount,
    EnvelopeDiscovery,
    Highlight,
    MatchReport,
    PlayerReport,
    ReportSummary,
    TimelineEntry,
)
from solar_varela.domain import events as ev
from solar_varela.domain.board import room_of
from solar_varela.domain.catalog import card_name
from solar_varela.domain.components import CardPlace
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchState
from solar_varela.domain.systems.accusation import envelope


@dataclass(slots=True)
class _Tally:
    turn_seconds: list[float] = field(default_factory=list)
    suggestions: int = 0
    unrefuted: int = 0
    cards_received: int = 0
    cards_shown: int = 0
    could_not_refute: int = 0
    squares: int = 0
    dice: list[int] = field(default_factory=list)
    passages: int = 0
    summoned: int = 0
    timeouts: int = 0
    took_over: bool = False
    accusation: Literal["certa", "errada"] | None = None


@dataclass(slots=True)
class _Pass:
    """Running state of the single pass over the log."""

    state: MatchState
    tallies: dict[str, _Tally]
    started_at: float | None = None
    turn: int = 0
    turn_player: str | None = None
    turn_started: float = 0.0
    rolled: bool = False
    suggester: str | None = None
    suggested: Counter[str] = field(default_factory=Counter)
    first_suggested: dict[str, int] = field(default_factory=dict)
    visited: Counter[str] = field(default_factory=Counter)
    auto_reveals: int = 0
    timeline: list[TimelineEntry] = field(default_factory=list)

    def tally(self, player_id: str) -> _Tally | None:
        return self.tallies.get(player_id)

    def name(self, player_id: str) -> str:
        return self.state.player(player_id).name if self.state.has_player(player_id) else "?"

    def mark(self, at: float, kind: str, player_id: str | None, text: str) -> None:
        seconds = round(at - (self.started_at or at), 1)
        entry = TimelineEntry(
            turn=self.turn, seconds=seconds, kind=kind, player_id=player_id, text=text
        )
        self.timeline.append(entry)

    def close_turn(self, at: float) -> None:
        if self.turn_player is not None and (t := self.tally(self.turn_player)) is not None:
            t.turn_seconds.append(at - self.turn_started)
        self.turn_player = None


def build_report(state: MatchState, records: Sequence[RecordedEvent]) -> MatchReport:
    tallies = {p.player_id: _Tally() for p in state.players()}
    run = _Pass(state=state, tallies=tallies)
    for record in records:
        handler = _HANDLERS.get(type(record.event))
        if handler is not None:
            handler(run, record.at, record.event)
    end = records[-1].at if records else state.created_at
    run.close_turn(end)

    solution = envelope(state)
    players = _players(state, tallies)
    turns = [s for t in tallies.values() for s in t.turn_seconds]
    longest = max(
        ((s, pid) for pid, t in tallies.items() for s in t.turn_seconds), default=(None, None)
    )
    summary = ReportSummary(
        duration_seconds=round(end - (run.started_at or end), 1),
        turns=run.turn,
        rounds=round(run.turn / max(len(state.turn_order), 1), 1),
        avg_turn_seconds=_round(mean(turns)) if turns else None,
        longest_turn_seconds=_round(longest[0]),
        longest_turn_player_id=longest[1],
        suggestions=sum(t.suggestions for t in tallies.values()),
        unrefuted=sum(t.unrefuted for t in tallies.values()),
        auto_reveals=run.auto_reveals,
        timeouts=sum(t.timeouts for t in tallies.values()),
        accusations_right=sum(1 for t in tallies.values() if t.accusation == "certa"),
        accusations_wrong=sum(1 for t in tallies.values() if t.accusation == "errada"),
    )
    outcome = state.outcome
    return MatchReport(
        winner_id=outcome.winner_id if outcome else None,
        reason=outcome.reason if outcome else "",
        envelope=SolutionView(suspect_id=solution[0], weapon_id=solution[1], room_id=solution[2]),
        summary=summary,
        players=players,
        highlights=_highlights(players),
        public_cards=sorted(state.cards_at(CardPlace.PUBLIC)),
        envelope_discovery=[
            EnvelopeDiscovery(
                card_id=card,
                first_suggested_turn=run.first_suggested.get(card),
                times_suggested=run.suggested[card],
            )
            for card in solution
        ],
        most_suggested=_top(run.suggested),
        most_visited_room=_top(run.visited),
        timeline=run.timeline,
    )


# -- event handlers -----------------------------------------------------------------
def _started(run: _Pass, at: float, e: ev.MatchStarted) -> None:
    run.started_at = at
    run.mark(at, "start", None, "A investigação começou.")


def _turn_started(run: _Pass, at: float, e: ev.TurnStarted) -> None:
    run.close_turn(at)
    run.turn, run.turn_player, run.turn_started, run.rolled = e.number, e.player_id, at, False


def _dice(run: _Pass, at: float, e: ev.DiceRolled) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.dice.append(sum(e.dice))
    run.rolled = True


def _moved(run: _Pass, at: float, e: ev.PawnMoved) -> None:
    mover = run.state.controller_of(e.suspect_id)
    # Only a move after rolling walks squares (an eliminated pawn is teleported).
    if not run.rolled or mover is None or mover != run.turn_player:
        return
    run.rolled = False
    if (t := run.tally(mover)) is not None:
        t.squares += len(e.path)
    if (room := room_of(e.to)) is not None:
        run.visited[room] += 1


def _passage(run: _Pass, at: float, e: ev.SecretPassageUsed) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.passages += 1
    run.visited[e.to_room] += 1


def _suggestion(run: _Pass, at: float, e: ev.SuggestionMade) -> None:
    run.suggester = e.player_id
    if (t := run.tally(e.player_id)) is not None:
        t.suggestions += 1
    for card in (e.suspect_id, e.weapon_id, e.room_id):
        run.suggested[card] += 1
        run.first_suggested.setdefault(card, run.turn)


def _summoned(run: _Pass, at: float, e: ev.PawnSummoned) -> None:
    owner = run.state.controller_of(e.suspect_id)
    if owner is not None and owner != run.suggester and (t := run.tally(owner)) is not None:
        t.summoned += 1


def _shown(run: _Pass, at: float, e: ev.CardShown) -> None:
    if (t := run.tally(e.refuter_id)) is not None:
        t.cards_shown += 1
    if (t := run.tally(e.suggester_id)) is not None:
        t.cards_received += 1


def _revealed(run: _Pass, at: float, e: ev.CardRevealed) -> None:
    if e.automatic and e.reason == "single":
        run.auto_reveals += 1


def _no_refute(run: _Pass, at: float, e: ev.PlayerCouldNotRefute) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.could_not_refute += 1


def _unrefuted(run: _Pass, at: float, e: ev.SuggestionUnrefuted) -> None:
    if (t := run.tally(e.suggester_id)) is not None:
        t.unrefuted += 1
    run.mark(at, "unrefuted", e.suggester_id, f"Ninguém refutou {run.name(e.suggester_id)}.")


def _timed_out(run: _Pass, at: float, e: ev.TurnTimedOut) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.timeouts += 1


def _took_over(run: _Pass, at: float, e: ev.BotTookOver) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.took_over = True
    how = "a pedido" if e.voluntary else "após desconexão"
    run.mark(at, "takeover", e.player_id, f"Um bot assumiu {run.name(e.player_id)} ({how}).")


def _accused(run: _Pass, at: float, e: ev.AccusationMade) -> None:
    cards = ", ".join(card_name(c) for c in (e.suspect_id, e.weapon_id, e.room_id))
    run.mark(at, "accusation", e.player_id, f"{run.name(e.player_id)} acusou: {cards}.")


def _failed(run: _Pass, at: float, e: ev.AccusationFailed) -> None:
    if (t := run.tally(e.player_id)) is not None:
        t.accusation = "errada"
    run.mark(at, "failed", e.player_id, f"{run.name(e.player_id)} errou e está fora.")


def _won(run: _Pass, at: float, e: ev.MatchWon) -> None:
    if (t := run.tally(e.winner_id)) is not None and e.reason == "accusation":
        t.accusation = "certa"
    run.mark(at, "won", e.winner_id, f"{run.name(e.winner_id)} resolveu o caso.")


def _no_winner(run: _Pass, at: float, e: ev.MatchEndedNoWinner) -> None:
    run.mark(at, "no_winner", None, "Ninguém resolveu o caso.")


# Each handler takes its own event type; the table keys guarantee the match.
_HANDLERS: dict[type[ev.Event], Callable[[_Pass, float, Any], None]] = {
    ev.MatchStarted: _started,
    ev.TurnStarted: _turn_started,
    ev.DiceRolled: _dice,
    ev.PawnMoved: _moved,
    ev.SecretPassageUsed: _passage,
    ev.SuggestionMade: _suggestion,
    ev.PawnSummoned: _summoned,
    ev.CardShown: _shown,
    ev.CardRevealed: _revealed,
    ev.PlayerCouldNotRefute: _no_refute,
    ev.SuggestionUnrefuted: _unrefuted,
    ev.TurnTimedOut: _timed_out,
    ev.BotTookOver: _took_over,
    ev.AccusationMade: _accused,
    ev.AccusationFailed: _failed,
    ev.MatchWon: _won,
    ev.MatchEndedNoWinner: _no_winner,
}


# -- derived ------------------------------------------------------------------------
def _players(state: MatchState, tallies: dict[str, _Tally]) -> list[PlayerReport]:
    winner = state.outcome.winner_id if state.outcome else None
    result: list[PlayerReport] = []
    for info in state.players():
        t = tallies[info.player_id]
        bot = state.bot_of(info.player_id)
        pure_bot = bot is not None and not bot.takeover
        result.append(
            PlayerReport(
                player_id=info.player_id,
                name=info.name,
                suspect_id=state.lobby_seat(info.player_id).suspect_id,
                bot=bot.difficulty.value if pure_bot and bot is not None else None,
                bot_took_over=t.took_over,
                status=state.status(info.player_id).state.value,
                winner=info.player_id == winner,
                accusation=t.accusation,
                turns=len(t.turn_seconds),
                avg_turn_seconds=_round(mean(t.turn_seconds)) if t.turn_seconds else None,
                suggestions=t.suggestions,
                unrefuted=t.unrefuted,
                cards_received=t.cards_received,
                cards_shown=t.cards_shown,
                could_not_refute=t.could_not_refute,
                squares_walked=t.squares,
                dice_avg=_round(mean(t.dice)) if t.dice else None,
                passages=t.passages,
                summoned=t.summoned,
                timeouts=t.timeouts,
                hand=sorted(state.hand(info.player_id)),
            )
        )
    return result


def _highlights(players: list[PlayerReport]) -> list[Highlight]:
    """Best player per stat; ties go to the earlier seat (list order)."""
    picks: list[Highlight] = []

    def best(key: str, title: str, score: Callable[[PlayerReport], float | None], fmt: str) -> None:
        scored = [(s, p) for p in players if (s := score(p)) is not None and s > 0]
        if not scored:
            return
        top = max(s for s, _ in scored)
        if key == "rapido":
            top = min(s for s, _ in scored)
        winner = next(p for s, p in scored if s == top)
        picks.append(Highlight(key=key, title=title, player_id=winner.player_id, value=fmt % top))

    best("rapido", "Mais rápido", lambda p: p.avg_turn_seconds, "%.1f s por turno")
    best("investigador", "Investigador", lambda p: p.suggestions, "%d palpites")
    best("muralha", "Muralha", lambda p: p.cards_shown, "%d cartas mostradas")
    best("andarilho", "Andarilho", lambda p: p.squares_walked, "%d casas")
    best("sortudo", "Sortudo", lambda p: p.dice_avg, "%.1f nos dados")
    return picks


def _top(counter: Counter[str]) -> CardCount | None:
    if not counter:
        return None
    card, count = counter.most_common(1)[0]
    return CardCount(card_id=card, count=count)


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 2)
