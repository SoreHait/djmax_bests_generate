from abc import ABC, abstractmethod
from PIL import Image
from decimal import Decimal


class APIHandlerInterface(ABC):
    @staticmethod
    @abstractmethod
    async def get_cover(song_id: int) -> Image.Image:
        pass

    @staticmethod
    @abstractmethod
    def get_convert_constant(bmode: int) -> tuple[Decimal, Decimal]:
        pass
