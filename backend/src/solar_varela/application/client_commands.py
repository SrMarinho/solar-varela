"""Commands a client may send (whitelist). Each maps to exactly one domain command.

Server-only commands (``CreateMatch``, ``JoinLobby``, ``TimeoutExpired``) are not here,
so a client can never forge them.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from solar_varela.domain import commands as dc

Id = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[a-z_]+$")]
PlayerId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
PosKey = Annotated[str, Field(min_length=2, max_length=24, pattern=r"^(@[a-z_]+|\d{1,2},\d{1,2})$")]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        raise NotImplementedError


class PickSuspectIn(_Base):
    type: Literal["PickSuspect"]
    suspect_id: Id | None

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.PickSuspect(player_id=player_id, now=now, suspect_id=self.suspect_id)


class SetReadyIn(_Base):
    type: Literal["SetReady"]
    ready: bool

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.SetReady(player_id=player_id, now=now, ready=self.ready)


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    turn_timer: int | None = None
    refute_timer: int | None = None
    auto_refute_single: bool | None = None
    public_failed_accusation: bool | None = None
    last_standing_wins: bool | None = None
    bot_on_disconnect: bool | None = None
    broadcast: bool | None = None
    mode: Literal["classico", "habilidades"] | None = None


class UpdateSettingsIn(_Base):
    type: Literal["UpdateSettings"]
    settings: SettingsPatch

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        patch = self.settings.model_dump(exclude_unset=True)
        return dc.UpdateSettings(player_id=player_id, now=now, settings=patch)


class LeaveMatchIn(_Base):
    type: Literal["LeaveMatch"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.LeaveMatch(player_id=player_id, now=now)


class StartMatchIn(_Base):
    type: Literal["StartMatch"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.StartMatch(player_id=player_id, now=now)


class AddBotIn(_Base):
    type: Literal["AddBot"]
    difficulty: Literal["facil", "normal"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.AddBot(player_id=player_id, now=now, difficulty=self.difficulty)


class RemoveBotIn(_Base):
    type: Literal["RemoveBot"]
    bot_id: PlayerId

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.RemoveBot(player_id=player_id, now=now, bot_id=self.bot_id)


class RollDiceIn(_Base):
    type: Literal["RollDice"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.RollDice(player_id=player_id, now=now)


class MoveToIn(_Base):
    type: Literal["MoveTo"]
    path: Annotated[list[PosKey], Field(min_length=1, max_length=20)]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.MoveTo(player_id=player_id, now=now, path=tuple(self.path))


class UseSecretPassageIn(_Base):
    type: Literal["UseSecretPassage"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.UseSecretPassage(player_id=player_id, now=now)


class StayInRoomIn(_Base):
    type: Literal["StayInRoom"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.StayInRoom(player_id=player_id, now=now)


class MakeSuggestionIn(_Base):
    type: Literal["MakeSuggestion"]
    suspect_id: Id
    weapon_id: Id

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.MakeSuggestion(
            player_id=player_id, now=now, suspect_id=self.suspect_id, weapon_id=self.weapon_id
        )


class ShowCardIn(_Base):
    type: Literal["ShowCard"]
    card_id: Id

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.ShowCard(player_id=player_id, now=now, card_id=self.card_id)


class OpenAccusationIn(_Base):
    type: Literal["OpenAccusation"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.OpenAccusation(player_id=player_id, now=now)


class ConfirmAccusationIn(_Base):
    type: Literal["ConfirmAccusation"]
    suspect_id: Id
    weapon_id: Id
    room_id: Id

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.ConfirmAccusation(
            player_id=player_id,
            now=now,
            suspect_id=self.suspect_id,
            weapon_id=self.weapon_id,
            room_id=self.room_id,
        )


class CancelAccusationIn(_Base):
    type: Literal["CancelAccusation"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.CancelAccusation(player_id=player_id, now=now)


class EndTurnIn(_Base):
    type: Literal["EndTurn"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.EndTurn(player_id=player_id, now=now)


class ReturnFromAwayIn(_Base):
    type: Literal["ReturnFromAway"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.ReturnFromAway(player_id=player_id, now=now)


class HandOverToBotIn(_Base):
    type: Literal["HandOverToBot"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.HandOverToBot(player_id=player_id, now=now)


class SetSpectatingIn(_Base):
    type: Literal["SetSpectating"]
    spectating: bool

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.SetSpectating(player_id=player_id, now=now, spectating=self.spectating)


class PlayAgainIn(_Base):
    type: Literal["PlayAgain"]

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.PlayAgain(player_id=player_id, now=now)


class AbilityTargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    player_id: PlayerId | None = None
    card_id: Id | None = None
    suspect_id: Id | None = None
    weapon_id: Id | None = None
    room_id: Id | None = None
    value: Annotated[int, Field(ge=1, le=6)] | None = None
    ability_id: Id | None = None


class ChooseAbilityIn(_Base):
    type: Literal["ChooseAbility"]
    ability_id: Id

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.ChooseAbility(player_id=player_id, now=now, ability_id=self.ability_id)


class UseAbilityIn(_Base):
    type: Literal["UseAbility"]
    ability_id: Id
    target: AbilityTargetIn = AbilityTargetIn()

    def to_domain(self, player_id: str, now: float) -> dc.Command:
        return dc.UseAbility(
            player_id=player_id,
            now=now,
            ability_id=self.ability_id,
            target=dc.AbilityTarget(**self.target.model_dump()),
        )


ClientCommand = Annotated[
    PickSuspectIn
    | SetReadyIn
    | UpdateSettingsIn
    | LeaveMatchIn
    | StartMatchIn
    | PlayAgainIn
    | SetSpectatingIn
    | AddBotIn
    | RemoveBotIn
    | RollDiceIn
    | MoveToIn
    | UseSecretPassageIn
    | StayInRoomIn
    | MakeSuggestionIn
    | ShowCardIn
    | OpenAccusationIn
    | ConfirmAccusationIn
    | CancelAccusationIn
    | EndTurnIn
    | ReturnFromAwayIn
    | HandOverToBotIn
    | ChooseAbilityIn
    | UseAbilityIn,
    Field(discriminator="type"),
]


class CommandEnvelope(BaseModel):
    """Body of ``POST /matches/{id}/commands`` (GDD 5.1)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    command: ClientCommand
    client_seq: Annotated[int, Field(ge=1, le=2**31)]
    expected_version: Annotated[int | None, Field(ge=0)] = None
