"""Write the OpenAPI contract consumed by the clients (``contracts/openapi.json``)."""

from __future__ import annotations

import sys
from pathlib import Path

import orjson

from solar_varela.api.main import create_app
from solar_varela.infrastructure.settings import Settings


def main(target: str) -> None:
    app = create_app(Settings(env="development"))
    spec = app.openapi()
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(orjson.dumps(spec, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS) + b"\n")
    print(f"OpenAPI written to {path.resolve()}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../contracts/openapi.json")
