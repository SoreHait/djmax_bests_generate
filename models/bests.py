from pydantic import BaseModel
from decimal import Decimal
from typing import Any

from . import util
from .song_db import DMSongDB
from ..data_sources.varchive.data_models import VAResponse
from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.api_definition_interface import APIDefinitionInterface


class DMSong(BaseModel):
    songid: int
    title: str
    pattern: str # MX/SC...
    level: int
    score: Decimal
    max_combo: bool
    djpower: Decimal
    dlc_code: str

class DMBests(BaseModel):
    username: str
    api: APIDefinitionInterface
    carried_credential: Any
    bmode: int
    basic: list[DMSong]
    new: list[DMSong]

    @property
    def basic_len(self) -> int:
        return len(self.basic)

    @property
    def new_len(self) -> int:
        return len(self.new)

    @property
    def basic_min_djpower(self) -> Decimal:
        if not self.basic or self.basic_len < 70:
            return Decimal(0)
        return min(self.basic, key=lambda song: song.djpower).djpower

    @property
    def basic_max_djpower(self) -> Decimal:
        if not self.basic:
            return Decimal(0)
        return max(self.basic, key=lambda song: song.djpower).djpower

    @property
    def new_min_djpower(self) -> Decimal:
        if not self.new or self.new_len < 30:
            return Decimal(0)
        return min(self.new, key=lambda song: song.djpower).djpower

    @property
    def new_max_djpower(self) -> Decimal:
        if not self.new:
            return Decimal(0)
        return max(self.new, key=lambda song: song.djpower).djpower

    @property
    def total_basic_djpower_raw(self) -> Decimal:
        retval = sum(song.djpower for song in self.basic)
        return retval if retval != 0 else Decimal(0)

    @property
    def total_new_djpower_raw(self) -> Decimal:
        retval = sum(song.djpower for song in self.new)
        return retval if retval != 0 else Decimal(0)

    @property
    def __convert_constant(self) -> Decimal:
        convert_constant, _ = self.api.handler.get_convert_constant(self.bmode, with_credential=self.carried_credential)
        return convert_constant

    @property
    def total_basic_djpower(self) -> Decimal:
        return util.cut_digits(self.total_basic_djpower_raw * self.__convert_constant, 4)

    @property
    def total_new_djpower(self) -> Decimal:
        return util.cut_digits(self.total_new_djpower_raw * self.__convert_constant, 4)

    @property
    def total_djpower_raw(self) -> Decimal:
        return self.total_basic_djpower_raw + self.total_new_djpower_raw

    @property
    def total_djpower(self) -> Decimal:
        ret_val = util.cut_digits(self.total_djpower_raw * self.__convert_constant, 4)
        if ret_val > Decimal("10000.0000"):
            return Decimal("10000.0000")
        return ret_val


    def __add__(self, other: "DMBests") -> "DMBests":
        if self.api != other.api:
            raise ValueError("Cannot combine DMBests from different APIs.")
        if self.carried_credential != other.carried_credential:
            raise ValueError("Cannot combine DMBests with different credentials, this might cause unexpected behavior.")
        combined_basic = self.basic + other.basic
        combined_new = self.new + other.new
        return DMBests(
            username=self.username,
            api=self.api,
            carried_credential=self.carried_credential,
            bmode=self.bmode,
            basic=combined_basic,
            new=combined_new
        )

    def organize(self):
        self.basic.sort(key=lambda song: song.djpower, reverse=True)
        self.new.sort(key=lambda song: song.djpower, reverse=True)
        if self.basic_len > 70:
            self.basic = self.basic[:70]
        if self.new_len > 30:
            self.new = self.new[:30]


    @classmethod
    def __make_from_va_response(cls, va_resp_basic: VAResponse, va_resp_new: VAResponse) -> "DMBests":
        basic_songs = []
        new_songs = []

        def __make_list(va_response: VAResponse, is_new: bool):
            for record in va_response.records:
                if (record.score is None) or (record.maxCombo is None) or (record.score < Decimal("90.00")):
                    continue
                dm_song = DMSong(
                    songid=record.title,
                    title=record.name,
                    pattern=record.pattern,
                    level=record.level,
                    score=record.score,
                    max_combo=record.maxCombo,
                    djpower=record.djpower,
                    dlc_code=record.dlcCode
                )
                if is_new:
                    new_songs.append(dm_song)
                else:
                    basic_songs.append(dm_song)

        __make_list(va_resp_basic, False)
        __make_list(va_resp_new, True)

        obj = cls(
            username=va_resp_basic.nickname,
            api=VAAPIDefinition(),
            carried_credential=None,
            bmode=va_resp_basic.button,
            basic=basic_songs,
            new=new_songs
        )
        obj.organize()
        return obj

    @classmethod
    async def player_bests_from_va(cls, username: str, bmode: int) -> "DMBests":
        va_resp_basic, va_resp_new = await va_api_handler.fetch_bests(username, bmode)
        return cls.__make_from_va_response(va_resp_basic, va_resp_new)


    @classmethod
    def __make_theoretical_bests(cls, bmode: int, song_db: DMSongDB, api: APIDefinitionInterface, *, credential: Any) -> "DMBests":
        basic_songs = []
        new_songs = []

        for entry in song_db.root:
            entry_info = entry.patterns.__getattribute__(f"BMode_{bmode}").SC
            if entry_info is None:
                continue
            coeff = util.diff_coeff(entry_info.level, True)
            theoretical_power = util.djpower_pp(coeff)
            dm_song = DMSong(
                songid=entry.songid,
                title=entry.title,
                pattern="SC",
                level=entry_info.level,
                score=Decimal("100.00"),
                max_combo=True,
                djpower=theoretical_power,
                dlc_code=entry.dlc_code
            )
            if entry.is_new:
                new_songs.append(dm_song)
            else:
                basic_songs.append(dm_song)

        obj = cls(
            username="Max DJPower",
            api=api,
            carried_credential=credential,
            bmode=bmode,
            basic=basic_songs,
            new=new_songs
        )
        obj.organize()
        return obj

    @classmethod
    async def theoretical_bests_from_va(cls, bmode: int) -> "DMBests":
        song_db = await DMSongDB.from_va()
        return cls.__make_theoretical_bests(bmode, song_db, VAAPIDefinition(), credential=None)
