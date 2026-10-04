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
from solar_varela.domain.board import room_of, room_pos
from solar_varela.domain.catalog import DICE_FACES, ROOMS_BY_ID, CardKind, card_kind
from solar_varela.domain.commands import AbilityTarget
from solar_varela.domain.components import CardPlace, SeenCards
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
                target=target.player_id or target.room_id or "",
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


class Boato(AbilityEffect):
    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        return _already_known(state, player_id, target.card_id)

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.card_id is not None
        others = (p for p in d.state.turn_order if p != player_id)
        d.emit(
            ev.QueryAnswered(
                player_id=player_id,
                ability_id="boato",
                about_player_id="",
                card_id=target.card_id,
                answer=any(target.card_id in d.state.hand(p) for p in others),
            )
        )


def _already_known(state: MatchState, player_id: str, card_id: str | None) -> str | None:
    if card_id in state.hand(player_id):
        return "Essa carta é sua."
    if card_id in state.cards_at(CardPlace.PUBLIC):
        return "Essa carta já está à vista de todos."
    return None


def _seen(state: MatchState, player_id: str) -> set[str]:
    """Cards this player already knows the place of."""
    entries = state.world.get(state.player_entity(player_id), SeenCards).entries
    return {card for card, _, _ in entries} | set(state.hand(player_id))


def _unseen_held(state: MatchState, player_id: str, holder: str) -> list[str]:
    return sorted(set(state.hand(holder)) - _seen(state, player_id))


class Diario(AbilityEffect):
    """A card no one has shown you, named with its holder."""

    def _options(self, state: MatchState, player_id: str) -> list[tuple[str, str]]:
        return [
            (card, holder)
            for holder in state.turn_order
            if holder != player_id
            for card in _unseen_held(state, player_id, holder)
        ]

    def ready(self, state: MatchState, player_id: str) -> str | None:
        return None if self._options(state, player_id) else "Você já viu todas as cartas."

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        card, holder = d.rng.choice(self._options(d.state, player_id))
        d.emit(
            ev.CardDisclosed(
                player_id=player_id, card_id=card, from_player_id=holder, ability_id="diario"
            )
        )


class Testemunho(AbilityEffect):
    """A random player shows a card you have not seen, if they still have one."""

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        others = [p for p in d.state.turn_order if p != player_id and d.state.hand(p)]
        if not others:
            return
        witness = d.rng.choice(others)
        unseen = _unseen_held(d.state, player_id, witness)
        if not unseen:
            d.emit(
                ev.QueryAnswered(
                    player_id=player_id,
                    ability_id="testemunho",
                    about_player_id=witness,
                    card_id="",
                    answer=False,
                )
            )
            return
        d.emit(
            ev.CardDisclosed(
                player_id=player_id,
                card_id=d.rng.choice(unseen),
                from_player_id=witness,
                ability_id="testemunho",
            )
        )


class Fofoca(AbilityEffect):
    """The last card shown to a player."""

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.player_id is not None
        entries = state.world.get(state.player_entity(target.player_id), SeenCards).entries
        return None if entries else "Ninguém mostrou uma carta a esse jogador ainda."

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None
        entries = d.state.world.get(d.state.player_entity(target.player_id), SeenCards).entries
        card, holder, _ = entries[-1]
        d.emit(
            ev.CardDisclosed(
                player_id=player_id, card_id=card, from_player_id=holder, ability_id="fofoca"
            )
        )


