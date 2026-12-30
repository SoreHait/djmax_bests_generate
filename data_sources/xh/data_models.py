from pydantic import BaseModel, Field
from decimal import Decimal
from typing import Literal


class XHCatalogItemChart(BaseModel):
    keys: int
    difficulty: str
    level: int
    fit_constant: Decimal | None

class XHCatalogItem(BaseModel):
    name: str
    # composer: str
    pack_id: str
    cover: str
    song_no: int
    is_new_song: bool
    charts: list[XHCatalogItemChart]

    @property
    def sanitized_pack_id(self) -> str:
        return self.pack_id.removeprefix("djmax-pack-")

class XHCatalog(BaseModel):
    items: list[XHCatalogItem]

    def __add__(self, other: "XHCatalog") -> "XHCatalog":
        return XHCatalog(items=self.items + other.items)

    def get_song_by_id(self, song_id: int) -> XHCatalogItem | None:
        for item in self.items:
            if item.song_no == song_id:
                return item
        return None


class XHDJClass(BaseModel):
    score: Decimal
    maximum: Decimal

class XHRecord(BaseModel):
    song_no: int
    name: str
    difficulty: Literal["NM", "HD", "MX", "SC"]
    level: int
    accuracy: int
    max_combo: bool
    djpower: Decimal
    floor_name: Decimal | None
    pack_id: str
    new_group: bool

    @property
    def sanitized_pack_id(self) -> str:
        return self.pack_id.removeprefix("djmax-pack-")

class XHBests(BaseModel):
    keys: int
    djpower_sum: Decimal
    dj_class: XHDJClass
    basic_records: list[XHRecord]
    new_records: list[XHRecord]


class XHSnapshot(BaseModel):
    version: str | None
    next_cursor: str | None
    items: list[XHRecord]

    def __add__(self, other: "XHSnapshot") -> "XHSnapshot":
        return XHSnapshot(
            version=self.version or other.version,
            next_cursor=other.next_cursor,
            items=self.items + other.items
        )


class XHPackItem(BaseModel):
    pack_id: str = Field(alias="id")
    name: str

    @property
    def sanitized_pack_id(self) -> str:
        return self.pack_id.removeprefix("djmax-pack-")

class XHPacks(BaseModel):
    items: list[XHPackItem]

    def get_name_by_id(self, pack_id: str) -> str | None:
        for item in self.items:
            if item.sanitized_pack_id == pack_id:
                return item.name
        return None


class XHMe(BaseModel):
    nickname: str
