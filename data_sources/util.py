import httpx

from pathlib import Path


CACHE_ROOT = Path(__file__).parents[2] / 'cache'
COVER_ROOT = Path(__file__).parents[2] / 'covers'

def check_and_create_dirs(*dirs):
    for dir in dirs:
        if not dir.exists():
            dir.mkdir(parents=True, exist_ok=True)

check_and_create_dirs(CACHE_ROOT, COVER_ROOT)


HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "sh-util-bot/gh:SoreHait/djmax_bests_generate"
}
client = httpx.AsyncClient(headers=HEADERS)
RETRIES = 3

async def get_with_retry_async(url) -> httpx.Response:
    global client, RETRIES

    for _ in range(RETRIES):
        try:
            return await client.get(url)
        except httpx.TimeoutException:
            continue
    raise httpx.TimeoutException(f"Failed to fetch {url} after {RETRIES} retries")

def get_with_retry(url) -> httpx.Response:
    global RETRIES, HEADERS

    for _ in range(RETRIES):
        try:
            return httpx.get(url, headers=HEADERS)
        except httpx.TimeoutException:
            continue
    raise httpx.TimeoutException(f"Failed to fetch {url} after {RETRIES} retries")
