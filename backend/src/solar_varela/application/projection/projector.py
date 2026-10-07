"""Builds a ``PlayerView`` per player (GDD 5.3, 7.2).

Security rule: the full state never leaves the server. Everything here is filtered
for the viewer; the leak tests in ``tests/application`` guard this module.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import fields, replace

from solar_varela.application.projection.log_formatter import LogContext, format_event
from solar_varela.application.projection.view import (
    AbilityOptionView,
    AffordancesView,
    ArmedEffectView,
    BoardPosition,
    BoardView,
    EventView,
    MeView,
    OutcomeView,
    PlayerView,
    PublicPlayerView,
    ReachableTarget,
    RefutationView,
    SeenCardView,
    SettingsView,
    ShowCardRequestView,
    SolutionView,
    SpectatorView,
    TurnView,
    WatchedPlayerView,
    WatchView,
)
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.board import Pos, coords, room_of
from solar_varela.domain.catalog import RECONNECT_GRACE_SECONDS
from solar_varela.domain.components import (
    ArmedEffects,
    CardPlace,
    KnownEnvelope,
    Position,
    SeenCards,
    WeaponToken,
)
from solar_varela.domain.engine import GameEngine
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.domain.systems.accusation import envelope
from solar_varela.domain.systems.bots import BotSystem

CONNECTED_WINDOW_SECONDS = 10


def position_view(pos: Pos) -> BoardPosition:
    room = room_of(pos)
    if room is not None:
        return BoardPosition(kind="room", room=room)
    x, y = coords(pos)
    return BoardPosition(kind="tile", x=x, y=y)


def position_key(position: BoardPosition) -> Pos:
    if position.kind == "room":
        return f"@{position.room}"
    return f"{position.x},{position.y}"


def is_visible(record: RecordedEvent, viewer_id: str, *, full: bool = False) -> bool:
    audience = record.event.audience()
    if audience is None or viewer_id in audience:
        return True
    # Full spectator view: every player's private events, never server-only ones.
    return full and bool(audience)


def full_view(state: MatchState, viewer_id: str) -> bool:
    """A spectator sees everything when no person is seated (a table of bots) or when the
    host turned on the broadcast mode ("modo transmissão")."""
    if not state.is_spectator(viewer_id):
        return False
    return state.settings.broadcast or all(state.is_bot(p.player_id) for p in state.players())


# Private events that probe the envelope itself: never shown to a spectator mid-match.
ENVELOPE_PROBES = frozenset({"EnvelopeSealed", "EnvelopeRevealed", "TheoryScored"})


def hidden_card(state: MatchState, player_id: str) -> str | None:
    """The card of a hand kept face down for spectators: a fixed per-match pick, so it
    does not change from one view to the next."""
    hand = state.hand(player_id)
    if not hand:
        return None
    return min(hand, key=lambda card: hashlib.sha256(f"{state.seed}:{card}".encode()).digest())


def spectator_secrets(state: MatchState) -> frozenset[str]:
    """Cards a spectator must not see while the match runs: the envelope and one card per
    hand (otherwise the envelope would follow by elimination). Empty once it is over."""
    if state.phase is not MatchPhase.EM_ANDAMENTO:
        return frozenset()
    hidden = {hidden_card(state, p.player_id) for p in state.players()}
    return frozenset({*envelope(state), *(c for c in hidden if c)})


def redact(event: ev.Event, secrets: frozenset[str]) -> tuple[ev.Event, bool]:
    """Drops secret cards from list fields; reports whether a single-card field names one
    (then the event is shown only as "hidden")."""
    changes: dict[str, object] = {}
    named = False
    for field in fields(event):
        value = getattr(event, field.name)
        if isinstance(value, tuple) and any(x in secrets for x in value):
            changes[field.name] = tuple(x for x in value if x not in secrets)
        elif isinstance(value, str) and value in secrets:
            named = True
    return (replace(event, **changes) if changes else event), named


class Projector:
    def __init__(self, engine: GameEngine) -> None:
        self._engine = engine

    def view(
        self,
        state: MatchState,
        viewer_id: str,
        code: str,
        now: float,
        last_seen: Mapping[str, float],
    ) -> PlayerView:
        return PlayerView(
            match_id=state.match_id,
            code=code,
            version=state.version,
            round_start_version=state.round_start_version,
            server_time=now,
            phase=state.phase.value,
            host_id=state.host_id,
            settings=SettingsView(**state.settings.to_dict()),
            turn_order=list(state.turn_order),
            turn=self._turn(state),
            me=self._me(state, viewer_id),
            players=self._players(state, now, last_seen),
            public_cards=sorted(state.cards_at(CardPlace.PUBLIC)),
            board=self._board(state),
            affordances=self._affordances(state, viewer_id),
            refutation=self._refutation(state),
            outcome=self._outcome(state),
            spectators=[
                SpectatorView(player_id=pid, name=name, is_host=state.host_id == pid)
                for pid, name in state.spectators.items()
            ],
            watch=self._watch(state, viewer_id),
        )

    def events(
        self, state: MatchState, records: Iterable[RecordedEvent], viewer_id: str
    ) -> list[EventView]:
        ctx = LogContext(state, viewer_id)
        full = full_view(state, viewer_id)
        secrets = spectator_secrets(state) if full else frozenset()
        views: list[EventView] = []
        for record in records:
            if record.version < state.round_start_version:
                continue
            if not is_visible(record, viewer_id, full=full):
                continue
            event = record.event
            audience = event.audience()
            text: str | None
            data = _jsonable(event.payload())
            if secrets and audience and viewer_id not in audience:
                # Someone else's private event read from the spectator seat.
                if event.type in ENVELOPE_PROBES:
                    continue
                event, named = redact(event, secrets)
                owner = sorted(audience)[0]
                text = (
                    f"[{ctx.who(owner)}] viu uma carta que fica oculta para quem assiste."
                    if named
                    else self._text(event, ctx, viewer_id)
                )
                data = {
                    k: (None if isinstance(v, str) and v in secrets else v)
                    for k, v in _jsonable(event.payload()).items()
                }
            else:
                text = self._text(event, ctx, viewer_id)
            views.append(
                EventView(
                    version=record.version,
                    at=record.at,
                    type=event.type,
                    data=data,
                    private=audience is not None,
                    text=text,
                )
            )
        return views

    @staticmethod
    def _text(event: ev.Event, ctx: LogContext, viewer_id: str) -> str | None:
        audience = event.audience()
        if not audience or viewer_id in audience:
            return format_event(event, ctx)
        # A spectator reading someone's private event: in that player's words, signed.
        owner = sorted(audience)[0]
        text = format_event(event, LogContext(ctx.state, owner))
        return None if text is None else f"[{ctx.who(owner)}] {text}"

    @staticmethod
    def _watch(state: MatchState, viewer_id: str) -> WatchView | None:
        if not state.is_spectator(viewer_id):
            return None
        if not full_view(state, viewer_id) or state.phase is MatchPhase.LOBBY:
            return WatchView(full=False)
        secrets = spectator_secrets(state)
        players = [
            WatchedPlayerView(
                player_id=p.player_id,
                hand=sorted(c for c in state.hand(p.player_id) if c not in secrets),
                hidden=sum(1 for c in state.hand(p.player_id) if c in secrets),
                abilities=[
                    slot[0] for slot in getattr(armed.hand(state, p.player_id), "slots", ())
                ],
                armed=[
                    ArmedEffectView(kind=kind, ability_id=ability, target=target or None)
                    for kind, ability, target, _ in _armed_effects(state, p.player_id)
                ],
            )
            for p in state.players()
        ]
        # The answer only shows once the match is decided (the outcome carries it too).
        solution = None
        if state.phase is MatchPhase.FINALIZADA:
            s, w, r = envelope(state)
            solution = SolutionView(suspect_id=s, weapon_id=w, room_id=r)
        return WatchView(full=True, players=players, envelope=solution)

    # ----------------------------------------------------------------------
    @staticmethod
    def _turn(state: MatchState) -> TurnView | None:
        turn = state.turn
        if turn is None:
            return None
        return TurnView(
            active_player_id=turn.active_player_id,
            number=turn.number,
            state=turn.state.value,
            deadline=turn.deadline,
            accusation_deadline=turn.accusation_deadline,
            dice=list(turn.dice) if turn.dice else None,
            started_in_room=turn.started_in_room,
        )

    @staticmethod
    def _me(state: MatchState, viewer_id: str) -> MeView:
        if state.is_spectator(viewer_id):
            return MeView(
                player_id=viewer_id,
                name=state.spectators[viewer_id],
                suspect_id=None,
                status="espectador",
                is_host=state.host_id == viewer_id,
                ready=False,
                hand=[],
                seen_cards=[],
                envelope=None,
                spectator=True,
            )
        entity = state.player_entity(viewer_id)
        info = state.player(viewer_id)
        seat = state.lobby_seat(viewer_id)
        status = state.status(viewer_id)
        seen = state.world.get(entity, SeenCards)
        known = state.world.try_get(entity, KnownEnvelope)
        playing = state.phase is MatchPhase.EM_ANDAMENTO
        solution: SolutionView | None = None
        if known is not None:
            solution = SolutionView(
                suspect_id=known.suspect_id, weapon_id=known.weapon_id, room_id=known.room_id
            )
        return MeView(
            player_id=viewer_id,
            name=info.name,
            suspect_id=seat.suspect_id,
            status=status.state.value,
            is_host=state.host_id == viewer_id,
            ready=seat.ready,
            hand=sorted(state.hand(viewer_id)),
            seen_cards=[
                SeenCardView(card_id=card, from_player_id=giver, turn=turn)
                for card, giver, turn in seen.entries
            ],
            envelope=solution,
            # Only meaningful while playing: once over, nobody is "being played for".
            controlled_by_bot=playing and BotSystem.under_takeover(state, viewer_id),
            armed=[
                ArmedEffectView(kind=kind, ability_id=ability, target=target or None)
                for kind, ability, target, _ in _armed_effects(state, viewer_id)
            ],
        )

    @staticmethod
    def _players(
        state: MatchState, now: float, last_seen: Mapping[str, float]
    ) -> list[PublicPlayerView]:
        result: list[PublicPlayerView] = []
        started = state.phase is not MatchPhase.LOBBY
        playing = state.phase is MatchPhase.EM_ANDAMENTO
        for info in state.players():
            seat = state.lobby_seat(info.player_id)
            status = state.status(info.player_id)
            bot = state.bot_of(info.player_id)
            intuition = armed.intuition(state, info.player_id)
            abilities = armed.hand(state, info.player_id)
            idle = now - last_seen.get(info.player_id, now)
            if (bot is not None and not bot.takeover) or idle <= CONNECTED_WINDOW_SECONDS:
                connection = "conectado"
            elif idle <= RECONNECT_GRACE_SECONDS:
                connection = "reconectando"
            else:
                connection = "desconectado"
            result.append(
                PublicPlayerView(
                    player_id=info.player_id,
                    name=info.name,
                    seat=info.seat,
                    suspect_id=seat.suspect_id,
                    ready=seat.ready,
                    is_host=state.host_id == info.player_id,
                    status=status.state.value,
                    connection=connection,
                    hand_size=len(state.hand(info.player_id)) if started else 0,
                    has_accused=status.has_accused,
                    bot=bot.difficulty.value if bot is not None and not bot.takeover else None,
                    controlled_by_bot=playing and bot is not None and bot.takeover,
                    intuition=intuition.points if intuition is not None else None,
                    intuition_cap=intuition.cap if intuition is not None else None,
                    ability_count=len(abilities.slots) if abilities is not None else None,
                )
            )
        return result

    @staticmethod
    def _board(state: MatchState) -> BoardView | None:
        if state.phase is MatchPhase.LOBBY or state.phase is MatchPhase.ENCERRADA:
            return None
        pawns = {sid: position_view(pos) for sid, pos in state.pawn_positions().items()}
        weapons = {
            token.weapon_id: position_view(pos.pos)
            for _, token, pos in state.world.query2(WeaponToken, Position)
        }
        return BoardView(pawns=pawns, weapons=weapons)

    def _affordances(self, state: MatchState, viewer_id: str) -> AffordancesView:
        a = self._engine.affordances(state, viewer_id)
        reachable = None
        if a.reachable is not None:
            reachable = [
                ReachableTarget(to=position_view(dest), path=[position_view(p) for p in path])
                for dest, path in sorted(a.reachable.items())
            ]
        must_show = None
        if a.must_show_card is not None:
            must_show = ShowCardRequestView(
                options=list(a.must_show_card.options), deadline=a.must_show_card.deadline
            )
        return AffordancesView(
            can_roll=a.can_roll,
            can_use_passage=a.can_use_passage,
            can_stay=a.can_stay,
            reachable=reachable,
            can_suggest=a.can_suggest,
            suggestion_room=a.suggestion_room,
            can_accuse=a.can_accuse,
            can_cancel_accusation=a.can_cancel_accusation,
            can_confirm_accusation=a.can_confirm_accusation,
            can_end_turn=a.can_end_turn,
            must_show_card=must_show,
            can_return_from_away=a.can_return_from_away,
            can_hand_over_to_bot=a.can_hand_over_to_bot,
            can_pick_suspect=a.can_pick_suspect,
            can_set_ready=a.can_set_ready,
            can_update_settings=a.can_update_settings,
            can_start=a.can_start,
            abilities=[
                AbilityOptionView(
                    ability_id=o.ability_id,
                    usable=o.usable,
                    reason=o.reason,
                    cost=o.cost,
                    ready_in=o.ready_in,
                    uses_left=o.uses_left,
                )
                for o in a.abilities
            ],
            ability_offer=list(a.ability_offer) if a.ability_offer is not None else None,
            reasons=dict(a.reasons),
        )

    @staticmethod
    def _refutation(state: MatchState) -> RefutationView | None:
        r = state.refutation
        if r is None:
            return None
        # Public part only: options stay in the refuter's affordances.
        return RefutationView(
            suggester_id=r.suggester_id,
            refuter_id=r.refuter_id,
            suspect_id=r.suspect_id,
            weapon_id=r.weapon_id,
            room_id=r.room_id,
            deadline=r.deadline,
        )

    @staticmethod
    def _outcome(state: MatchState) -> OutcomeView | None:
        if state.outcome is None:
            return None
        solution = None
        if state.phase is MatchPhase.FINALIZADA:
            s, w, r = envelope(state)
            solution = SolutionView(suspect_id=s, weapon_id=w, room_id=r)
        return OutcomeView(
            winner_id=state.outcome.winner_id, reason=state.outcome.reason, envelope=solution
        )


def _armed_effects(state: MatchState, viewer_id: str) -> tuple[armed.Effect, ...]:
    effects = state.world.try_get(state.player_entity(viewer_id), ArmedEffects)
    return effects.effects if effects is not None else ()


def _jsonable(value: object) -> dict[str, object]:
    def convert(item: object) -> object:
        if isinstance(item, tuple | list):
            return [convert(i) for i in item]
        if isinstance(item, dict):
            return {k: convert(v) for k, v in item.items()}
        return item

    result = convert(value)
    if not isinstance(result, dict):
        raise TypeError("event payload must be a mapping")
    return result
