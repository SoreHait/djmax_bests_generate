from PIL import Image
from ... import models
from .components import assemble_background, assemble_song_cards
import asyncio


async def generate_bests(data: models.DMBests, is_max: bool = False) -> Image.Image:
    basic_start = (100, 691)
    new_start = (100, 3405)

    bg = await asyncio.to_thread(assemble_background, data, is_max)
    basic_section = await assemble_song_cards(data.basic, "basic", data.api)
    new_section = await assemble_song_cards(data.new, "new", data.api)
    if basic_section is not None:
        bg.alpha_composite(basic_section, basic_start)
    if new_section is not None:
        bg.alpha_composite(new_section, new_start)

    return bg
