import logging, urllib.parse
from PIL import Image

from ..util import (
    COVER_ROOT,
    CACHE_ROOT,
    check_and_create_dirs,
    post_with_retry_async,
    get_with_retry_async
)
from ..api_handler_interface import APIHandlerInterface
from .config import XH_CLIENT_ID, XH_CLIENT_SECRET

from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    from . import data_models

logger = logging.getLogger(__name__)
XH_API_BASE = "https://djmax.xh0721.cn"

COVER_PATH = COVER_ROOT / "xh"
CACHE_PATH = CACHE_ROOT / "xh"
check_and_create_dirs(COVER_PATH, CACHE_PATH)


async def get_client_credentials() -> str:
    url = f"{XH_API_BASE}/oauth/token"
    form = {
        "grant_type": "client_credentials",
        "client_id": XH_CLIENT_ID,
        "client_secret": XH_CLIENT_SECRET,
        "scope": "catalog:read"
    }
    resp = await post_with_retry_async(url, data=form)
    resp.raise_for_status()
    token = resp.json()["access_token"]
    return token


async def fetch_catalog() -> "data_models.XHCatalog":
    from .data_models import XHCatalog
    catalog_path = CACHE_PATH / 'catalog.json'
    if catalog_path.exists():
        with open(catalog_path, 'r', encoding='utf-8') as f:
            return XHCatalog.model_validate_json(f.read())

    logger.info('xh catalog cache invalidated, fetching new one')
    endpoint = "https://djmax.xh0721.cn/v1/catalog"
    token = await get_client_credentials()
    headers = {"Authorization": f"Bearer {token}"}

    page = 1
    catalog = XHCatalog(items=[])
    while True:
        params = {"page": page}
        url = f"{endpoint}?{urllib.parse.urlencode(params)}"
        resp = await get_with_retry_async(url, extra_headers=headers)
        resp.raise_for_status()
        page_catalog = XHCatalog.model_validate_json(resp.text)
        if not page_catalog.items:
            break
        catalog += page_catalog
        page += 1

    with open(catalog_path, 'w', encoding='utf-8') as f:
        f.write(catalog.model_dump_json())

    return catalog


async def get_cover(song_id: int) -> Image.Image:
    img_path = COVER_PATH / f'{song_id}.webp'
    if img_path.exists():
        return Image.open(img_path)

    catalog = await fetch_catalog()
    song = catalog.get_song_by_id(song_id)
    if not song:
        logger.warning(f'Song {song_id} not found in catalog')
        return Image.new('RGB', (80, 80), color='black')

    cover_url = song.cover
    logger.info(f'Fetching cover {song_id}')
    response = await get_with_retry_async(cover_url)

    if response.status_code == 200:
        with open(img_path, 'wb') as f:
            f.write(response.content)
        return Image.open(img_path)
    else:
        logger.warning(f'Failed to get cover {song_id}')
        return Image.new('RGB', (80, 80), color='black')


async def fetch_pack_list() -> "data_models.XHPacks":
    from .data_models import XHPacks
    pack_path = CACHE_PATH / 'packs.json'
    if pack_path.exists():
        with open(pack_path, 'r', encoding='utf-8') as f:
            return XHPacks.model_validate_json(f.read())

    logger.info("pack list cache invalidated, fetching new one")
    url = f"{XH_API_BASE}/v1/packs"
    token = await get_client_credentials()
    headers = {"Authorization": f"Bearer {token}"}
    response = await get_with_retry_async(url, extra_headers=headers)
    response.raise_for_status()
    with open(pack_path, 'w', encoding='utf-8') as f:
        f.write(response.text)
    return XHPacks.model_validate_json(response.text)


async def fetch_me(credential: Any) -> "data_models.XHMe":
    assert credential is not None, "Credential is required to fetch user info from xh"

    from .data_models import XHMe
    endpoint = f"{XH_API_BASE}/v1/me"
    headers = {"Authorization": f"Bearer {credential}"}
    response = await get_with_retry_async(endpoint, extra_headers=headers)
    response.raise_for_status()
    return XHMe.model_validate_json(response.text)


