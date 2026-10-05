"""Lobby rules and match setup (GDD 3.2, 4.1)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import dealer
from solar_varela.domain.board import BOARD, room_pos
from solar_varela.domain.catalog import (
    DEALT_CARDS,
    MAX_PLAYERS,
    MAX_SPECTATORS,
    MIN_PLAYERS,
    ROOM_IDS,
    SUSPECT_IDS,
    SUSPECTS,
    SUSPECTS_BY_ID,
    WEAPON_IDS,
)
from solar_varela.domain.components import BotDifficulty
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.settings import RoomSettings
from solar_varela.domain.state import MatchPhase
from solar_varela.domain.systems.base import (
    Decision,
    Handler,
    System,
    fail,
    require_host_member,
    require_member,
    require_phase,
)
from solar_varela.domain.systems.turn import TurnSystem

NAME_MAX = 24


def clean_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not name or len(name) > NAME_MAX or not name.isprintable():
        raise fail(ErrorCode.NOT_ALLOWED, f"Nome deve ter de 1 a {NAME_MAX} caracteres.")
    return name


class LobbySystem(System):
    def __init__(self, turns: TurnSystem) -> None:
        self._turns = turns

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {
            cmd.CreateMatch: self._create,
            cmd.JoinLobby: self._join,
            cmd.JoinAsSpectator: self._spectate,
            cmd.SetSpectating: self._set_spectating,
            cmd.LeaveMatch: self._leave,
            cmd.PickSuspect: self._pick_suspect,
            cmd.SetReady: self._set_ready,
            cmd.UpdateSettings: self._update_settings,
            cmd.StartMatch: self._start,
            cmd.PlayAgain: self._play_again,
            cmd.AddBot: self._add_bot,
            cmd.RemoveBot: self._remove_bot,
        }

    # -- commands -----------------------------------------------------------
    def _create(self, d: Decision, c: cmd.CreateMatch) -> None:
        if d.state.version != 0:
            raise fail(ErrorCode.NOT_ALLOWED, "Partida já criada.")
        settings = RoomSettings.from_dict({**RoomSettings().to_dict(), **c.settings})
        d.emit(
            ev.MatchCreated(host_id=c.player_id, settings=settings.to_dict()),
            ev.PlayerJoined(player_id=c.player_id, name=clean_name(c.name), seat=0),
        )

    def _join(self, d: Decision, c: cmd.JoinLobby) -> None:
        state = d.state
        require_phase(state, MatchPhase.LOBBY)
        if state.has_player(c.player_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Você já está nesta sala.")
        if len(state.players()) >= MAX_PLAYERS:
            raise fail(ErrorCode.LOBBY_FULL, "A sala está cheia.")
        d.emit(
            ev.PlayerJoined(player_id=c.player_id, name=clean_name(c.name), seat=state.next_seat)
        )

    def _leave(self, d: Decision, c: cmd.LeaveMatch) -> None:
        state = d.state
        if state.is_spectator(c.player_id):
            # Spectators come and go at any time.
            d.emit(ev.SpectatorLeft(player_id=c.player_id))
        else:
            require_member(state, c.player_id)
            require_phase(state, MatchPhase.LOBBY)
            d.emit(ev.PlayerLeft(player_id=c.player_id))
        people = [p.player_id for p in state.humans()] + list(state.spectators)
        if not people:
            # Bots never keep a room alive on their own.
            d.emit(ev.MatchClosed(reason="empty"))
        elif state.host_id == c.player_id:
            d.emit(ev.HostChanged(player_id=people[0]))

    def _spectate(self, d: Decision, c: cmd.JoinAsSpectator) -> None:
        state = d.state
        if state.phase is MatchPhase.ENCERRADA:
            raise fail(ErrorCode.MATCH_NOT_RUNNING, "Esta sala foi encerrada.")
        if state.is_member(c.player_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Você já está nesta sala.")
        if len(state.spectators) >= MAX_SPECTATORS:
            raise fail(ErrorCode.LOBBY_FULL, "A sala já tem espectadores demais.")
        d.emit(ev.SpectatorJoined(player_id=c.player_id, name=clean_name(c.name)))

    def _set_spectating(self, d: Decision, c: cmd.SetSpectating) -> None:
        state = d.state
        require_phase(state, MatchPhase.LOBBY)
        if c.spectating:
            require_member(state, c.player_id)
            name = state.player(c.player_id).name
            d.emit(
                ev.PlayerLeft(player_id=c.player_id),
                ev.SpectatorJoined(player_id=c.player_id, name=name),
            )
            return
        if not state.is_spectator(c.player_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Você já tem um lugar na mesa.")
        if len(state.players()) >= MAX_PLAYERS:
            raise fail(ErrorCode.LOBBY_FULL, "A sala está cheia.")
        name = state.spectators[c.player_id]
        d.emit(
            ev.SpectatorLeft(player_id=c.player_id),
            ev.PlayerJoined(player_id=c.player_id, name=name, seat=state.next_seat),
        )

    def _pick_suspect(self, d: Decision, c: cmd.PickSuspect) -> None:
        state = d.state
        require_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        if c.suspect_id is not None:
            if c.suspect_id not in SUSPECTS_BY_ID:
                raise fail(ErrorCode.UNKNOWN_SUSPECT, "Suspeito desconhecido.")
            holder = state.controller_of(c.suspect_id)
            if holder is not None and holder != c.player_id:
                raise fail(ErrorCode.SUSPECT_TAKEN, "Suspeito já escolhido por outro jogador.")
        d.emit(ev.SuspectPicked(player_id=c.player_id, suspect_id=c.suspect_id))

    def _set_ready(self, d: Decision, c: cmd.SetReady) -> None:
        state = d.state
        require_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        if c.ready and state.lobby_seat(c.player_id).suspect_id is None:
            raise fail(ErrorCode.NO_SUSPECT, "Escolha um suspeito antes.")
        d.emit(ev.ReadyChanged(player_id=c.player_id, ready=c.ready))

    def _update_settings(self, d: Decision, c: cmd.UpdateSettings) -> None:
        state = d.state
        require_host_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        known = set(RoomSettings().to_dict())
        if not set(c.settings) <= known:
            raise fail(ErrorCode.INVALID_SETTINGS, "Configuração desconhecida.")
        merged = RoomSettings.from_dict({**state.settings.to_dict(), **c.settings})
        d.emit(ev.SettingsUpdated(settings=merged.to_dict()))

    def _add_bot(self, d: Decision, c: cmd.AddBot) -> None:
        state = d.state
        require_host_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        try:
            difficulty = BotDifficulty(c.difficulty)
        except ValueError as exc:
            raise fail(ErrorCode.NOT_ALLOWED, "Dificuldade desconhecida.") from exc
        if len(state.players()) >= MAX_PLAYERS:
            raise fail(ErrorCode.LOBBY_FULL, "A sala está cheia.")
        free = [s.id for s in SUSPECTS if state.controller_of(s.id) is None]
        if not free:
            raise fail(ErrorCode.SUSPECT_TAKEN, "Não há suspeito livre para o bot.")
        suspect_id = d.rng.choice(free)
        bot_id = f"{d.rng.getrandbits(128):032x}"
        name = f"Bot · {SUSPECTS_BY_ID[suspect_id].short_name}"
        d.emit(
            ev.BotJoined(
                player_id=bot_id,
                name=name[:NAME_MAX],
                seat=state.next_seat,
                difficulty=difficulty.value,
            ),
            ev.SuspectPicked(player_id=bot_id, suspect_id=suspect_id),
            ev.ReadyChanged(player_id=bot_id, ready=True),
        )

    def _remove_bot(self, d: Decision, c: cmd.RemoveBot) -> None:
        state = d.state
        require_host_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        if not state.has_player(c.bot_id) or not state.is_bot(c.bot_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Este jogador não é um bot.")
        d.emit(ev.PlayerLeft(player_id=c.bot_id))

    def _play_again(self, d: Decision, c: cmd.PlayAgain) -> None:
        if not d.state.is_member(c.player_id):
            require_member(d.state, c.player_id)
        require_phase(d.state, MatchPhase.FINALIZADA)
        d.emit(ev.LobbyReopened())

    def _start(self, d: Decision, c: cmd.StartMatch) -> None:
        state = d.state
        require_host_member(state, c.player_id)
        require_phase(state, MatchPhase.LOBBY)
        players = state.players()
        if not MIN_PLAYERS <= len(players) <= MAX_PLAYERS:
            raise fail(
                ErrorCode.NOT_ENOUGH_PLAYERS,
                f"São necessários de {MIN_PLAYERS} a {MAX_PLAYERS} jogadores.",
            )
        if not all(state.lobby_seat(p.player_id).ready for p in players):
            raise fail(ErrorCode.NOT_ALL_READY, "Nem todos estão prontos.")
        self._setup(d)

    # -- setup (atomic) ---------------------------------------------------------
    def _setup(self, d: Decision) -> None:
        state, rng = d.state, d.rng
        seats = [p.player_id for p in state.players()]
        envelope = (rng.choice(SUSPECT_IDS), rng.choice(WEAPON_IDS), rng.choice(ROOM_IDS))
        deck = [c for c in (*SUSPECT_IDS, *WEAPON_IDS, *ROOM_IDS) if c not in envelope]
        assert len(deck) == DEALT_CARDS
        rng.shuffle(deck)

        first = rng.randrange(len(seats))
        order = tuple(seats[first:] + seats[:first])
        per_player = DEALT_CARDS // len(order)
        hands = {p: tuple(deck[i * per_player : (i + 1) * per_player]) for i, p in enumerate(order)}
        public = tuple(deck[per_player * len(order) :])

        pawns = {s.id: BOARD.start_tile(s.start) for s in SUSPECTS}
        weapon_rooms = rng.sample(ROOM_IDS, len(WEAPON_IDS))
        weapons = {w: room_pos(r) for w, r in zip(WEAPON_IDS, weapon_rooms, strict=True)}

        d.emit(
            ev.MatchStarted(
                turn_order=order,
                public_cards=public,
                pawns=pawns,
                weapons=weapons,
                hand_sizes={p: len(h) for p, h in hands.items()},
            ),
            ev.EnvelopeSealed(suspect_id=envelope[0], weapon_id=envelope[1], room_id=envelope[2]),
        )
        for player_id in order:
            d.emit(ev.HandDealt(player_id=player_id, cards=hands[player_id]))
        dealer.offer_all(d, order)
        self._turns.start_first_turn(d, order[0])
