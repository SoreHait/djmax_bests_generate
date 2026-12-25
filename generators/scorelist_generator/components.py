import os, asyncio
from PIL import Image, ImageDraw, ImageFont

from . import constants as component_constants
from .. import constants
from ... import models
from ...models.data_sources.api_definition_interface import APIDefinitionInterface


def __generate_single_song_sync(draw_pattern_text: bool, song: models.DMSongSimple, cover: Image.Image) -> Image.Image:
    with Image.open(os.path.join(component_constants.ASSET_PATH, "card.png")) as overlay:
        bg = Image.new("RGBA", overlay.size)
        with cover.resize((160, 160)) as _cover:
            bg.paste(_cover)
        bg.alpha_composite(overlay)

    draw = ImageDraw.Draw(bg)
    font_bd = ImageFont.truetype(os.path.join(component_constants.FONT_PATH, "Respect_bd.ttf"), 26)
    draw.text((8, 152), song.dlc_code, font=font_bd, fill=constants.DLC_COLOR.get(song.dlc_code, 'white'), anchor="ls")
    if draw_pattern_text:
        draw.text((152, 152), song.pattern, font=font_bd, fill=constants.DIFF_COLOR[song.pattern], anchor="rs")

    font_bd = font_bd.font_variant(size=30)
    draw.text(
        (80, 178),
        f"{song.score:.2f}%" if song.score is not None else "N/P",
        font=font_bd,
        fill='white' if song.score is not None else 'gray',
        anchor="mm"
    )

    return bg


async def generate_single_song(draw_pattern_text: bool, song: models.DMSongSimple, api: APIDefinitionInterface) -> Image.Image:
    with await api.handler.get_cover(song.songid) as cover:
        img = await asyncio.to_thread(__generate_single_song_sync, draw_pattern_text, song, cover)
    return img


def assemble_background(data: models.DMScorelist) -> Image.Image:
    # Layout calculations
    height = component_constants.T_SPACE + component_constants.B_SPACE
    for floor in data.floors:
        floor_height = (len(floor.songs) - 1) // component_constants.LAYOUT_WIDTH + 1
        height += component_constants.GROUP_SEP_HEIGHT + component_constants.CARD_GAP + floor_height * (component_constants.CARD_SIZE[1] + component_constants.CARD_GAP)

    bg = Image.new("RGBA", (2200, height))

    pasted_height = 0
    with Image.open(os.path.join(component_constants.ASSET_PATH, "header.png")) as header:
        bg.paste(header, (0, pasted_height))
        pasted_height += header.height
    with Image.open(os.path.join(component_constants.ASSET_PATH, "loop.png")) as loop:
        while pasted_height < height:
            bg.paste(loop, (0, pasted_height))
            pasted_height += loop.height

    with Image.open(os.path.join(component_constants.ASSET_PATH, "footer.png")) as footer:
        bg.alpha_composite(footer, (0, height - footer.height))

    draw = ImageDraw.Draw(bg)
    font_lt = ImageFont.truetype(os.path.join(component_constants.FONT_PATH, "Respect_lt.ttf"), 43)
    draw.text((226, height - 43), data.api.readable_name, font=font_lt, fill='white', anchor="ls")

    return bg
