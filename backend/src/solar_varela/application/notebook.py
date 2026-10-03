"""Detective notebook (GDD 3.10): private, validated, size-bounded."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from solar_varela.domain.catalog import ALL_CARD_IDS, MAX_PLAYERS

Mark = Literal["vazio", "nao_tem", "tem", "talvez"]
NOTE_MAX = 280
GENERAL_NOTES_MAX = 2000
COLUMN_KEY = Annotated[str, Field(min_length=1, max_length=64)]


class CellMark(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mark: Mark
    auto: bool = False


class NotebookData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    marks: dict[str, dict[COLUMN_KEY, CellMark]] = Field(default_factory=dict)
    notes: dict[str, Annotated[str, Field(max_length=NOTE_MAX)]] = Field(default_factory=dict)
    general_notes: Annotated[str, Field(max_length=GENERAL_NOTES_MAX)] = ""
    auto_mark: bool = True

    @field_validator("marks")
    @classmethod
    def _valid_marks(cls, value: dict[str, dict[str, CellMark]]) -> dict[str, dict[str, CellMark]]:
        for card_id, columns in value.items():
            if card_id not in ALL_CARD_IDS:
                raise ValueError(f"carta desconhecida: {card_id}")
            if len(columns) > MAX_PLAYERS + 1:
                raise ValueError("colunas demais")
        return value

    @field_validator("notes")
    @classmethod
    def _valid_notes(cls, value: dict[str, str]) -> dict[str, str]:
        unknown = set(value) - set(ALL_CARD_IDS)
        if unknown:
            raise ValueError("nota para carta desconhecida")
        return value
