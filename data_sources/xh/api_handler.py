from PIL import Image
from decimal import Decimal
from typing import Any

from ..api_handler_interface import APIHandlerInterface


class XHAPIHandler(APIHandlerInterface):
    @staticmethod
    async def get_cover(song_id: int) -> Image.Image:
        pass

    @staticmethod
    def get_convert_constant(bmode: int, *, with_credential: Any) -> tuple[Decimal, Decimal]:
        pass
