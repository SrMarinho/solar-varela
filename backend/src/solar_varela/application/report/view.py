"""Shape of the end-of-match report (only served once a match is over)."""

from __future__ import annotations

from typing import Literal

from solar_varela.application.projection.view import SolutionView, ViewModel


class ReportSummary(ViewModel):
    duration_seconds: float
    turns: int
    rounds: float
    avg_turn_seconds: float | None
    longest_turn_seconds: float | None
    longest_turn_player_id: str | None
    suggestions: int
    unrefuted: int
    auto_reveals: int
    timeouts: int
    accusations_right: int
    accusations_wrong: int
    # "Habilidades" mode (zero in the classic one).
    abilities_used: int = 0
    intuition_spent: int = 0
    abilities_blocked: int = 0
    second_chances: int = 0


class AbilityUsage(ViewModel):
    ability_id: str
    uses: int


class PlayerReport(ViewModel):
    player_id: str
    name: str
    suspect_id: str | None
    bot: Literal["facil", "normal"] | None
    bot_took_over: bool
    status: str
    winner: bool
    accusation: Literal["certa", "errada"] | None
    turns: int
    avg_turn_seconds: float | None
    suggestions: int
    unrefuted: int
    cards_received: int
    cards_shown: int
    could_not_refute: int
    squares_walked: int
    dice_avg: float | None
    passages: int
    summoned: int
    timeouts: int
    hand: list[str]
    # "Habilidades" mode: every ability held during the match and how often each was used.
    abilities: list[AbilityUsage]
    abilities_used: int = 0
    intuition_spent: int = 0
    # Private answers an ability gave this player (cards shown, located, yes/no questions).
    ability_clues: int = 0
    targeted: int = 0
    blocked: int = 0
    blocks: int = 0


class Highlight(ViewModel):
    key: str
    title: str
    player_id: str
    value: str


class EnvelopeDiscovery(ViewModel):
    card_id: str
    first_suggested_turn: int | None
    times_suggested: int


class TimelineEntry(ViewModel):
    turn: int
    seconds: float
    kind: str
    player_id: str | None
    text: str


class CardCount(ViewModel):
    card_id: str
    count: int


class MatchReport(ViewModel):
    mode: str = "classico"
    winner_id: str | None
    reason: str
    envelope: SolutionView
    summary: ReportSummary
    players: list[PlayerReport]
    highlights: list[Highlight]
    public_cards: list[str]
    envelope_discovery: list[EnvelopeDiscovery]
    most_suggested: CardCount | None
    most_visited_room: CardCount | None
    # Ability id with its total uses, in the "Habilidades" mode.
    most_used_ability: CardCount | None = None
    timeline: list[TimelineEntry]
