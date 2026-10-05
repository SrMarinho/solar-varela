"""Suggestion and refutation (GDD 3.5, 3.6, 4.3)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities import refutation as hooks
from solar_varela.domain.board import room_of, room_pos
from solar_varela.domain.catalog import SUSPECTS_BY_ID, WEAPONS_BY_ID
from solar_varela.domain.components import Position, TurnFlags
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchPhase, MatchState, RefutationInfo, TurnState
from solar_varela.domain.systems.base import (
    Decision,
    Handler,
    System,
    fail,
    require_active_turn,
    require_phase,
)

MIN_TURN_TIME_AFTER_REFUTATION = 30


class SuggestionRules:
    @staticmethod
    def block_reason(state: MatchState, player_id: str) -> tuple[ErrorCode, str] | None:
        """Why the player cannot suggest right now (``None`` if allowed)."""
        turn = state.turn
        if turn is None or turn.active_player_id != player_id:
            return ErrorCode.NOT_YOUR_TURN, "Não é a sua vez."
        if turn.suggestion_barred:
            return ErrorCode.ALREADY_SUGGESTED, "A Chave mestra não deixa palpitar neste turno."
        if turn.has_suggested:
            return ErrorCode.ALREADY_SUGGESTED, "Você já fez um palpite neste turno."
        room = room_of(state.pawn_pos(state.suspect_of(player_id)))
        if room is None:
            return ErrorCode.NOT_IN_ROOM, "Palpites só podem ser feitos dentro de um cômodo."
        if turn.state is not TurnState.NO_COMODO:
            return ErrorCode.INVALID_PHASE, "Termine o movimento antes de palpitar."
        flags = state.world.get(state.player_entity(player_id), TurnFlags)
        if flags.suggestion_lock_room == room:
            return (
                ErrorCode.REPEAT_ROOM,
                "Você já palpitou neste cômodo no turno anterior. Saia e volte.",
            )
        return None


class SuggestionSystem(System):
    def __init__(self, rules: SuggestionRules) -> None:
        self._rules = rules

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {cmd.MakeSuggestion: self._suggest, cmd.ShowCard: self._show_card}

    def _suggest(self, d: Decision, c: cmd.MakeSuggestion) -> None:
        state = d.state
        require_active_turn(state, c.player_id)
        blocked = self._rules.block_reason(state, c.player_id)
        if blocked is not None:
            raise fail(*blocked)
        if c.suspect_id not in SUSPECTS_BY_ID:
            raise fail(ErrorCode.UNKNOWN_SUSPECT, "Suspeito desconhecido.")
        if c.weapon_id not in WEAPONS_BY_ID:
            raise fail(ErrorCode.UNKNOWN_WEAPON, "Arma desconhecida.")
        room = room_of(state.pawn_pos(state.suspect_of(c.player_id)))
        assert room is not None
        make_suggestion(d, c.player_id, c.suspect_id, c.weapon_id, room)

    def _show_card(self, d: Decision, c: cmd.ShowCard) -> None:
        state = d.state
        require_phase(state, MatchPhase.EM_ANDAMENTO)
        refutation = state.refutation
        if refutation is None or refutation.refuter_id != c.player_id:
            raise fail(ErrorCode.NOT_REFUTER, "Você não está refutando agora.")
        if c.card_id not in refutation.options:
            raise fail(ErrorCode.INVALID_CARD, "Essa carta não refuta o palpite.")
        reveal(d, c.player_id, c.card_id, automatic=False, cited=_cited(refutation))

    def auto_reveal(self, d: Decision) -> None:
        """Refutation timer expired: show a random valid card."""
        refutation = d.state.refutation
        assert refutation is not None
        card = d.rng.choice(sorted(refutation.options))
        reveal(
            d,
            refutation.refuter_id,
            card,
            automatic=True,
            reason="timeout",
            cited=_cited(refutation),
        )


# -- the suggestion itself (also made remotely by Palpite à distância) ---------------------
def make_suggestion(
    d: Decision, suggester: str, suspect: str, weapon: str, room: str, *, remote: bool = False
) -> None:
    """Announces the suggestion, brings the pieces (unless remote or hidden) and starts
    asking for a refutation. The caller has already checked it is allowed."""
    hidden = hooks.hidden(d, suggester)
    d.emit(
        ev.SuggestionMade(
            player_id=suggester,
            suspect_id=suspect,
            weapon_id=weapon,
            room_id=room,
            hidden=hidden,
            remote=remote,
        )
    )
    if not remote and not hidden:
        _bring_pieces(d, suspect, weapon, room)
    _begin_refutation(d, suggester, suspect, weapon, room)


def _bring_pieces(d: Decision, suspect: str, weapon: str, room: str) -> None:
    state = d.state
    target = room_pos(room)
    pawn_from = state.pawn_pos(suspect)
    immune = _immune_controller(state, suspect)
    if pawn_from != target and immune is not None:
        d.emit(
            ev.EffectTriggered(
                player_id=immune, kind=armed.IMMUNE, ability_id="imunidade", consumed=False
            )
        )
    elif pawn_from != target:
        d.emit(ev.PawnSummoned(suspect_id=suspect, from_pos=pawn_from, to_room=room))
    weapon_from = state.world.get(state.weapon_entity(weapon), Position).pos
    if weapon_from != target:
        d.emit(ev.WeaponMoved(weapon_id=weapon, from_pos=weapon_from, to_room=room))


def _immune_controller(state: MatchState, suspect_id: str) -> str | None:
    """The player whose pawn this is, if an armed Imunidade keeps it in place."""
    controller = state.controller_of(suspect_id)
    if controller is not None and armed.active(state, controller, armed.IMMUNE):
        return controller
    return None


def _begin_refutation(d: Decision, suggester: str, suspect: str, weapon: str, room: str) -> None:
    state = d.state
    cited = {suspect, weapon, room}
    asked = hooks.refuters(d, suggester)
    hooks.read_lips(d, suggester, asked, cited)
    forced = hooks.forced_card(d, suggester)
    everyone_shows = hooks.group(d, suggester)
    for index, candidate in enumerate(asked):
        matches = tuple(sorted(cited.intersection(state.hand(candidate))))
        if not matches:
            d.emit(ev.PlayerCouldNotRefute(player_id=candidate))
            continue
        if hooks.alibi(d, candidate):
            continue
        if everyone_shows:
            hooks.show_the_rest(d, suggester, asked[index + 1 :], cited)
        if forced in matches:
            reveal(d, candidate, forced, automatic=True, reason="forced", cited=cited)
            return
        if len(matches) == 1 and state.settings.auto_refute_single:
            reveal(d, candidate, matches[0], automatic=True, reason="single", cited=cited)
            return
        d.emit(
            ev.RefutationRequested(
                refuter_id=candidate,
                suggester_id=suggester,
                suspect_id=suspect,
                weapon_id=weapon,
                room_id=room,
                deadline=d.now + state.settings.refute_timer,
            ),
            ev.RefutationOptions(refuter_id=candidate, options=matches),
        )
        return
    d.emit(ev.SuggestionUnrefuted(suggester_id=suggester))
    _extend_turn(d)


def reveal(
    d: Decision,
    refuter: str,
    card_id: str,
    *,
    automatic: bool,
    cited: set[str],
    reason: str = "",
) -> None:
    turn = d.state.turn
    assert turn is not None
    suggester = turn.active_player_id
    d.emit(
        ev.CardRevealed(
            card_id=card_id,
            refuter_id=refuter,
            suggester_id=suggester,
            turn=turn.number,
            automatic=automatic,
            reason=reason,
        ),
        ev.CardShown(refuter_id=refuter, suggester_id=suggester),
    )
    hooks.spy(d, suggester, refuter, card_id)
    hooks.counter_proof(d, suggester, refuter, cited)
    _extend_turn(d)


def _extend_turn(d: Decision) -> None:
    """Refutation time should not eat the suggester's own turn clock."""
    turn = d.state.turn
    if turn is None or turn.deadline is None:
        return
    floor = d.now + MIN_TURN_TIME_AFTER_REFUTATION
    if turn.deadline < floor:
        d.emit(ev.TurnDeadlineExtended(deadline=floor))


def _cited(refutation: RefutationInfo) -> set[str]:
    return {refutation.suspect_id, refutation.weapon_id, refutation.room_id}
