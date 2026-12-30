from pydantic import BaseModel
from decimal import Decimal
from typing import Literal, NamedTuple, Any

from . import util
from .song_db import DMSongDB, DMSongDBMatches

from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive import data_models as va_data_models
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.xh import api_handler as xh_api_handler
from ..data_sources.xh import data_models as xh_data_models
from ..data_sources.xh.api_definition import XHAPIDefinition

from ..data_sources.api_definition_interface import APIDefinitionInterface


class DMSongSimple(BaseModel):
    songid: int
    pattern: Literal["NM", "HD", "MX", "SC"]
    score: Decimal | None
    max_combo: bool
    dlc_code: str

class _PlayedRecord(NamedTuple):
    song: DMSongSimple
    level: int
    floor_name: Decimal | None

class DMScorelistFloor(BaseModel):
    floor_constant: Decimal
    floor_diff: Literal["NM", "HD", "MX", "SC", ""]
    songs: list[DMSongSimple]

    # These two fields are calculated after initialization,
    # so they are optional and default to None
    floor_avg_score: Decimal | None = None
    floor_accumulated_avg_score: Decimal | None = None

    def calculate_avg_score(self) -> None:
        score_sum = Decimal(0)
        count = 0
        for entry in self.songs:
            if entry.score is not None and entry.score > Decimal(0):
                score_sum += entry.score
                count += 1
        if count == 0:
            self.floor_avg_score = Decimal(0)
        else:
            self.floor_avg_score = util.cut_digits(score_sum / count, 2)

