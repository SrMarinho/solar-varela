"""Static game catalog: suspects, weapons, rooms, cards and rule constants (GDD 3.1, 10.1)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class CardKind(StrEnum):
    SUSPECT = "suspect"
    WEAPON = "weapon"
    ROOM = "room"


@dataclass(frozen=True, slots=True)
class Suspect:
    id: str
    name: str
    short_name: str
    color: str
    icon: str
    start: str


@dataclass(frozen=True, slots=True)
class Weapon:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class Room:
    id: str
    name: str
    secret_passage_to: str | None = None


SUSPECTS: tuple[Suspect, ...] = (
    Suspect("celeste", "Condessa Celeste Varela", "Celeste", "#C2415A", "coroa", "S1"),
    Suspect("otavio", "Coronel Otávio Brandão", "Otávio", "#E0B04A", "medalha", "S2"),
    Suspect("henrique", "Dr. Henrique Salles", "Henrique", "#3E8FB0", "estetoscopio", "S3"),
    Suspect("odette", "Madame Odette Lumière", "Odette", "#9A6BC4", "pluma", "S4"),
    Suspect("iris", "Srta. Íris Monteiro", "Íris", "#4FB286", "caneta-tinteiro", "S5"),
    Suspect("bento", "Sr. Bento Arruda", "Bento", "#9AA0A8", "sino", "S6"),
)

WEAPONS: tuple[Weapon, ...] = (
    Weapon("abridor", "Abridor de cartas de prata"),
    Weapon("arsenico", "Frasco de arsênico"),
    Weapon("revolver", "Revólver de bolso"),
    Weapon("cordao", "Cordão de cortina"),
    Weapon("estatueta", "Estatueta de bronze"),
    Weapon("bengala", "Bengala com castão de marfim"),
)

ROOMS: tuple[Room, ...] = (
    Room("biblioteca", "Biblioteca"),
    Room("salao", "Salão de Baile"),
    Room("estufa", "Estufa Tropical"),
    Room("adega", "Adega", "observatorio"),
    Room("observatorio", "Observatório", "adega"),
    Room("musica", "Sala de Música"),
    Room("cozinha", "Cozinha", "escritorio"),
    Room("escritorio", "Escritório do Barão", "cozinha"),
    Room("galeria", "Galeria de Retratos"),
)

SUSPECT_IDS: tuple[str, ...] = tuple(s.id for s in SUSPECTS)
WEAPON_IDS: tuple[str, ...] = tuple(w.id for w in WEAPONS)
ROOM_IDS: tuple[str, ...] = tuple(r.id for r in ROOMS)
ALL_CARD_IDS: tuple[str, ...] = SUSPECT_IDS + WEAPON_IDS + ROOM_IDS

SUSPECTS_BY_ID = {s.id: s for s in SUSPECTS}
WEAPONS_BY_ID = {w.id: w for w in WEAPONS}
ROOMS_BY_ID = {r.id: r for r in ROOMS}

MIN_PLAYERS = 3
MAX_PLAYERS = 6
MAX_SPECTATORS = 10
DICE_COUNT = 2
DICE_FACES = 6
TOTAL_CARDS = 21
DEALT_CARDS = 18
RECONNECT_GRACE_SECONDS = 120
AFK_TIMEOUTS = 3
ACCUSATION_TIMER_SECONDS = 20
LOBBY_TIMEOUT_SECONDS = 15 * 60


def card_kind(card_id: str) -> CardKind:
    if card_id in SUSPECTS_BY_ID:
        return CardKind.SUSPECT
    if card_id in WEAPONS_BY_ID:
        return CardKind.WEAPON
    if card_id in ROOMS_BY_ID:
        return CardKind.ROOM
    raise KeyError(card_id)


def card_name(card_id: str) -> str:
    kind = card_kind(card_id)
    if kind is CardKind.SUSPECT:
        return SUSPECTS_BY_ID[card_id].name
    if kind is CardKind.WEAPON:
        return WEAPONS_BY_ID[card_id].name
    return ROOMS_BY_ID[card_id].name
