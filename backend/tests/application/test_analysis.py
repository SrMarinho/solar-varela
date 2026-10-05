"""Balance tooling: headless matches, the archive and the report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from solar_varela.application.analysis import archive, report
from solar_varela.application.analysis.__main__ import main
from solar_varela.application.analysis.simulation import MatchSpec, simulate
from solar_varela.domain.abilities.catalog import ABILITIES
from solar_varela.domain.state import MatchPhase


def record_of(spec: MatchSpec) -> dict[str, Any]:
    played = simulate(spec)
    meta = {"force": spec.force, "test_player": played.test_player}
    return archive.match_record(played.state, played.log, source="sim", batch="t", meta=meta)


def test_a_simulated_match_ends_and_is_reproducible() -> None:
    first, second = simulate(MatchSpec(seed=3, players=4)), simulate(MatchSpec(seed=3, players=4))
    assert first.state.phase is MatchPhase.FINALIZADA
    assert [r.event for r in first.log] == [r.event for r in second.log]


def test_forced_ability_is_kept_by_the_seat_under_test() -> None:
    played = simulate(MatchSpec(seed=1, players=3, force="lupa", test_seat=1))
    assert played.test_player == played.state.turn_order[1]
    chosen = {
        (r.event.player_id, r.event.ability_id)  # type: ignore[attr-defined]
        for r in played.log
        if r.event.type == "AbilityChosen"
    }
    assert (played.test_player, "lupa") in chosen
    assert sum(1 for _, a in chosen if a == "lupa") == 1


def test_archive_round_trip(tmp_path: Path) -> None:
    record = record_of(MatchSpec(seed=2, players=3))
    archive.write(tmp_path, record)
    (loaded,) = archive.read([tmp_path])
    assert loaded == record
    assert loaded["turns"] > 0 and loaded["outcome"]["winner_id"]
    assert {p["id"] for p in loaded["players"]} == set(loaded["turn_order"])
    assert any(e["audience"] for e in loaded["events"])  # private events are kept


def fake(seed: int, force: str, won: bool) -> dict[str, Any]:
    """A two-player A/B match where the seat under test wins or not."""
    winner = "a" if won else "b"
    return {
        "seed": seed,
        "settings": {"mode": "habilidades"},
        "players": [{"id": "a"}, {"id": "b"}],
        "turn_order": ["a", "b"],
        "turns": 10,
        "outcome": {"winner_id": winner},
        "meta": {"force": force, "test_player": "a"},
        "events": [
            {"type": "AbilityChosen", "data": {"player_id": "a", "ability_id": force}},
            {"type": "AbilityUsed", "data": {"player_id": "a", "ability_id": force, "cost": 2}},
        ],
    }


def test_report_flags_an_ability_that_always_wins() -> None:
    strong, others = ABILITIES[0].id, [a.id for a in ABILITIES[1:4]]
    records = []
    for seed in range(60):
        records.append(fake(seed, strong, won=True))
        records += [fake(seed, other, won=seed % 2 == 0) for other in others]
    result = report.analyze(records)
    rows = {r.ability_id: r for r in result["rows"]}
    assert rows[strong].verdict == "forte demais"
    assert rows[strong].paired.mean > 0.3
    assert rows[strong].use_rate == 1.0 and rows[strong].avg_spent == 2
    assert rows[strong].suggestion
    assert "forte demais" in report.markdown(result, "t")


def test_cli_simulates_and_reports(tmp_path: Path) -> None:
    out = tmp_path / "m"
    assert (
        main(["simulate", "--batch", "b", "--matches", "2", "--workers", "1", "--out", str(out)])
        == 0
    )
    assert len(list((out / "b").glob("*.json"))) == 2
    assert main(["report", str(out / "b"), "--name", "test-cli"]) == 0
