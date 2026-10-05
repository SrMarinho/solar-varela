"""Worker side of ``simulate``: lives outside ``__main__`` so a spawned process (Windows)
can unpickle the job function."""

from __future__ import annotations

import sys
from pathlib import Path

from solar_varela.application.analysis import archive
from solar_varela.application.analysis.simulation import MatchSpec, simulate
from solar_varela.domain.engine import GameEngine, build_engine

Job = tuple[MatchSpec, str, str]
Result = tuple[str, int, str | None]

_engine: GameEngine | None = None


def run(job: Job) -> Result:
    global _engine  # noqa: PLW0603 - one engine per worker process
    spec, batch, out = job
    if _engine is None:
        _engine = build_engine()
    played = simulate(spec, _engine)
    meta = {"force": spec.force, "test_player": played.test_player, "steps": played.steps}
    record = archive.match_record(played.state, played.log, source="sim", batch=batch, meta=meta)
    archive.write(Path(out), record)
    return record["match_id"], record["turns"], spec.force


def run_safely(job: Job) -> Result | None:
    try:
        return run(job)
    except Exception as exc:  # report and keep the batch going
        print(f"FALHA {job[0]}: {exc!r}", file=sys.stderr, flush=True)
        return None
