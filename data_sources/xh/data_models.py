from pydantic import BaseModel, Field
from decimal import Decimal
from typing import Literal


class XHCatalogItemChart(BaseModel):
    keys: int
    difficulty: str
    level: int
    fit_constant: Decimal

class XHCatalogItem(BaseModel):
    name: str
    composer: str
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
    floor_name: Decimal
    pack_id: str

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
    version: str
    next_cursor: str | None
    items: list[XHRecord]


class XHPackItem(BaseModel):
    pack_id: str = Field(alias="id")
    name: str

    @property
    def sanitized_pack_id(self) -> str:
        return self.pack_id.removeprefix("djmax-pack-")
