import httpx
from pathlib import Path
from functools import partial
from typing import Any


CACHE_ROOT = Path(__file__).parents[1] / 'cache'
COVER_ROOT = Path(__file__).parents[1] / 'covers'

def check_and_create_dirs(*dirs):
    for dir in dirs:
        if not dir.exists():
            dir.mkdir(parents=True, exist_ok=True)

check_and_create_dirs(CACHE_ROOT, COVER_ROOT)


HEADERS_TEMPLATE = {
    "User-Agent": "gh:SoreHait/djmax_bests_generate"
}
client = httpx.AsyncClient()
RETRIES = 3

async def request_with_retry_async(
        method: str, url: str, *,
        data: dict | None = None,
        json: Any = None,
        extra_headers: dict | None = None
) -> httpx.Response:
    global client, RETRIES, HEADERS_TEMPLATE

    headers = HEADERS_TEMPLATE.copy()
    if extra_headers:
        headers.update(extra_headers)

    for _ in range(RETRIES):
        try:
            return await client.request(method, url, data=data, json=json, headers=headers)
        except httpx.TimeoutException:
            continue
    raise httpx.TimeoutException(f"Failed to fetch {url} after {RETRIES} retries")

get_with_retry_async = partial(request_with_retry_async, "GET")
post_with_retry_async = partial(request_with_retry_async, "POST")
