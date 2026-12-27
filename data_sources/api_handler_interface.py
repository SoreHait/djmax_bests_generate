from abc import ABC, abstractmethod
from PIL import Image
from decimal import Decimal
from typing import Any


class APIHandlerInterface(ABC):
    @staticmethod
    @abstractmethod
    async def get_cover(song_id: int) -> Image.Image:
        pass

    @staticmethod
    @abstractmethod
    async def get_convert_constant(bmode: int, *, with_credential: Any) -> tuple[Decimal, Decimal]:
        pass
