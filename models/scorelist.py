from pydantic import BaseModel
from decimal import Decimal
from typing import Literal

from . import util
from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive import data_models as va_data_models
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.api_definition_interface import APIDefinitionInterface
from .song_db import DMSongDB, DMSongDBMatches


class DMSongSimple(BaseModel):
    songid: int
    pattern: str
    score: Decimal | None
    max_combo: bool
    dlc_code: str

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
    def __make_from_va_response(cls, is_sc: bool,
                                measure_in_sc_floor: bool,
                                distinguish_nonsc_diff: bool,
                                level: int,
                                all_patterns: DMSongDBMatches | None,
                                va_response: va_data_models.VAResponse) -> "DMScorelist":
        floors: list[DMScorelistFloor] = []
        for pattern in va_response.records:
            if measure_in_sc_floor:
                floor_constant = pattern.floorName if pattern.floorName is not None else Decimal(0)
                floor_diff = "SC"
            else:
                floor_constant = Decimal(pattern.level)
                floor_diff = pattern.pattern

            if not is_sc:
                # drop decimal place
                floor_constant = Decimal(int(floor_constant))

            if not distinguish_nonsc_diff and floor_diff != "SC":
                floor_diff = ""

            dm_song_simple = DMSongSimple(
                songid=pattern.title,
                pattern=pattern.pattern,
                score=pattern.score,
                max_combo=pattern.maxCombo,
                dlc_code=pattern.dlcCode
            )
            for _floor in floors:
                if _floor.floor_constant == floor_constant and _floor.floor_diff == floor_diff:
                    _floor.songs.append(dm_song_simple)
                    break
            else:
                new_floor = DMScorelistFloor(
                    floor_constant=floor_constant,
                    floor_diff=floor_diff,
                    songs=[dm_song_simple]
                )
                floors.append(new_floor)

            if all_patterns is not None:
                all_patterns.pop((pattern.title, pattern.pattern))

        if all_patterns is not None:
            for (song_id, diff), (floor_constant, dlc_code) in all_patterns.items():
                if measure_in_sc_floor:
                    floor_diff = "SC"
                else:
                    floor_diff = diff

                if not distinguish_nonsc_diff and floor_diff != "SC":
                    floor_diff = ""

                dm_song_simple = DMSongSimple(
                    songid=song_id,
                    pattern=diff,
                    score=None,
                    max_combo=False,
                    dlc_code=dlc_code
                )
                for _floor in floors:
                    if _floor.floor_constant == floor_constant and _floor.floor_diff == floor_diff:
                        _floor.songs.append(dm_song_simple)
                        break
                else:
                    new_floor = DMScorelistFloor(
                        floor_constant=floor_constant,
                        # pyrefly: ignore [bad-argument-type]
                        floor_diff=floor_diff, # type: ignore
                        songs=[dm_song_simple]
                    )
                    floors.append(new_floor)

        obj = cls(
            username=va_response.nickname,
            api=VAAPIDefinition(),
            bmode=va_response.button,
            is_sc=is_sc,
            level=level,
            floors=floors
        )
        obj.organize()
        return obj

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

        filtered_resp = va_data_models.VAResponse(
            nickname=va_resp.nickname,
            button=va_resp.button,
            records=[record for record in va_resp.records if record.score is not None and record.score == Decimal("100.00")]
        )
        return cls.__make_from_va_response(False, False, False, 0, None, filtered_resp)
