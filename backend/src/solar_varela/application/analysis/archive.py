"""The match archive: one JSON file per finished match, with the full event log (private
events included). Simulated and live matches share the format, so the same report reads
both."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

import orjson

from solar_varela.domain.components import CardPlace
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchState

SCHEMA = 1


def _jsonable(value: Any) -> Any:
    return orjson.loads(orjson.dumps(value))


def match_record(
    state: MatchState,
    log: Sequence[RecordedEvent],
    *,
    source: str,
    batch: str,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    events = [
        {
            "v": r.version,
            "at": r.at,
            "type": r.event.type,
            "data": _jsonable(r.event.payload()),
            "audience": None if r.event.audience() is None else sorted(r.event.audience() or ()),
        }
        for r in log
    ]
    players = []
    for info in state.players():
        bot = state.bot_of(info.player_id)
        players.append(
            {
                "id": info.player_id,
                "name": info.name,
                "seat": info.seat,
                "suspect": state.lobby_seat(info.player_id).suspect_id,
                "bot": None if bot is None else bot.difficulty.value,
                "hand": sorted(state.hand(info.player_id)),
                "status": state.status(info.player_id).state.value,
            }
        )
    outcome = state.outcome
    return {
        "schema": SCHEMA,
        "match_id": state.match_id,
        "source": source,
        "batch": batch,
        "seed": state.seed,
        "settings": state.settings.to_dict(),
        "turn_order": list(state.turn_order),
        "players": players,
        "envelope": sorted(state.cards_at(CardPlace.ENVELOPE)),
        "outcome": None if outcome is None else _jsonable(outcome),
        "turns": sum(1 for r in log if r.event.type == "TurnStarted"),
        "duration": (log[-1].at - log[0].at) if log else 0.0,
        "meta": meta or {},
        "events": events,
    }


def write(directory: Path, record: dict[str, Any]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{record['match_id']}.json"
    path.write_bytes(orjson.dumps(record))
    return path


def read(paths: Iterable[Path]) -> Iterator[dict[str, Any]]:
    for path in paths:
        if path.is_dir():
            yield from read(sorted(path.glob("*.json")))
        elif path.suffix == ".json":
            yield orjson.loads(path.read_bytes())
