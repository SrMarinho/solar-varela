"""What each ability does. One small class per ability, built from a few primitives
(show a card, answer a question, arm an effect, change Intuição or the dice).

An ability is playable once it has an entry in ``EFFECTS``: adding one never touches
the engine or the other systems (only an armed effect needs its hook there).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID
from solar_varela.domain.catalog import DICE_FACES, CardKind, card_kind
from solar_varela.domain.commands import AbilityTarget
from solar_varela.domain.components import CardPlace
from solar_varela.domain.state import MatchState, TurnState

if TYPE_CHECKING:
    from solar_varela.domain.systems.base import Decision


class AbilityEffect:
    def ready(self, state: MatchState, player_id: str) -> str | None:
        """Why the ability cannot be used now, before any target is chosen."""
        return None

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        return None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        raise NotImplementedError


def _turns(state: MatchState, player_id: str) -> int:
    held = armed.intuition(state, player_id)
    return held.turns if held is not None else 0


def _envelope(state: MatchState) -> tuple[str, str, str]:
    by_kind = {card_kind(c): c for c in state.cards_at(CardPlace.ENVELOPE)}
    return by_kind[CardKind.SUSPECT], by_kind[CardKind.WEAPON], by_kind[CardKind.ROOM]


def _turn_state(state: MatchState) -> TurnState | None:
    return state.turn.state if state.turn is not None else None


class _Arm(AbilityEffect):
    """Arms an effect that some other rule reads later."""

    def __init__(self, kind: str, lasts: int) -> None:
        self.kind = kind
        # Own turns it lasts; 0 keeps it until it fires.
        self.lasts = lasts

    def ready(self, state: MatchState, player_id: str) -> str | None:
        if armed.active(state, player_id, self.kind) is not None:
            return "Esse efeito já está ativo."
        return None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        expires = _turns(d.state, player_id) + self.lasts if self.lasts else 0
        d.emit(
            ev.EffectArmed(
                player_id=player_id,
                kind=self.kind,
                ability_id=_current_ability(d),
                target=target.player_id or "",
                expires_at=expires,
            )
        )


def _current_ability(d: Decision) -> str:
    """The ability being resolved: the last ``AbilityUsed`` of this decision."""
    for record in reversed(d.recorded):
        if isinstance(record.event, ev.AbilityUsed):
            return record.event.ability_id
    raise RuntimeError("effect applied outside UseAbility")


# -- investigação -----------------------------------------------------------------
class Lupa(AbilityEffect):
    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.player_id is not None
        return None if state.hand(target.player_id) else "Esse jogador não tem cartas."

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None
        card = d.rng.choice(sorted(d.state.hand(target.player_id)))
        d.emit(
            ev.CardDisclosed(
                player_id=player_id,
                card_id=card,
                from_player_id=target.player_id,
                ability_id="lupa",
            )
        )


class Interrogatorio(AbilityEffect):
    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None and target.card_id is not None
        d.emit(
            ev.QueryAnswered(
                player_id=player_id,
                ability_id="interrogatorio",
                about_player_id=target.player_id,
                card_id=target.card_id,
                answer=target.card_id in d.state.hand(target.player_id),
            )
        )


class Dossie(AbilityEffect):
    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None
        kinds = [card_kind(c) for c in d.state.hand(target.player_id)]
        d.emit(
            ev.HandProfiled(
                player_id=player_id,
                about_player_id=target.player_id,
                suspects=kinds.count(CardKind.SUSPECT),
                weapons=kinds.count(CardKind.WEAPON),
                rooms=kinds.count(CardKind.ROOM),
            )
        )


class Teoria(AbilityEffect):
    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        guess = (target.suspect_id, target.weapon_id, target.room_id)
        hits = sum(1 for g, s in zip(guess, _envelope(d.state), strict=True) if g == s)
        d.emit(
            ev.TheoryScored(
                player_id=player_id,
                suspect_id=target.suspect_id or "",
                weapon_id=target.weapon_id or "",
                room_id=target.room_id or "",
                hits=hits,
            )
        )


# -- movimento --------------------------------------------------------------------
def _after_roll(state: MatchState) -> str | None:
    if _turn_state(state) is not TurnState.MOVENDO:
        return "Use depois de rolar os dados e antes de andar."
    return None


class Atalho(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return _after_roll(state)

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        d.emit(ev.MovementBonus(player_id=player_id, amount=2))


class SegundoFolego(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return _after_roll(state)

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        dice = (d.rng.randint(1, DICE_FACES), d.rng.randint(1, DICE_FACES))
        d.emit(ev.DiceRolled(player_id=player_id, dice=dice))


class PassosLeves(_Arm):
    def __init__(self) -> None:
        super().__init__(armed.WALK_THROUGH, lasts=1)

    def ready(self, state: MatchState, player_id: str) -> str | None:
        if _turn_state(state) not in (TurnState.ESCOLHENDO_MOVIMENTO, TurnState.MOVENDO):
            return "Use antes de andar."
        return super().ready(state, player_id)


# -- palpite ----------------------------------------------------------------------
class Pressao(_Arm):
    def __init__(self) -> None:
        super().__init__(armed.REFUTE_FIRST, lasts=2)


class Imunidade(_Arm):
    def __init__(self) -> None:
        super().__init__(armed.IMMUNE, lasts=1)


# -- defesa -----------------------------------------------------------------------
class Furto(AbilityEffect):
    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.player_id is not None
        held = armed.intuition(state, target.player_id)
        return None if held is not None and held.points > 0 else "Esse jogador não tem Intuição."

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None
        held = armed.intuition(d.state, target.player_id)
        assert held is not None
        amount = min(2, held.points)
        d.emit(
            ev.IntuitionChanged(player_id=target.player_id, delta=-amount, reason="furto"),
            ev.IntuitionChanged(player_id=player_id, delta=amount, reason="furto"),
        )


# -- intuição ---------------------------------------------------------------------
class Meditacao(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        if _turn_state(state) is not TurnState.ESCOLHENDO_MOVIMENTO:
            return "Use no começo do turno, antes de se mover."
        return None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        d.emit(
            ev.IntuitionChanged(player_id=player_id, delta=2, reason="meditacao"),
            ev.MovementForfeited(player_id=player_id),
        )


class SegundaChance(_Arm):
    def __init__(self) -> None:
        super().__init__(armed.SECOND_CHANCE, lasts=0)


EFFECTS: dict[str, AbilityEffect] = {
    "lupa": Lupa(),
    "interrogatorio": Interrogatorio(),
    "dossie": Dossie(),
    "teoria": Teoria(),
    "atalho": Atalho(),
    "segundo_folego": SegundoFolego(),
    "passos_leves": PassosLeves(),
    "pressao": Pressao(),
    "imunidade": Imunidade(),
    "furto": Furto(),
    "meditacao": Meditacao(),
    "segunda_chance": SegundaChance(),
}
assert set(EFFECTS) <= set(ABILITIES_BY_ID)


def playable_ids() -> list[str]:
    """Abilities that can be offered and drawn, in catalog order."""
    return [a for a in ABILITIES_BY_ID if a in EFFECTS]
