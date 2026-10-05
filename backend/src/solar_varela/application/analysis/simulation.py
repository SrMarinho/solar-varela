"""Headless matches: bots play through the engine and their own projection only, with no
server, database or browser. Each match is fully determined by its ``MatchSpec``."""

from __future__ import annotations

import dataclasses
import random
from dataclasses import dataclass, field

from solar_varela.application.bots.brain import BotBrain, brain_for
from solar_varela.application.projection.projector import Projector
from solar_varela.domain import commands as c
from solar_varela.domain.abilities.catalog import MODE_ABILITIES
from solar_varela.domain.components import AbilityOffer
from solar_varela.domain.engine import GameEngine, build_engine
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchPhase, MatchState

MAX_STEPS = 8000
HOST = "host"


@dataclass(frozen=True, slots=True)
class MatchSpec:
    seed: int
    players: int
    mode: str = MODE_ABILITIES
    difficulty: str = "normal"
    # "Forced" ability: the test seat keeps it instead of choosing (A/B batches).
    force: str | None = None
    test_seat: int = 0


@dataclass
class Table:
    """One match in memory: state, recorded events and a fake clock."""

    engine: GameEngine
    state: MatchState
    log: list[RecordedEvent] = field(default_factory=list)
    now: float = 0.0

    def run(self, command: c.Command) -> None:
        self.state, recorded = self.engine.execute(self.state, command)
        self.log.extend(recorded)


@dataclass(frozen=True, slots=True)
class Played:
    spec: MatchSpec
    state: MatchState
    log: list[RecordedEvent]
    steps: int
    test_player: str | None


def _cmd(kind: type[c.Command], table: Table, player: str, **kwargs: object) -> c.Command:
    return kind(player_id=player, now=table.now, **kwargs)  # type: ignore[arg-type]


def match_id(spec: MatchSpec) -> str:
    forced = f"-{spec.force}" if spec.force else ""
    return f"sim-{spec.mode[:3]}-{spec.players}p-{spec.seed}{forced}"


def set_up(spec: MatchSpec, engine: GameEngine | None = None) -> Table:
    """A lobby with one host seat and bots, started. The host seat is driven by a brain
    too, so every seat plays the same way."""
    table = Table(
        engine or build_engine(),
        MatchState(match_id=match_id(spec), seed=spec.seed, created_at=0.0),
    )
    table.run(
        _cmd(
            c.CreateMatch,
            table,
            HOST,
            name="Anfitrião",
            settings={"mode": spec.mode, "turn_timer": None},
        )
    )
    table.run(_cmd(c.PickSuspect, table, HOST, suspect_id="celeste"))
    table.run(_cmd(c.SetReady, table, HOST, ready=True))
    for _ in range(spec.players - 1):
        table.run(_cmd(c.AddBot, table, HOST, difficulty=spec.difficulty))
    table.run(_cmd(c.StartMatch, table, HOST))
    return table


def seat_under_test(spec: MatchSpec, state: MatchState) -> str:
    order = state.turn_order
    return order[spec.test_seat % len(order)]


def force_ability(table: Table, player: str, ability: str) -> None:
    """Make ``player`` keep ``ability``: put it in their offer (taking it out of anyone
    else's), then choose it through the engine, so the log records a normal choice."""
    state = table.state
    mine = state.world.get(state.player_entity(player), AbilityOffer)
    spare = next((a for a in mine.options if a != ability), "")
    for other in state.turn_order:
        if other == player:
            continue
        offer = state.world.try_get(state.player_entity(other), AbilityOffer)
        if offer is not None and ability in offer.options:
            offer.options = tuple(spare if a == ability else a for a in offer.options)
    if ability not in mine.options:
        mine.options = (ability, *mine.options[1:])
    table.run(_cmd(c.ChooseAbility, table, player, ability_id=ability))


def play(table: Table, brains: dict[str, BotBrain]) -> int:
    """Every seat decides from its own projection until the match ends. Returns steps."""
    projector = Projector(table.engine)
    for step in range(MAX_STEPS):
        state = table.state
        if state.phase is not MatchPhase.EM_ANDAMENTO:
            return step
        if state.refutation is not None:
            seat = state.refutation.refuter_id
        elif state.turn is not None:
            seat = state.turn.active_player_id
        else:
            raise RuntimeError("match in progress without a turn")
        view = projector.view(state, seat, "SIM", table.now, {})
        events = projector.events(state, table.log, seat)
        command = brains[seat].decide(view, events)
        if command is None:
            raise RuntimeError(f"{seat} had nothing to do at {state.turn}")
        domain = command.to_domain(seat, table.now)
        if state.is_bot(seat):
            domain = dataclasses.replace(domain, by_bot=True)
        table.run(domain)
        table.now += 1
    raise RuntimeError(f"match {table.state.match_id} did not finish")


def simulate(spec: MatchSpec, engine: GameEngine | None = None) -> Played:
    table = set_up(spec, engine)
    player = seat_under_test(spec, table.state) if spec.force else None
    if spec.force and player is not None:
        force_ability(table, player, spec.force)
    brains = {
        pid: brain_for(spec.difficulty, random.Random(spec.seed * 10 + i))
        for i, pid in enumerate(table.state.turn_order)
    }
    steps = play(table, brains)
    return Played(spec, table.state, table.log, steps, player)
