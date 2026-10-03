from __future__ import annotations

from dataclasses import dataclass, field

from solar_varela.domain import commands as c
from solar_varela.domain.board import room_pos
from solar_varela.domain.catalog import SUSPECT_IDS
from solar_varela.domain.components import CardLocation, CardPlace, Position
from solar_varela.domain.engine import GameEngine, build_engine
from solar_varela.domain.events import Event, RecordedEvent
from solar_varela.domain.invariants import check_invariants
from solar_varela.domain.state import MatchState

PLAYERS = ("p1", "p2", "p3", "p4", "p5", "p6")


@dataclass
class Game:
    engine: GameEngine
    state: MatchState
    now: float = 10.0
    log: list[RecordedEvent] = field(default_factory=list)

    def run(self, command_type: type[c.Command], player: str, **kwargs: object) -> list[Event]:
        command = command_type(player_id=player, now=self.now, **kwargs)  # type: ignore[call-arg]
        self.state, recorded = self.engine.execute(self.state, command)
        self.log.extend(recorded)
        assert check_invariants(self.state) == []
        return [r.event for r in recorded]

    def types(self, events: list[Event]) -> list[str]:
        return [e.type for e in events]

    @property
    def active(self) -> str:
        assert self.state.turn is not None
        return self.state.turn.active_player_id

    # -- test-only state surgery ---------------------------------------------
    def place_pawn(self, player: str, pos: str) -> None:
        suspect = self.state.suspect_of(player)
        self.state.world.get(self.state.pawn_entity(suspect), Position).pos = pos

    def place_in_room(self, player: str, room: str) -> None:
        self.place_pawn(player, room_pos(room))

    def give_card(self, player: str, card_id: str) -> None:
        self.state.world.add(
            self.state.card_entity(card_id), CardLocation(place=CardPlace.HAND, owner=player)
        )

    def envelope(self) -> list[str]:
        return self.state.cards_at(CardPlace.ENVELOPE)

    def set_active(self, player: str) -> None:
        assert self.state.turn is not None
        self.state.turn.active_player_id = player


def lobby(players: int = 3, seed: int = 7, **settings: object) -> Game:
    engine = build_engine()
    game = Game(engine, MatchState(match_id="m1", seed=seed, created_at=0.0))
    game.run(c.CreateMatch, PLAYERS[0], name="Host", settings=dict(settings))
    for player in PLAYERS[1:players]:
        game.run(c.JoinLobby, player, name=player.upper())
    return game


def started(players: int = 3, seed: int = 7, **settings: object) -> Game:
    game = lobby(players, seed, **settings)
    for player, suspect in zip(PLAYERS[:players], SUSPECT_IDS, strict=False):
        game.run(c.PickSuspect, player, suspect_id=suspect)
        game.run(c.SetReady, player, ready=True)
    game.run(c.StartMatch, PLAYERS[0])
    return game
