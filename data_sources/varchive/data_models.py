from pydantic import BaseModel, RootModel, Field
from typing import Literal
from decimal import Decimal


class VADLC(BaseModel):
    dlcCode: str
    dlcName: str
    # ymdt: str

class VADLCList(RootModel[list[VADLC]]):
    pass

class VARecord(BaseModel):
    title: int
    name: str
    dlcCode: str
    pattern: Literal["NM", "HD", "MX", "SC"]
    level: int
    floorName: Decimal | None
    score: Decimal
    maxCombo: bool
    djpower: Decimal
    # rating: Decimal
    # updatedAt: str(date-like object) | None

class VAResponse(BaseModel):
    # success: bool
    nickname: str
    button: int
    # count: int
    records: list[VARecord]

class VADJClass(BaseModel):
    djPowerSum: Decimal
    djPowerConversion: Decimal
    maxDjPower: Decimal

class VASongDBDiff(BaseModel):
    level: int
    floorName: Decimal | None = None
    # rating: int

class VASongDBBMode(BaseModel):
    NM: VASongDBDiff | None = None
    HD: VASongDBDiff | None = None
    MX: VASongDBDiff | None = None
    SC: VASongDBDiff | None = None

class VASongDBPatterns(BaseModel):
    BMode_4: VASongDBBMode = Field(alias="4B")
    BMode_5: VASongDBBMode = Field(alias="5B")
    BMode_6: VASongDBBMode = Field(alias="6B")
    BMode_8: VASongDBBMode = Field(alias="8B")

class VASongDBEntry(BaseModel):
    songid: int = Field(alias="title")
    title: str = Field(alias="name")
    dlc_code: str = Field(alias="dlcCode")
    is_new: bool = Field(alias="newTab")
    patterns: VASongDBPatterns

class VASongDB(RootModel[list[VASongDBEntry]]):
    pass