class DMScorelist(BaseModel):
    username: str
    api: APIDefinitionInterface
    bmode: int
    is_sc: bool
    level: int
    floors: list[DMScorelistFloor]

    @property
    def avg_score(self) -> Decimal:
        if not self.floors:
            return Decimal(0)
        score_sum = Decimal(0)
        count = 0
        for floor in self.floors:
            for entry in floor.songs:
                if entry.score is not None and entry.score > Decimal(0):
                    score_sum += entry.score
                    count += 1
        if count == 0:
            return Decimal(0)
        return util.cut_digits(score_sum / count, 2)

    @property
    def completion_rate(self) -> Decimal:
        if not self.floors:
            return Decimal(0)
        score_sum = Decimal(0)
        count = 0
        for floor in self.floors:
            for entry in floor.songs:
                score_sum += entry.score if entry.score is not None else Decimal(0)
                count += 1
        if count == 0:
            return Decimal(0)
        return util.cut_digits(score_sum / count, 2)

    @property
    def count_patterns(self) -> dict[str, int]:
        pattern_count: dict[str, int] = {}
        for floor in self.floors:
            for entry in floor.songs:
                if entry.pattern in pattern_count:
                    pattern_count[entry.pattern] += 1
                else:
                    pattern_count[entry.pattern] = 1
        return pattern_count

    @property
    def count_99_97(self) -> tuple[int, int]:
        count_99 = 0
        count_97 = 0
        for floor in self.floors:
            for entry in floor.songs:
                if entry.score is None:
                    continue
                if entry.score >= Decimal("99.00"):
                    count_99 += 1
                elif entry.score >= Decimal("97.00"):
                    count_97 += 1
        return count_99, count_97

    @property
    def count_mc_pp(self) -> tuple[int, int]:
        count_mc = 0
        count_pp = 0
        for floor in self.floors:
            for entry in floor.songs:
                if entry.max_combo is None or entry.score is None:
                    continue
                if entry.score == Decimal("100.00"):
                    count_pp += 1
                elif entry.max_combo:
                    count_mc += 1
        return count_mc, count_pp

    @property
    def first_sc_level(self) -> Decimal:
        for floor in self.floors:
            if floor.floor_diff == "SC":
                return floor.floor_constant
        return Decimal(0)

    @property
    def first_nonsc_level(self) -> Decimal:
        for floor in self.floors:
            if floor.floor_diff != "SC":
                return floor.floor_constant
        return Decimal(0)

    @property
    def count_sc_nonsc(self) -> tuple[int, int]:
        count_sc = 0
        count_nonsc = 0
        for floor in self.floors:
            if floor.floor_diff == "SC":
                count_sc += len(floor.songs)
            else:
                count_nonsc += len(floor.songs)
        return count_sc, count_nonsc


    def calculate_avg_score_by_floor(self) -> None:
        accumulated_score_sum = Decimal(0)
        accumulated_count = 0
        for floor in self.floors[::-1]: # reverse order to calculate accumulated average score
            floor.calculate_avg_score() # calculate average score for this floor
            for entry in floor.songs:
                if entry.score is not None and entry.score > Decimal(0):
                    accumulated_score_sum += entry.score
                    accumulated_count += 1
            if accumulated_count == 0:
                floor.floor_accumulated_avg_score = Decimal(0)
            else:
                floor.floor_accumulated_avg_score = util.cut_digits(accumulated_score_sum / accumulated_count, 2)

    def organize(self):
        def __sort_floor(f: DMScorelistFloor) -> tuple[int, Decimal]:
            diff_index = {"": -1, "NM": 0, "HD": 1, "MX": 2, "SC": 3}[f.floor_diff]
            return diff_index, f.floor_constant
        self.floors.sort(key=__sort_floor, reverse=True)
        for floor in self.floors:
            floor.songs.sort(key=lambda entry: entry.score if entry.score is not None else Decimal(0), reverse=True)


    @classmethod
    def __make(
        cls, username: str, api: APIDefinitionInterface, bmode: int,
        is_sc: bool, measure_in_sc_floor: bool,
        distinguish_nonsc_diff: bool, level: int,
        all_patterns: DMSongDBMatches | None,
        records: list[_PlayedRecord]
    ) -> "DMScorelist":
        # (floor_constant, floor_diff) -> songs
        grouped: dict[
            tuple[Decimal, Literal["NM", "HD", "MX", "SC", ""]],
            list[DMSongSimple]
        ] = {}

        def add(song: DMSongSimple, floor_constant: Decimal) -> None:
            floor_diff = "SC" if measure_in_sc_floor else song.pattern
            if not distinguish_nonsc_diff and floor_diff != "SC":
                floor_diff = ""
            grouped.setdefault((floor_constant, floor_diff), []).append(song)

        for record in records:
            if measure_in_sc_floor:
                floor_constant = record.floor_name if record.floor_name is not None else Decimal(0)
            else:
                floor_constant = Decimal(record.level)

            if not is_sc:
                # drop decimal place
                floor_constant = Decimal(int(floor_constant))

            add(record.song, floor_constant)

            if all_patterns is not None:
                all_patterns.pop((record.song.songid, record.song.pattern))

        if all_patterns is not None:
            for (song_id, diff), (floor_constant, dlc_code) in all_patterns.items():
                dm_song_simple = DMSongSimple(
                    songid=song_id,
                    pattern=diff,
                    score=None,
                    max_combo=False,
                    dlc_code=dlc_code
                )
                add(dm_song_simple, floor_constant)

        obj = cls(
            username=username,
            api=api,
            bmode=bmode,
            is_sc=is_sc,
            level=level,
            floors=[
                DMScorelistFloor(floor_constant=floor_constant, floor_diff=floor_diff, songs=songs)
                for (floor_constant, floor_diff), songs in grouped.items()
            ]
        )
        obj.organize()
        return obj


    @classmethod
    def __make_from_va_response(
        cls, is_sc: bool, measure_in_sc_floor: bool,
        distinguish_nonsc_diff: bool, level: int,
        all_patterns: DMSongDBMatches | None,
        va_response: va_data_models.VAResponse
    ) -> "DMScorelist":
        records = [
            _PlayedRecord(
                song=DMSongSimple(
                    songid=record.title,
                    pattern=record.pattern,
                    score=record.score,
                    max_combo=record.maxCombo,
                    dlc_code=record.dlcCode
                ),
                level=record.level,
                floor_name=record.floorName
            )
            for record in va_response.records
        ]
        return cls.__make(
            va_response.nickname, VAAPIDefinition(), va_response.button,
            is_sc, measure_in_sc_floor, distinguish_nonsc_diff, level,
            all_patterns, records
        )

    @classmethod
    async def from_va_by_level(cls, username: str, bmode: int, is_sc: bool, level: int) -> "DMScorelist":
        va_resp = await va_api_handler.fetch_scorelist(username, bmode, is_sc, level)
        song_db = await DMSongDB.from_va()

        all_patterns = song_db.get_songs_by_level(va_resp.button, level, is_sc)
        obj = cls.__make_from_va_response(is_sc, True, False, level, all_patterns, va_resp)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_va_by_new(cls, username: str, bmode: int, diff: str) -> "DMScorelist":
        va_resp = await va_api_handler.fetch_scorelist_new(username, bmode, diff)
        song_db = await DMSongDB.from_va()

        all_patterns = song_db.get_new_songs(va_resp.button, diff)
        obj = cls.__make_from_va_response(diff == "SC", False, True, 0, all_patterns, va_resp)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_va_by_pack(cls, username: str, bmode: int, diff: str, pack: str) -> "DMScorelist":
        va_resp = await va_api_handler.fetch_scorelist_pack(username, bmode, diff, pack)
        song_db = await DMSongDB.from_va()

        all_patterns = song_db.get_songs_by_pack(va_resp.button, diff, pack)
        obj = cls.__make_from_va_response(diff == "SC", False, True, 0, all_patterns, va_resp)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_va_by_pp(cls, username: str, bmode: int) -> "DMScorelist":
        va_resp = await va_api_handler.fetch_scorelist_pp(username, bmode)

        return cls.__make_from_va_response(False, False, False, 0, None, va_resp)


    @classmethod
    def __make_from_xh_snapshot(
        cls, is_sc: bool, measure_in_sc_floor: bool,
        distinguish_nonsc_diff: bool, level: int,
        all_patterns: DMSongDBMatches | None,
        xh_me: xh_data_models.XHMe,
        xh_snapshot: xh_data_models.XHSnapshot,
        bmode: int
    ) -> "DMScorelist":
        records = [
            _PlayedRecord(
                song=DMSongSimple(
                    songid=record.song_no,
                    pattern=record.difficulty,
                    score=Decimal(record.accuracy) / 100,
                    max_combo=record.max_combo,
                    dlc_code=record.sanitized_pack_id
                ),
                level=record.level,
                floor_name=record.floor_name
            )
            for record in xh_snapshot.items
        ]
        return cls.__make(
            xh_me.nickname, XHAPIDefinition(), bmode,
            is_sc, measure_in_sc_floor, distinguish_nonsc_diff, level,
            all_patterns, records
        )

    @classmethod
    async def from_xh_by_level(cls, credential: Any, bmode: int, is_sc: bool, level: int) -> "DMScorelist":
        xh_me, xh_snapshot = await xh_api_handler.fetch_scorelist(credential, bmode, is_sc, level)
        song_db = await DMSongDB.from_xh()

        all_patterns = song_db.get_songs_by_level(bmode, level, is_sc)
        obj = cls.__make_from_xh_snapshot(is_sc, True, False, level, all_patterns, xh_me, xh_snapshot, bmode)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_xh_by_new(cls, credential: Any, bmode: int, diff: str) -> "DMScorelist":
        xh_me, xh_snapshot = await xh_api_handler.fetch_scorelist_new(credential, bmode, diff)
        song_db = await DMSongDB.from_xh()

        all_patterns = song_db.get_new_songs(bmode, diff)
        obj = cls.__make_from_xh_snapshot(diff == "SC", False, True, 0, all_patterns, xh_me, xh_snapshot, bmode)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_xh_by_pack(cls, credential: Any, bmode: int, diff: str, pack: str) -> "DMScorelist":
        xh_me, xh_snapshot = await xh_api_handler.fetch_scorelist_pack(credential, bmode, diff, pack)
        song_db = await DMSongDB.from_xh()

        all_patterns = song_db.get_songs_by_pack(bmode, diff, pack)
        obj = cls.__make_from_xh_snapshot(diff == "SC", False, True, 0, all_patterns, xh_me, xh_snapshot, bmode)
        obj.calculate_avg_score_by_floor()
        return obj

    @classmethod
    async def from_xh_by_pp(cls, credential: Any, bmode: int) -> "DMScorelist":
        xh_me, xh_snapshot = await xh_api_handler.fetch_scorelist_pp(credential, bmode)

        return cls.__make_from_xh_snapshot(False, False, False, 0, None, xh_me, xh_snapshot, bmode)