async def fetch_bests(credential: Any, bmode: int) -> tuple["data_models.XHMe", "data_models.XHBests"]:
    assert credential is not None, "Credential is required to fetch bests from xh"

    from .data_models import XHBests
    me = await fetch_me(credential)
    logger.info(f'Fetching bests for {me.nickname} - {bmode}b')
    endpoint = f"{XH_API_BASE}/v1/me/scores/djmax/power"
    params = {"keys": bmode}
    headers = {"Authorization": f"Bearer {credential}"}
    url = f"{endpoint}?{urllib.parse.urlencode(params)}"
    response = await get_with_retry_async(url, extra_headers=headers)
    response.raise_for_status()
    bests = XHBests.model_validate_json(response.text)
    return me, bests


async def __query_snapshot(credential: Any, params: dict) -> "data_models.XHSnapshot":
    # credential should be validated not None before calling this function
    from .data_models import XHSnapshot
    endpoint = f"{XH_API_BASE}/v1/me/scores/djmax/snapshot"
    headers = {"Authorization": f"Bearer {credential}"}

    snapshot = XHSnapshot(version=None, next_cursor=None, items=[])
    while True:
        if snapshot.next_cursor:
            params["cursor"] = snapshot.next_cursor
        else:
            params.pop("cursor", None)
        if snapshot.version:
            params["version"] = snapshot.version
        else:
            params.pop("version", None)
        url = f"{endpoint}?{urllib.parse.urlencode(params)}"
        response = await get_with_retry_async(url, extra_headers=headers)
        response.raise_for_status()
        page_snapshot = XHSnapshot.model_validate_json(response.text)
        snapshot += page_snapshot
        if not page_snapshot.next_cursor:
            break

    return snapshot

async def fetch_scorelist(credential: Any, bmode: int, is_sc: bool, level: int) -> tuple["data_models.XHMe", "data_models.XHSnapshot"]:
    assert credential is not None, "Credential is required to fetch scorelist from xh"

    params: dict = {
        "keys": bmode,
        "level": level,
    }
    if is_sc:
        query_diffs = ["SC"]
    else:
        query_diffs = ["NM", "HD", "MX"]

    me = await fetch_me(credential)
    logger.info(f'Fetching scorelist for {me.nickname} - {bmode}b - {"SC" if is_sc else "^SC"} - level {level}')

    from .data_models import XHSnapshot
    snapshot = XHSnapshot(version=None, next_cursor=None, items=[])
    for diff in query_diffs:
        params["difficulty"] = diff
        snapshot += await __query_snapshot(credential, params)

    return me, snapshot

async def fetch_scorelist_new(credential: Any, bmode: int, diff: str) -> tuple["data_models.XHMe", "data_models.XHSnapshot"]:
    assert credential is not None, "Credential is required to fetch scorelist from xh"

    params: dict = {
        "keys": bmode,
        "difficulty": diff
    }

    me = await fetch_me(credential)
    logger.info(f'Fetching scorelist for {me.nickname} - {bmode}b - NEW - {diff}')
    snapshot = await __query_snapshot(credential, params)
    snapshot.items = [item for item in snapshot.items if item.new_group]

    return me, snapshot

async def fetch_scorelist_pack(credential: Any, bmode: int, diff: str, pack: str) -> tuple["data_models.XHMe", "data_models.XHSnapshot"]:
    assert credential is not None, "Credential is required to fetch scorelist from xh"

    pack_list = await fetch_pack_list()
    pack_name = pack_list.get_name_by_id(pack)
    if not pack_name:
        raise ValueError(f"Pack {pack} not found in pack list")

    params: dict = {
        "keys": bmode,
        "difficulty": diff,
        "pack": pack_name
    }

    me = await fetch_me(credential)
    logger.info(f'Fetching scorelist for {me.nickname} - {bmode}b - {pack} - {diff}')
    snapshot = await __query_snapshot(credential, params)
    return me, snapshot

async def fetch_scorelist_pp(credential: Any, bmode: int) -> tuple["data_models.XHMe", "data_models.XHSnapshot"]:
    assert credential is not None, "Credential is required to fetch scorelist from xh"

    params: dict = {
        "keys": bmode,
        "status": "pp"
    }

    me = await fetch_me(credential)
    logger.info(f'Fetching PP scorelist for {me.nickname} - {bmode}b')
    snapshot = await __query_snapshot(credential, params)
    return me, snapshot


class XHAPIHandler(APIHandlerInterface):
    @staticmethod
    async def get_cover(song_id: int) -> Image.Image:
        return await get_cover(song_id)
