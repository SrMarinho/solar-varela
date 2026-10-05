"""Choosing and using abilities ("Habilidades" mode). Every check runs here, on the
server; the client only shows what the affordances allow."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.appliers import enabled
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, AbilityCategory, TargetKind
from solar_varela.domain.abilities.effects import EFFECTS
from solar_varela.domain.abilities.rules import AbilityRules
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchPhase
from solar_varela.domain.systems.base import Decision, Handler, System, fail, require_phase


class AbilitySystem(System):
    def __init__(self, rules: AbilityRules) -> None:
        self._rules = rules

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {cmd.ChooseAbility: self._choose, cmd.UseAbility: self._use}

    def _choose(self, d: Decision, c: cmd.ChooseAbility) -> None:
        state = d.state
        require_phase(state, MatchPhase.EM_ANDAMENTO)
        if not enabled(state):
            raise fail(ErrorCode.MODE_DISABLED, "Habilidades não estão ativas nesta partida.")
        pending = armed.offer(state, c.player_id)
        if pending is None:
            raise fail(ErrorCode.NO_OFFER, "Você não tem habilidades para escolher.")
        if c.ability_id not in pending.options:
            raise fail(ErrorCode.INVALID_TARGET, "Essa habilidade não está entre as sorteadas.")
        d.emit(ev.AbilityChosen(player_id=c.player_id, ability_id=c.ability_id))

    def _use(self, d: Decision, c: cmd.UseAbility) -> None:
        state = d.state
        denied = self._rules.usable(state, c.player_id, c.ability_id)
        if denied is not None:
            raise fail(*denied)
        reason = self._rules.target_error(state, c.player_id, c.ability_id, c.target)
        if reason is not None:
            raise fail(ErrorCode.INVALID_TARGET, reason)
        ability = ABILITIES_BY_ID[c.ability_id]
        aimed_at_player = ability.target in (TargetKind.PLAYER, TargetKind.PLAYER_CARD)
        d.emit(
            ev.AbilityUsed(
                player_id=c.player_id,
                ability_id=ability.id,
                cost=ability.cost,
                cooldown=ability.cooldown,
                target_player_id=(c.target.player_id or "") if aimed_at_player else "",
            )
        )
        if not _shielded(d, c.player_id, ability.id, ability.category, c.target.player_id):
            EFFECTS[ability.id].apply(d, c.player_id, c.target)


def _shielded(
    d: Decision, user: str, ability_id: str, category: AbilityCategory, target: str | None
) -> bool:
    """Contraespionagem stops any ability aimed at its owner (once); Disfarce stops
    investigation until the owner's next turn. The cost is paid either way."""
    if not target or target == user:
        return False
    for kind, consumed in ((armed.COUNTER_SPY, True), (armed.DISGUISE, False)):
        if kind == armed.DISGUISE and category is not AbilityCategory.INVESTIGACAO:
            continue
        effect = armed.active(d.state, target, kind)
        if effect is None:
            continue
        d.emit(
            ev.EffectTriggered(
                player_id=target, kind=kind, ability_id=effect[1], consumed=consumed
            ),
            ev.AbilityBlocked(
                player_id=user, ability_id=ability_id, by_player_id=target, blocker_id=effect[1]
            ),
        )
        return True
    return False
