from pydantic import BaseModel
from decimal import Decimal
from typing import Any

from . import util
from .song_db import DMSongDB

from ..data_sources.varchive.data_models import VAResponse, VADJClass
from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.xh.data_models import XHMe, XHBests, XHRecord
from ..data_sources.xh import api_handler as xh_api_handler
from ..data_sources.xh.api_definition import XHAPIDefinition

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
    bmode: int
    provided_total_djpower_raw: Decimal | None = None
    provided_maxpower: Decimal | None = None
    allowed_calculate_maxpower: bool = False
    total_djpower: Decimal
    basic: list[DMSong]
    new: list[DMSong]

    @property
    def total_basic_djpower_raw(self) -> Decimal:
        retval = sum(song.djpower for song in self.basic)
        return retval if retval != 0 else Decimal(0)

    @property
    def total_new_djpower_raw(self) -> Decimal:
        retval = sum(song.djpower for song in self.new)
        return retval if retval != 0 else Decimal(0)

    @property
    def total_djpower_raw(self) -> Decimal:
        if self.provided_total_djpower_raw is not None:
            return self.provided_total_djpower_raw
        return self.total_basic_djpower_raw + self.total_new_djpower_raw

    @property
    def maxpower(self) -> Decimal:
        if self.provided_maxpower is not None:
            return self.provided_maxpower
        if self.allowed_calculate_maxpower:
            return self.total_djpower_raw
        raise ValueError("Maxpower is not provided and calculation is not allowed")

    @property
    def convert_constant(self) -> Decimal:
        return  Decimal("10000.0000") / self.maxpower

    @property
    def total_basic_djpower(self) -> Decimal:
        return util.cut_digits(self.total_basic_djpower_raw * self.convert_constant, 4)

    @property
    def total_new_djpower(self) -> Decimal:
        return util.cut_digits(self.total_new_djpower_raw * self.convert_constant, 4)


    def organize(self):
        self.basic.sort(key=lambda song: song.djpower, reverse=True)
        self.new.sort(key=lambda song: song.djpower, reverse=True)
        if len(self.basic) > 70:
            self.basic = self.basic[:70]
        if len(self.new) > 30:
            self.new = self.new[:30]


    @classmethod
    def __make_from_va_response(cls, va_resp_basic: VAResponse, va_resp_new: VAResponse, va_dj_class: VADJClass) -> "DMBests":
        def __make_list(va_response: VAResponse) -> list[DMSong]:
            songs = []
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
                songs.append(dm_song)
            return songs

        basic_songs = __make_list(va_resp_basic)
        new_songs = __make_list(va_resp_new)

        obj = cls(
            username=va_resp_basic.nickname,
            api=VAAPIDefinition(),
            bmode=va_resp_basic.button,
            provided_total_djpower_raw=va_dj_class.djPowerSum,
            provided_maxpower=va_dj_class.maxDjPower,
            total_djpower=va_dj_class.djPowerConversion,
            basic=basic_songs,
            new=new_songs
        )
        obj.organize()
        return obj

    @classmethod
    async def player_bests_from_va(cls, username: str, bmode: int) -> "DMBests":
        va_resp_basic, va_resp_new = await va_api_handler.fetch_bests(username, bmode)
        va_dj_class = await va_api_handler.fetch_dj_class(username, bmode)
        return cls.__make_from_va_response(va_resp_basic, va_resp_new, va_dj_class)


    @classmethod
    async def __make_from_xh_bests(cls, xh_me: XHMe, xh_bests: XHBests) -> "DMBests":
        def __make_list(xh_records: list[XHRecord]) -> list[DMSong]:
            songs = []
            for record in xh_records:
                dm_song = DMSong(
                    songid=record.song_no,
                    title=record.name,
                    pattern=record.difficulty,
                    level=record.level,
                    score=Decimal(record.accuracy) / 100,
                    max_combo=record.max_combo,
                    djpower=record.djpower,
                    dlc_code=record.sanitized_pack_id
                )
                songs.append(dm_song)
            return songs

        basic_songs = __make_list(xh_bests.basic_records)
        new_songs = __make_list(xh_bests.new_records)

        obj = cls(
            username=xh_me.nickname,
            api=XHAPIDefinition(),
            bmode=xh_bests.keys,
            provided_total_djpower_raw=xh_bests.djpower_sum,
            provided_maxpower=xh_bests.dj_class.maximum,
            total_djpower=xh_bests.dj_class.score,
            basic=basic_songs,
            new=new_songs
        )
        obj.organize()
        return obj

    @classmethod
    async def player_bests_from_xh(cls, credential: Any, bmode: int) -> "DMBests":
        xh_me, xh_bests = await xh_api_handler.fetch_bests(credential, bmode)
        return await cls.__make_from_xh_bests(xh_me, xh_bests)


    @classmethod
    def __make_theoretical_bests(cls, bmode: int, song_db: DMSongDB, api: APIDefinitionInterface) -> "DMBests":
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
            bmode=bmode,
            allowed_calculate_maxpower=True,
            total_djpower=Decimal("10000.0000"),
            basic=basic_songs,
            new=new_songs
        )
        obj.organize()
        return obj

    @classmethod
    async def theoretical_bests_from_va(cls, bmode: int) -> "DMBests":
        song_db = await DMSongDB.from_va()
        api = VAAPIDefinition()
        return cls.__make_theoretical_bests(bmode, song_db, api)

    @classmethod
    async def theoretical_bests_from_xh(cls, bmode: int) -> "DMBests":
        song_db = await DMSongDB.from_xh()
        api = XHAPIDefinition()
        return cls.__make_theoretical_bests(bmode, song_db, api)
