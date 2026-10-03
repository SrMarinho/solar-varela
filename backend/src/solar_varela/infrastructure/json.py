"""JSON helpers (orjson) for snapshots and event payloads."""

from __future__ import annotations

from typing import Any

import orjson


def to_jsonable(value: Any) -> Any:
    """Normalize tuples/enums into plain JSON types."""
    return orjson.loads(orjson.dumps(value))
