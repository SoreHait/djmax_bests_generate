from pydantic import BaseModel
from decimal import Decimal
from typing import TypeAlias, Literal

from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive import data_models as va_data_models
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.xh import api_handler as xh_api_handler
from ..data_sources.xh.api_definition import XHAPIDefinition

from ..data_sources.api_definition_interface import APIDefinitionInterface


# (songid, diff) -> (level, dlc_code), for song filtering
DMSongDBMatches: TypeAlias = dict[
    tuple[int, Literal["NM", "HD", "MX", "SC"]],
    tuple[Decimal, str]
]


class DMSongDBDiff(BaseModel):
    level: int
    constant: Decimal | None

    @classmethod
    def from_va(cls, va_diff: va_data_models.VASongDBDiff | None) -> "DMSongDBDiff | None":
        if va_diff is None:
            return None

        return cls(
            level=va_diff.level,
            constant=va_diff.floorName
        )

class DMSongDBBMode(BaseModel):
    NM: DMSongDBDiff | None
    HD: DMSongDBDiff | None
    MX: DMSongDBDiff | None
    SC: DMSongDBDiff | None

    @classmethod
    def get_empty(cls) -> "DMSongDBBMode":
        return cls(NM=None, HD=None, MX=None, SC=None)

    @classmethod
    def from_va(cls, va_bmode: va_data_models.VASongDBBMode) -> "DMSongDBBMode":
        return cls(
            NM=DMSongDBDiff.from_va(va_bmode.NM),
            HD=DMSongDBDiff.from_va(va_bmode.HD),
            MX=DMSongDBDiff.from_va(va_bmode.MX),
            SC=DMSongDBDiff.from_va(va_bmode.SC)
        )

class DMSongDBPatterns(BaseModel):
    BMode_4: DMSongDBBMode
    BMode_5: DMSongDBBMode
    BMode_6: DMSongDBBMode
    BMode_8: DMSongDBBMode

    @classmethod
    def get_empty(cls) -> "DMSongDBPatterns":
        return cls(
            BMode_4=DMSongDBBMode.get_empty(),
            BMode_5=DMSongDBBMode.get_empty(),
            BMode_6=DMSongDBBMode.get_empty(),
            BMode_8=DMSongDBBMode.get_empty()
        )

    @classmethod
    def from_va(cls, va_patterns: va_data_models.VASongDBPatterns) -> "DMSongDBPatterns":
        return cls(
            BMode_4=DMSongDBBMode.from_va(va_patterns.BMode_4),
            BMode_5=DMSongDBBMode.from_va(va_patterns.BMode_5),
            BMode_6=DMSongDBBMode.from_va(va_patterns.BMode_6),
            BMode_8=DMSongDBBMode.from_va(va_patterns.BMode_8)
        )

class DMSongDBEntry(BaseModel):
    songid: int
    title: str
    dlc_code: str
    is_new: bool
    patterns: DMSongDBPatterns

class DMSongDB(BaseModel):
    api: APIDefinitionInterface
    root: list[DMSongDBEntry]

    def get_level(self, songid: int, bmode: int, diff: str) -> int:
        for entry in self.root:
            if entry.songid == songid:
                bmode_field = f"BMode_{bmode}"
                bmode_data: DMSongDBBMode = getattr(entry.patterns, bmode_field)
                diff_data: DMSongDBDiff = getattr(bmode_data, diff)
                return diff_data.level
        raise ValueError(f"Song ID {songid} with BMode {bmode} and diff {diff} not found in DB.")

    def get_title(self, songid: int) -> str:
        for entry in self.root:
            if entry.songid == songid:
                return entry.title
        raise ValueError(f"Song ID {songid} not found in DB.")

    def get_songs_by_level(self, bmode: int, level: int, is_sc: bool) -> DMSongDBMatches:
        matching_songs = {}
        for entry in self.root:
            bmode_field = f"BMode_{bmode}"
            bmode_data: DMSongDBBMode = getattr(entry.patterns, bmode_field)
            if is_sc:
                diff_data = bmode_data.SC
                if diff_data is not None and diff_data.level == level:
                    matching_songs[entry.songid, "SC"] = (diff_data.constant if diff_data.constant is not None else Decimal(0),
                                                          entry.dlc_code)
            else:
                for diff in ["NM", "HD", "MX"]:
                    diff_data: DMSongDBDiff | None = getattr(bmode_data, diff)
                    if diff_data is not None and diff_data.level == level:
                        matching_songs[entry.songid, diff] = (Decimal(int(diff_data.constant)) if diff_data.constant is not None else Decimal(0),
                                                              entry.dlc_code)
        return matching_songs

    def get_new_songs(self, bmode: int, diff: str) -> DMSongDBMatches:
        new_songs = {}
        for entry in self.root:
            if not entry.is_new:
                continue
            bmode_field = f"BMode_{bmode}"
            bmode_data: DMSongDBBMode = getattr(entry.patterns, bmode_field)
            diff_data: DMSongDBDiff | None = getattr(bmode_data, diff)
            if diff_data is not None:
                new_songs[entry.songid, diff] = (Decimal(diff_data.level), entry.dlc_code)
        return new_songs

    def get_songs_by_pack(self, bmode: int, diff: str, pack: str) -> DMSongDBMatches:
        matching_songs = {}
        for entry in self.root:
            if entry.dlc_code != pack:
                continue
            bmode_field = f"BMode_{bmode}"
            bmode_data: DMSongDBBMode = getattr(entry.patterns, bmode_field)
            diff_data: DMSongDBDiff | None = getattr(bmode_data, diff)
            if diff_data is not None:
                matching_songs[entry.songid, diff] = (Decimal(diff_data.level), entry.dlc_code)
        return matching_songs


    @classmethod
    async def from_va(cls) -> "DMSongDB":
        obj = cls(root=[], api=VAAPIDefinition())

        va_song_db = await va_api_handler.fetch_song_db()
        for entry in va_song_db.root:
            dm_entry = DMSongDBEntry(
                songid=entry.songid,
                title=entry.title,
                dlc_code=entry.dlc_code,
                is_new=entry.is_new,
                patterns=DMSongDBPatterns.from_va(entry.patterns)
            )
            obj.root.append(dm_entry)
        return obj

    @classmethod
    async def from_xh(cls) -> "DMSongDB":
        xh_catalog = await xh_api_handler.fetch_catalog()

        song_db = cls(root=[], api=XHAPIDefinition())
        for item in xh_catalog.items:
            entry = DMSongDBEntry(
                songid=item.song_no,
                title=item.name,
                dlc_code=item.sanitized_pack_id,
                is_new=item.is_new_song,
                patterns=DMSongDBPatterns.get_empty()
            )
            for chart in item.charts:
                db_bmode: DMSongDBBMode = getattr(entry.patterns, f"BMode_{chart.keys}")
                db_diff = DMSongDBDiff(level=chart.level, constant=chart.fit_constant)
                setattr(db_bmode, chart.difficulty, db_diff)
            song_db.root.append(entry)
        return song_db