class Locate(AbilityEffect):
    """Retrato falado, Laudo balístico, Planta da casa: who holds a card of one kind."""

    def __init__(self, ability_id: str, field: str) -> None:
        self.ability_id = ability_id
        self.field = field

    def _card(self, target: AbilityTarget) -> str:
        card: str | None = getattr(target, self.field)
        assert card is not None
        return card

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        return _already_known(state, player_id, self._card(target))

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        card = self._card(target)
        holder = next((p for p in d.state.turn_order if card in d.state.hand(p)), "")
        d.emit(
            ev.CardLocated(
                player_id=player_id, ability_id=self.ability_id, card_id=card, holder_id=holder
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


class DadoViciado(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return _after_roll(state)

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        turn = d.state.turn
        assert turn is not None and turn.dice is not None and target.value is not None
        d.emit(ev.DiceRolled(player_id=player_id, dice=(target.value, turn.dice[1])))


class Corrida(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        if _turn_state(state) is not TurnState.ESCOLHENDO_MOVIMENTO:
            return "Use no lugar de rolar os dados."
        return None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        dice = (d.rng.randint(1, DICE_FACES), d.rng.randint(1, DICE_FACES))
        third = d.rng.randint(1, DICE_FACES)
        d.emit(
            ev.DiceRolled(player_id=player_id, dice=dice),
            ev.MovementBonus(player_id=player_id, amount=third),
        )


def _before_move(state: MatchState) -> str | None:
    if _turn_state(state) not in (TurnState.ESCOLHENDO_MOVIMENTO, TurnState.MOVENDO):
        return "Use antes de andar."
    return None


def _here(state: MatchState, player_id: str) -> str | None:
    return room_of(state.pawn_pos(state.suspect_of(player_id)))


def _carry(d: Decision, player_id: str, room_id: str) -> None:
    """Takes the player's pawn straight into a room; the move is over."""
    to = room_pos(room_id)
    d.emit(ev.PawnMoved(suspect_id=d.state.suspect_of(player_id), path=(to,), to=to))


class ChaveMestra(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return _before_move(state)

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        return "Você já está nesse cômodo." if _here(state, player_id) == target.room_id else None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.room_id is not None
        _carry(d, player_id, target.room_id)
        d.emit(ev.SuggestionBarred(player_id=player_id))


class Carona(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return _before_move(state)

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.player_id is not None
        room = _here(state, target.player_id)
        if room is None:
            return "O peão desse jogador não está num cômodo."
        return "Você já está nesse cômodo." if room == _here(state, player_id) else None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.player_id is not None
        room = _here(d.state, target.player_id)
        assert room is not None
        _carry(d, player_id, room)


class AtalhoSecreto(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        reason = _before_move(state)
        if reason is not None:
            return reason
        room = _here(state, player_id)
        if room is None or ROOMS_BY_ID[room].secret_passage_to is None:
            return "Use num cômodo com passagem secreta."
        return None

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.room_id is not None
        if ROOMS_BY_ID[target.room_id].secret_passage_to is None:
            return "Esse cômodo não tem passagem secreta."
        return "Você já está nesse cômodo." if _here(state, player_id) == target.room_id else None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.room_id is not None
        _carry(d, player_id, target.room_id)


class Convocacao(AbilityEffect):
    def ready(self, state: MatchState, player_id: str) -> str | None:
        return None if _here(state, player_id) else "Use dentro de um cômodo."

    def check_target(self, state: MatchState, player_id: str, target: AbilityTarget) -> str | None:
        assert target.suspect_id is not None
        if target.suspect_id == state.suspect_of(player_id):
            return "Escolha outro suspeito."
        if state.pawn_pos(target.suspect_id) == room_pos(_here(state, player_id) or ""):
            return "Esse peão já está aqui."
        controller = state.controller_of(target.suspect_id)
        if controller is not None and armed.active(state, controller, armed.IMMUNE):
            return "Esse peão está protegido pela Imunidade."
        return None

    def apply(self, d: Decision, player_id: str, target: AbilityTarget) -> None:
        assert target.suspect_id is not None
        here = _here(d.state, player_id)
        assert here is not None
        d.emit(
            ev.PawnSummoned(
                suspect_id=target.suspect_id,
                from_pos=d.state.pawn_pos(target.suspect_id),
                to_room=here,
            )
        )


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
    "boato": Boato(),
    "dossie": Dossie(),
    "olhar_atento": _Arm(armed.WATCH, lasts=1),
    "grampo": _Arm(armed.TAP, lasts=1),
    "diario": Diario(),
    "contraprova": _Arm(armed.COUNTER_PROOF, lasts=0),
    "leitura_labial": _Arm(armed.LIP_READ, lasts=0),
    "retrato": Locate("retrato", "suspect_id"),
    "laudo": Locate("laudo", "weapon_id"),
    "planta": Locate("planta", "room_id"),
    "testemunho": Testemunho(),
    "fofoca": Fofoca(),
    "teoria": Teoria(),
    "atalho": Atalho(),
    "segundo_folego": SegundoFolego(),
    "dado_viciado": DadoViciado(),
    "chave_mestra": ChaveMestra(),
    "passos_leves": PassosLeves(),
    "carona": Carona(),
    "convocacao": Convocacao(),
    "porta_trancada": _Arm(armed.LOCKED_DOOR, lasts=1),
    "corrida": Corrida(),
    "atalho_secreto": AtalhoSecreto(),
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
