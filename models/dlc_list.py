from pydantic import BaseModel

from ..data_sources.varchive import data_models as va_data_models
from ..data_sources.varchive import api_handler as va_api_handler
from ..data_sources.varchive.api_definition import VAAPIDefinition

from ..data_sources.xh import data_models as xh_data_models
from ..data_sources.xh import api_handler as xh_api_handler
from ..data_sources.xh.api_definition import XHAPIDefinition

from ..data_sources.api_definition_interface import APIDefinitionInterface


class DMDLC(BaseModel):
    dlc_code: str
    dlc_name: str

    @classmethod
    def from_va(cls, va_dlc: va_data_models.VADLC) -> "DMDLC":
        return cls(dlc_code=va_dlc.dlcCode, dlc_name=va_dlc.dlcName)

    @classmethod
    def from_xh(cls, xh_pack: xh_data_models.XHPackItem) -> "DMDLC":
        return cls(dlc_code=xh_pack.sanitized_pack_id, dlc_name=xh_pack.name)


class DMDLCList(BaseModel):
    api: APIDefinitionInterface
    root: list[DMDLC]

    @classmethod
    async def from_va(cls) -> "DMDLCList":
        obj = cls(root=[], api=VAAPIDefinition())

        va_dlc_list = await va_api_handler.fetch_dlc_list()
        for va_dlc in va_dlc_list.root:
            obj.root.append(DMDLC.from_va(va_dlc))
        return obj

    @classmethod
    async def from_xh(cls) -> "DMDLCList":
        obj = cls(root=[], api=XHAPIDefinition())

        xh_pack_list = await xh_api_handler.fetch_pack_list()
        for xh_pack in xh_pack_list.items:
            obj.root.append(DMDLC.from_xh(xh_pack))
        return obj
