"""``apply(state, event)``: the only place where match state mutates.

Each event type has exactly one applier. Replaying the stored events from an empty
state rebuilds the match exactly.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from solar_varela.domain import events as ev
from solar_varela.domain.abilities import appliers as abilities
from solar_varela.domain.board import room_pos
from solar_varela.domain.catalog import ALL_CARD_IDS, SUSPECT_IDS, card_kind
from solar_varela.domain.components import (
    BotControl,
    BotDifficulty,
    Card,
    CardLocation,
    CardPlace,
    KnownEnvelope,
    LobbySeat,
    Pawn,
    PlayerInfo,
    PlayerState,
    PlayerStatus,
    Position,
    SeenCards,
    TurnFlags,
    WeaponToken,
)
from solar_varela.domain.ecs import World
from solar_varela.domain.settings import RoomSettings
from solar_varela.domain.state import (
    MatchPhase,
    MatchState,
    Outcome,
    RefutationInfo,
    TurnInfo,
    TurnState,
)

E = TypeVar("E", bound=ev.Event)
Applier = Callable[[MatchState, Any], None]


class StateEvolver:
    def __init__(self) -> None:
        self._appliers: dict[type[ev.Event], Applier] = {}
        self._register_all()

    def apply(self, state: MatchState, event: ev.Event) -> None:
        applier = self._appliers.get(type(event))
        if applier is None:
            raise KeyError(f"no applier for {event.type}")
        applier(state, event)
        state.version += 1

    def on(self, kind: type[E], applier: Callable[[MatchState, E], None]) -> None:
        self._appliers[kind] = applier

    # ----------------------------------------------------------------------
    def _register_all(self) -> None:
        self.on(ev.MatchCreated, _match_created)
        self.on(ev.PlayerJoined, _player_joined)
        self.on(ev.BotJoined, _bot_joined)
        self.on(ev.BotTookOver, _bot_took_over)
        self.on(ev.PlayerResumedControl, _player_resumed_control)
        self.on(ev.PlayerLeft, lambda s, e: s.world.destroy(s.player_entity(e.player_id)))
        self.on(ev.SpectatorJoined, _spectator_joined)
        self.on(ev.SpectatorLeft, _spectator_left)
        self.on(ev.HostChanged, _host_changed)
        self.on(ev.SuspectPicked, _suspect_picked)
        self.on(ev.ReadyChanged, _ready_changed)
        self.on(ev.SettingsUpdated, _settings_updated)
        self.on(ev.MatchClosed, _match_closed)
        self.on(ev.LobbyReopened, _lobby_reopened)
        self.on(ev.MatchStarted, _match_started)
        self.on(ev.EnvelopeSealed, _envelope_sealed)
        self.on(ev.HandDealt, _hand_dealt)
        self.on(ev.TurnStarted, _turn_started)
        self.on(ev.TurnSkipped, _noop)
        self.on(ev.TurnEnded, _turn_ended)
        self.on(ev.TurnTimedOut, _turn_timed_out)
        self.on(ev.TurnDeadlineExtended, _turn_deadline_extended)
        self.on(ev.PlayerWentAway, _player_went_away)
        self.on(ev.PlayerReturned, _player_returned)
        self.on(ev.DiceRolled, _dice_rolled)
        self.on(ev.PawnMoved, _pawn_moved)
        self.on(ev.SecretPassageUsed, _secret_passage_used)
        self.on(ev.StayedInRoom, _stayed_in_room)
        self.on(ev.SuggestionMade, _suggestion_made)
        self.on(ev.PawnSummoned, _pawn_summoned)
        self.on(ev.WeaponMoved, _weapon_moved)
        self.on(ev.PlayerCouldNotRefute, _noop)
        self.on(ev.RefutationRequested, _refutation_requested)
        self.on(ev.RefutationOptions, _refutation_options)
        self.on(ev.CardRevealed, _card_revealed)
        self.on(ev.CardShown, _suggestion_resolved)
        self.on(ev.SuggestionUnrefuted, _suggestion_resolved)
        self.on(ev.AccusationOpened, _accusation_opened)
        self.on(ev.AccusationCancelled, _accusation_cancelled)
        self.on(ev.AccusationMade, _accusation_made)
        self.on(ev.AccusationFailed, _noop)
        self.on(ev.EnvelopeRevealed, _envelope_revealed)
        self.on(ev.PlayerEliminated, _player_eliminated)
        self.on(ev.MatchWon, _match_won)
        self.on(ev.MatchEndedNoWinner, _match_ended_no_winner)
        abilities.register(self.on)


def _noop(state: MatchState, event: ev.Event) -> None:
    return None


# -- lobby -------------------------------------------------------------------
def _match_created(state: MatchState, e: ev.MatchCreated) -> None:
    state.host_id = e.host_id
    state.settings = RoomSettings.from_dict(e.settings)
    state.phase = MatchPhase.LOBBY


def _player_joined(state: MatchState, e: ev.PlayerJoined) -> None:
    state.world.create(
        state.player_entity(e.player_id),
        PlayerInfo(player_id=e.player_id, name=e.name, seat=e.seat),
        LobbySeat(),
        PlayerStatus(),
        TurnFlags(),
        SeenCards(),
    )
    state.next_seat = max(state.next_seat, e.seat + 1)


def _bot_joined(state: MatchState, e: ev.BotJoined) -> None:
    _player_joined(state, ev.PlayerJoined(player_id=e.player_id, name=e.name, seat=e.seat))
    state.world.add(
        state.player_entity(e.player_id), BotControl(difficulty=BotDifficulty(e.difficulty))
    )


def _bot_took_over(state: MatchState, e: ev.BotTookOver) -> None:
    entity = state.player_entity(e.player_id)
    state.world.add(
        entity,
        BotControl(difficulty=BotDifficulty.NORMAL, takeover=True, voluntary=e.voluntary),
    )
    status = state.status(e.player_id)
    if status.state is PlayerState.AUSENTE:
        # The bot keeps the seat in play, so its turns are no longer skipped.
        status.state = PlayerState.ATIVO
    status.consecutive_timeouts = 0


def _player_resumed_control(state: MatchState, e: ev.PlayerResumedControl) -> None:
    state.world.remove(state.player_entity(e.player_id), BotControl)


def _spectator_joined(state: MatchState, e: ev.SpectatorJoined) -> None:
    state.spectators[e.player_id] = e.name


def _spectator_left(state: MatchState, e: ev.SpectatorLeft) -> None:
    state.spectators.pop(e.player_id, None)


def _host_changed(state: MatchState, e: ev.HostChanged) -> None:
    state.host_id = e.player_id


def _suspect_picked(state: MatchState, e: ev.SuspectPicked) -> None:
    seat = state.lobby_seat(e.player_id)
    seat.suspect_id = e.suspect_id
    seat.ready = False


def _ready_changed(state: MatchState, e: ev.ReadyChanged) -> None:
    state.lobby_seat(e.player_id).ready = e.ready


def _settings_updated(state: MatchState, e: ev.SettingsUpdated) -> None:
    state.settings = RoomSettings.from_dict(e.settings)
    for _, seat in state.world.query(LobbySeat):
        seat.ready = False


def _lobby_reopened(state: MatchState, e: ev.LobbyReopened) -> None:
    players = [
        (p, state.lobby_seat(p.player_id), state.bot_of(p.player_id)) for p in state.players()
    ]
    state.world = World()
    for player, seat, bot in players:
        seat.ready = bot is not None and not bot.takeover
        entity = state.world.create(
            state.player_entity(player.player_id),
            player,
            seat,
            PlayerStatus(),
            TurnFlags(),
            SeenCards(),
        )
        if bot is not None and not bot.takeover:
            state.world.add(entity, bot)
    state.phase = MatchPhase.LOBBY
    state.turn_order = ()
    state.turn = None
    state.refutation = None
    state.outcome = None
    state.round_start_version = state.version + 1


def _match_closed(state: MatchState, e: ev.MatchClosed) -> None:
    state.phase = MatchPhase.ENCERRADA
    state.outcome = Outcome(winner_id=None, reason=e.reason)


# -- setup -------------------------------------------------------------------
def _match_started(state: MatchState, e: ev.MatchStarted) -> None:
    state.phase = MatchPhase.EM_ANDAMENTO
    state.turn_order = e.turn_order
    for card_id in ALL_CARD_IDS:
        state.world.create(
            state.card_entity(card_id),
            Card(card_id=card_id, kind=card_kind(card_id).value),
        )
    for card_id in e.public_cards:
        state.world.add(state.card_entity(card_id), CardLocation(place=CardPlace.PUBLIC))
    for suspect_id in SUSPECT_IDS:
        state.world.create(
            state.pawn_entity(suspect_id),
            Pawn(suspect_id=suspect_id),
            Position(pos=e.pawns[suspect_id]),
        )
    for weapon_id, pos in e.weapons.items():
        state.world.create(
            state.weapon_entity(weapon_id), WeaponToken(weapon_id=weapon_id), Position(pos=pos)
        )
    abilities.on_match_started(state)


def _envelope_sealed(state: MatchState, e: ev.EnvelopeSealed) -> None:
    for card_id in (e.suspect_id, e.weapon_id, e.room_id):
        state.world.add(state.card_entity(card_id), CardLocation(place=CardPlace.ENVELOPE))


def _hand_dealt(state: MatchState, e: ev.HandDealt) -> None:
    for card_id in e.cards:
        state.world.add(
            state.card_entity(card_id), CardLocation(place=CardPlace.HAND, owner=e.player_id)
        )


# -- turn --------------------------------------------------------------------
def _turn_started(state: MatchState, e: ev.TurnStarted) -> None:
    state.turn = TurnInfo(
        active_player_id=e.player_id,
        number=e.number,
        state=TurnState.ESCOLHENDO_MOVIMENTO,
        started_at=e.started_at,
        deadline=e.deadline,
        started_in_room=e.started_in_room,
    )
    abilities.on_turn_started(state, e.player_id)


def _turn_ended(state: MatchState, e: ev.TurnEnded) -> None:
    flags = state.world.get(state.player_entity(e.player_id), TurnFlags)
    flags.transported = False
    if e.reason != "timeout":
        state.status(e.player_id).consecutive_timeouts = 0
    state.turn = None


def _turn_timed_out(state: MatchState, e: ev.TurnTimedOut) -> None:
    state.status(e.player_id).consecutive_timeouts = e.consecutive


def _turn_deadline_extended(state: MatchState, e: ev.TurnDeadlineExtended) -> None:
    _turn(state).deadline = e.deadline


def _player_went_away(state: MatchState, e: ev.PlayerWentAway) -> None:
    state.status(e.player_id).state = PlayerState.AUSENTE


def _player_returned(state: MatchState, e: ev.PlayerReturned) -> None:
    status = state.status(e.player_id)
    status.state = PlayerState.ATIVO
    status.consecutive_timeouts = 0


# -- movement ----------------------------------------------------------------
def _turn(state: MatchState) -> TurnInfo:
    assert state.turn is not None
    return state.turn


def _dice_rolled(state: MatchState, e: ev.DiceRolled) -> None:
    turn = _turn(state)
    turn.dice = e.dice
    turn.state = TurnState.MOVENDO


def _set_pawn(state: MatchState, suspect_id: str, pos: str) -> None:
    state.world.get(state.pawn_entity(suspect_id), Position).pos = pos


def _pawn_moved(state: MatchState, e: ev.PawnMoved) -> None:
    _set_pawn(state, e.suspect_id, e.to)
    controller = state.controller_of(e.suspect_id)
    turn = state.turn
    if turn is None or controller != turn.active_player_id:
        return
    flags = state.world.get(state.player_entity(controller), TurnFlags)
    if flags.suggestion_lock_room and e.to != room_pos(flags.suggestion_lock_room):
        flags.suggestion_lock_room = None
    if turn.state in (TurnState.MOVENDO, TurnState.ESCOLHENDO_MOVIMENTO):
        turn.state = TurnState.NO_COMODO if e.to.startswith("@") else TurnState.NO_CORREDOR


def _secret_passage_used(state: MatchState, e: ev.SecretPassageUsed) -> None:
    _set_pawn(state, e.suspect_id, room_pos(e.to_room))
    flags = state.world.get(state.player_entity(e.player_id), TurnFlags)
    flags.suggestion_lock_room = None
    _turn(state).state = TurnState.NO_COMODO


def _stayed_in_room(state: MatchState, e: ev.StayedInRoom) -> None:
    _turn(state).state = TurnState.NO_COMODO


# -- suggestion --------------------------------------------------------------
def _suggestion_made(state: MatchState, e: ev.SuggestionMade) -> None:
    turn = _turn(state)
    turn.has_suggested = True
    flags = state.world.get(state.player_entity(e.player_id), TurnFlags)
    if not e.remote:
        flags.suggestion_lock_room = e.room_id
    flags.transported = False


def _pawn_summoned(state: MatchState, e: ev.PawnSummoned) -> None:
    _set_pawn(state, e.suspect_id, room_pos(e.to_room))
    controller = state.controller_of(e.suspect_id)
    if controller is not None:
        flags = state.world.get(state.player_entity(controller), TurnFlags)
        flags.transported = True
        flags.suggestion_lock_room = None


def _weapon_moved(state: MatchState, e: ev.WeaponMoved) -> None:
    state.world.get(state.weapon_entity(e.weapon_id), Position).pos = room_pos(e.to_room)


def _refutation_requested(state: MatchState, e: ev.RefutationRequested) -> None:
    turn = _turn(state)
    turn.state = TurnState.AGUARDANDO_REFUTACAO
    state.refutation = RefutationInfo(
        suggester_id=e.suggester_id,
        suspect_id=e.suspect_id,
        weapon_id=e.weapon_id,
        room_id=e.room_id,
        refuter_id=e.refuter_id,
        options=(),
        deadline=e.deadline,
    )


def _refutation_options(state: MatchState, e: ev.RefutationOptions) -> None:
    assert state.refutation is not None
    state.refutation.options = e.options


def _card_revealed(state: MatchState, e: ev.CardRevealed) -> None:
    seen = state.world.get(state.player_entity(e.suggester_id), SeenCards)
    seen.entries = (*seen.entries, (e.card_id, e.refuter_id, e.turn))


def _suggestion_resolved(state: MatchState, e: ev.Event) -> None:
    state.refutation = None
    _turn(state).state = TurnState.POS_PALPITE


# -- accusation --------------------------------------------------------------
def _accusation_opened(state: MatchState, e: ev.AccusationOpened) -> None:
    turn = _turn(state)
    turn.return_to = turn.state
    turn.state = TurnState.ACUSANDO
    turn.accusation_deadline = e.deadline


def _accusation_cancelled(state: MatchState, e: ev.AccusationCancelled) -> None:
    turn = _turn(state)
    turn.state = turn.return_to or TurnState.ESCOLHENDO_MOVIMENTO
    turn.return_to = None
    turn.accusation_deadline = None


def _accusation_made(state: MatchState, e: ev.AccusationMade) -> None:
    state.status(e.player_id).has_accused = True
    turn = state.turn
    if turn is not None:
        turn.accusation_deadline = None


def _envelope_revealed(state: MatchState, e: ev.EnvelopeRevealed) -> None:
    state.world.add(
        state.player_entity(e.player_id),
        KnownEnvelope(suspect_id=e.suspect_id, weapon_id=e.weapon_id, room_id=e.room_id),
    )


def _player_eliminated(state: MatchState, e: ev.PlayerEliminated) -> None:
    state.status(e.player_id).state = PlayerState.ELIMINADO


def _match_won(state: MatchState, e: ev.MatchWon) -> None:
    state.status(e.winner_id).state = PlayerState.VENCEDOR
    state.phase = MatchPhase.FINALIZADA
    state.outcome = Outcome(winner_id=e.winner_id, reason=e.reason)
    state.turn = None
    state.refutation = None


def _match_ended_no_winner(state: MatchState, e: ev.MatchEndedNoWinner) -> None:
    state.phase = MatchPhase.FINALIZADA
    state.outcome = Outcome(winner_id=None, reason=e.reason)
    state.turn = None
    state.refutation = None
