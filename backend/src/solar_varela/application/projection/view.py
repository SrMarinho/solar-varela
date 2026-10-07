"""Per-player view model (GDD 7.2). This is the only shape clients ever receive."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class ViewModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class BoardPosition(ViewModel):
    kind: Literal["tile", "room"]
    x: int | None = None
    y: int | None = None
    room: str | None = None


class ReachableTarget(ViewModel):
    to: BoardPosition
    path: list[BoardPosition]


class ShowCardRequestView(ViewModel):
    options: list[str]
    deadline: float


class AbilityOptionView(ViewModel):
    ability_id: str
    usable: bool
    reason: str | None
    cost: int
    ready_in: int
    uses_left: int | None


class AffordancesView(ViewModel):
    can_roll: bool
    can_use_passage: str | None
    can_stay: bool
    reachable: list[ReachableTarget] | None
    can_suggest: bool
    suggestion_room: str | None
    can_accuse: bool
    can_cancel_accusation: bool
    can_confirm_accusation: bool
    can_end_turn: bool
    must_show_card: ShowCardRequestView | None
    can_return_from_away: bool
    can_hand_over_to_bot: bool = False
    can_pick_suspect: bool
    can_set_ready: bool
    can_update_settings: bool
    can_start: bool
    abilities: list[AbilityOptionView] = []
    ability_offer: list[str] | None = None
    reasons: dict[str, str]


class SolutionView(ViewModel):
    suspect_id: str
    weapon_id: str
    room_id: str


class SeenCardView(ViewModel):
    card_id: str
    from_player_id: str
    turn: int


class ArmedEffectView(ViewModel):
    kind: str
    ability_id: str
    target: str | None


class MeView(ViewModel):
    player_id: str
    name: str
    suspect_id: str | None
    status: str
    is_host: bool
    ready: bool
    hand: list[str]
    seen_cards: list[SeenCardView]
    envelope: SolutionView | None
    controlled_by_bot: bool = False
    # "Habilidades" mode: the viewer's armed effects (kind, ability).
    armed: list[ArmedEffectView] = []
    # Watching without a seat: no hand, no actions.
    spectator: bool = False


class PublicPlayerView(ViewModel):
    player_id: str
    name: str
    seat: int
    suspect_id: str | None
    ready: bool
    is_host: bool
    status: str
    connection: Literal["conectado", "reconectando", "desconectado"]
    hand_size: int
    has_accused: bool
    # Seat added as a bot in the lobby (its level), or None for people.
    bot: Literal["facil", "normal"] | None = None
    # A bot is playing for this person while they are disconnected.
    controlled_by_bot: bool = False
    # "Habilidades" mode (public): Intuição and how many abilities, never which.
    intuition: int | None = None
    intuition_cap: int | None = None
    ability_count: int | None = None


class TurnView(ViewModel):
    active_player_id: str
    number: int
    state: str
    deadline: float | None
    accusation_deadline: float | None
    dice: list[int] | None
    started_in_room: str | None


class RefutationView(ViewModel):
    suggester_id: str
    refuter_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    deadline: float


class OutcomeView(ViewModel):
    winner_id: str | None
    reason: str
    envelope: SolutionView | None


class SettingsView(ViewModel):
    turn_timer: int | None
    refute_timer: int
    auto_refute_single: bool
    public_failed_accusation: bool
    last_standing_wins: bool
    bot_on_disconnect: bool = False
    mode: str = "classico"
    broadcast: bool = False


class BoardView(ViewModel):
    pawns: dict[str, BoardPosition]
    weapons: dict[str, BoardPosition]


class EventView(ViewModel):
    version: int
    at: float
    type: str
    data: dict[str, Any]
    private: bool
    text: str | None


class SpectatorView(ViewModel):
    player_id: str
    name: str
    is_host: bool


class WatchedPlayerView(ViewModel):
    player_id: str
    hand: list[str]
    # Cards kept from the spectator while the match runs: the whole hand (shown at the end).
    hidden: int = 0
    abilities: list[str]
    armed: list[ArmedEffectView]


class WatchView(ViewModel):
    """What a spectator sees beyond the public table. ``full`` with a table of bots or the
    broadcast mode: abilities and private events are open, but while the match runs the
    hands and the envelope stay hidden (and private events naming a card are redacted), so
    the answer cannot be read nor guessed from the spectator seat. All opens at the end."""

    full: bool
    players: list[WatchedPlayerView] = []
    envelope: SolutionView | None = None


class PlayerView(ViewModel):
    match_id: str
    code: str
    version: int
    round_start_version: int = 0
    server_time: float
    phase: str
    host_id: str | None
    settings: SettingsView
    turn_order: list[str]
    turn: TurnView | None
    me: MeView
    players: list[PublicPlayerView]
    public_cards: list[str]
    board: BoardView | None
    affordances: AffordancesView
    refutation: RefutationView | None
    outcome: OutcomeView | None
    spectators: list[SpectatorView] = []
    watch: WatchView | None = None


class ViewUpdate(ViewModel):
    view: PlayerView
    events: list[EventView]
