from abc import ABC, abstractmethod
from PIL import Image


class APIHandlerInterface(ABC):
    @staticmethod
    @abstractmethod
    async def get_cover(song_id: int) -> Image.Image:
        pass
