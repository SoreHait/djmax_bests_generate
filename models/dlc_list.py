from pydantic import BaseModel

from ..data_sources.varchive import data_models as va_data_models
from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive.api_definition import VAAPIDefinition
from ..data_sources.api_definition_interface import APIDefinitionInterface


class DMDLC(BaseModel):
    dlc_code: str
    dlc_name: str

    @classmethod
    def from_va(cls, va_dlc: va_data_models.VADLC) -> "DMDLC":
        return cls(dlc_code=va_dlc.dlcCode, dlc_name=va_dlc.dlcName)

class DMDLCList(BaseModel):
    api: APIDefinitionInterface
    root: list[DMDLC]

    @classmethod
    async def from_va(cls) -> "DMDLCList":
        obj = cls(root=[], api=VAAPIDefinition())

        va_dlc_list = await va_api_handler.fetch_dlc_list()
        for va_dlc in va_dlc_list.root:
            dm_dlc = DMDLC.from_va(va_dlc)
            obj.root.append(dm_dlc)
        return obj
