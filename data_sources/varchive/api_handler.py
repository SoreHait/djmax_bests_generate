import logging, urllib.parse
from PIL import Image
from decimal import Decimal

from ..util import (
    COVER_ROOT,
    CACHE_ROOT,
    check_and_create_dirs,
    get_with_retry_async
)
from ..api_handler_interface import APIHandlerInterface

from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    from . import data_models

logger = logging.getLogger(__name__)

COVER_PATH = COVER_ROOT / "varchive"
CACHE_PATH = CACHE_ROOT / "varchive"
check_and_create_dirs(COVER_PATH, CACHE_PATH)
EXTRA_HEADERS = {"Content-Type": "application/json"}


async def get_cover(songid: int) -> Image.Image:
    img_path = COVER_PATH / f'{songid}.jpg'
    if img_path.exists():
        return Image.open(img_path)

    url = f"https://v-archive.net/s3/images/jackets/{songid}.jpg"
    logger.info(f'Fetching cover {songid}')
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    if response.status_code == 200:
        with open(img_path, 'wb') as f:
            f.write(response.content)
        return Image.open(img_path)
    else:
        logger.warning(f'Failed to get cover {songid}')
        return Image.new('RGB', (80, 80), color='black')

async def get_convert_constant(bmode: int) -> tuple[Decimal, Decimal]:
    maxpower_file = CACHE_PATH / f'maxpower_{bmode}.txt'
    if maxpower_file.exists():
        with open(maxpower_file, 'r') as f:
            maxpower = Decimal(f.read().strip())
            return Decimal("10000.0000") / maxpower, maxpower

    logger.info(f'maxpower cache for {bmode}b invalidated, fetching new one')
    url = f"https://v-archive.net/api/v2/archive/DEV/djClass/{bmode}"
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    data = response.json()
    with open(maxpower_file, 'w') as f:
        f.write(str(data["maxDjPower"]))
    maxpower = Decimal(str(data["maxDjPower"]))
    return Decimal("10000.0000") / maxpower, maxpower

async def fetch_song_db() -> "data_models.VASongDB":
    from .data_models import VASongDB
    db_path = CACHE_PATH / 'songs.json'
    if db_path.exists():
        with open(db_path, 'r', encoding='utf-8') as f:
            return VASongDB.model_validate_json(f.read())

    logger.info("songdb cache invalidated, fetching new one")
    url = "https://v-archive.net/db/v2/songs.json"
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    with open(db_path, 'w', encoding='utf-8') as f:
        f.write(response.text)
    return VASongDB.model_validate_json(response.text)

async def fetch_dlc_list() -> "data_models.VADLCList":
    from .data_models import VADLCList
    dlc_path = CACHE_PATH / 'dlcs.json'
    if dlc_path.exists():
        with open(dlc_path, 'r', encoding='utf-8') as f:
            return VADLCList.model_validate_json(f.read())

    logger.info("dlc list cache invalidated, fetching new one")
    url = "https://v-archive.net/db/dlcs.json"
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    with open(dlc_path, 'w', encoding='utf-8') as f:
        f.write(response.text)
    return VADLCList.model_validate_json(response.text)


def __build_req_url(username: str, bmode: int, **kwargs) -> str:
    query = urllib.parse.urlencode(kwargs)
    return f"https://v-archive.net/api/v2/archive/{username}/button/{bmode}?{query}"

async def fetch_bests(username: str, bmode: int) -> tuple["data_models.VAResponse", "data_models.VAResponse"]:
    from .data_models import VAResponse
    logger.info(f'Fetching bests for {username} - {bmode}b')
    url_basic = __build_req_url(
        username,
        bmode,
        newTab = "false",
        sort = "djpower",
        order = "desc",
        limit = "70"
    )
    url_new = __build_req_url(
        username,
        bmode,
        newTab = "true",
        sort = "djpower",
        order = "desc",
        limit = "30"
    )
    response_basic = await get_with_retry_async(url_basic, extra_headers=EXTRA_HEADERS)
    response_basic.raise_for_status()
    response_new = await get_with_retry_async(url_new, extra_headers=EXTRA_HEADERS)
    response_new.raise_for_status()

    va_resp_basic = VAResponse.model_validate_json(response_basic.text)
    va_resp_new = VAResponse.model_validate_json(response_new.text)
    return va_resp_basic, va_resp_new

async def fetch_scorelist(username: str, bmode: int, is_sc: bool, level: int) -> "data_models.VAResponse":
    from .data_models import VAResponse
    logger.info(f'Fetching scorelist for {username} - {bmode}b - {"SC" if is_sc else "^SC"} - level {level}')
    url = __build_req_url(
        username,
        bmode,
        pattern = "SC" if is_sc else "NM,HD,MX",
        levelMin = level,
        levelMax = level
    )
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    va_resp = VAResponse.model_validate_json(response.text)
    return va_resp

async def fetch_scorelist_new(username: str, bmode: int, diff: str) -> "data_models.VAResponse":
    from .data_models import VAResponse
    logger.info(f'Fetching scorelist for {username} - {bmode}b - NEW - {diff}')
    url = __build_req_url(
        username,
        bmode,
        pattern = diff,
        newTab = "true"
    )
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    va_resp = VAResponse.model_validate_json(response.text)
    return va_resp

async def fetch_scorelist_pack(username: str, bmode: int, diff: str, pack: str) -> "data_models.VAResponse":
    from .data_models import VAResponse
    logger.info(f'Fetching scorelist for {username} - {bmode}b - {pack} - {diff}')
    url = __build_req_url(
        username,
        bmode,
        pattern = diff,
        dlc = pack
    )
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    va_resp = VAResponse.model_validate_json(response.text)
    return va_resp

async def fetch_scorelist_pp(username: str, bmode: int) -> "data_models.VAResponse":
    from .data_models import VAResponse
    logger.info(f'Fetching PP scorelist for {username} - {bmode}b')
    url = __build_req_url(
        username,
        bmode,
        sort = "score",
        order = "desc"
    )
    response = await get_with_retry_async(url, extra_headers=EXTRA_HEADERS)
    response.raise_for_status()
    va_resp = VAResponse.model_validate_json(response.text)
    return va_resp


class VAAPIHandler(APIHandlerInterface):
    @staticmethod
    async def get_cover(song_id: int) -> Image.Image:
        return await get_cover(song_id)

    @staticmethod
    async def get_convert_constant(bmode: int, *, with_credential: Any) -> tuple[Decimal, Decimal]:
        return await get_convert_constant(bmode)
