from PIL import Image

from . import models, generators


async def generate_bests_va(username: str, bmode: int) -> Image.Image:
    bests_data = await models.DMBests.player_bests_from_va(username, bmode)
    return await generators.generate_bests(bests_data)


async def generate_bests_theoretical_va(bmode: int) -> Image.Image:
    bests_data = await models.DMBests.theoretical_bests_from_va(bmode)
    return await generators.generate_bests(bests_data, is_max=True)


async def generate_scorelist_va(username: str, bmode: int, is_sc: bool, level: int) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_va_by_level(username, bmode, is_sc, level)
    return await generators.generate_scorelist_by_level(scorelist_data)


async def generate_scorelist_new_va(username: str, bmode: int, diff: str) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_va_by_new(username, bmode, diff)
    return await generators.generate_scorelist_by_pack(scorelist_data, "NEW")


async def generate_scorelist_pack_va(username: str, bmode: int, diff: str, pack: str) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_va_by_pack(username, bmode, diff, pack)
    return await generators.generate_scorelist_by_pack(scorelist_data, pack)


async def generate_scorelist_pp_va(username: str, bmode: int) -> Image.Image:
    scorelist_data = await models.DMScorelist.from_va_by_pp(username, bmode)
    return await generators.generate_scorelist_by_pp(scorelist_data)
