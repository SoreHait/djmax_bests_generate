from PIL import Image
from typing import Any

from . import models, generators


async def generate_bests_xh(credential: Any, bmode: int) -> Image.Image:
    bests_data = await models.DMBests.player_bests_from_xh(credential, bmode)
    return await generators.generate_bests(bests_data)


async def generate_bests_theoretical_xh(bmode: int) -> Image.Image:
    bests_data = await models.DMBests.theoretical_bests_from_xh(bmode)
    return await generators.generate_bests(bests_data, is_max=True)


async def generate_scorelist_xh(credential: Any, bmode: int, is_sc: bool, level: int) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_xh_by_level(credential, bmode, is_sc, level)
    return await generators.generate_scorelist_by_level(scorelist_data)


async def generate_scorelist_new_xh(credential: Any, bmode: int, diff: str) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_xh_by_new(credential, bmode, diff)
    return await generators.generate_scorelist_by_pack(scorelist_data, "NEW")


async def generate_scorelist_pack_xh(credential: Any, bmode: int, diff: str, pack: str) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_xh_by_pack(credential, bmode, diff, pack)
    return await generators.generate_scorelist_by_pack(scorelist_data, pack)


async def generate_scorelist_pp_xh(credential: Any, bmode: int) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_xh_by_pp(credential, bmode)
    return await generators.generate_scorelist_by_pp(scorelist_data)
