"""
Fetch covers for songs that don't have them.
run the script: python -m djmax_bests_generate.scripts.prefetch_covers
from outside the djmax_bests_generate folder.
"""


import asyncio, logging, os
from pathlib import Path

from ..data_sources.api_handler_interface import APIHandlerInterface


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sem = asyncio.Semaphore(15)

async def worker(songid, api_handler: type[APIHandlerInterface]):
    async with sem:
        await api_handler.get_cover(songid)


from ..data_sources.varchive.api_definition import VAAPIDefinition
from ..data_sources.xh.api_definition import XHAPIDefinition
from ..models.song_db import DMSongDB
from ..cache_manage import remove_cache

apis = [
    (VAAPIDefinition(), DMSongDB.from_va),
    (XHAPIDefinition(), DMSongDB.from_xh)
]

async def main():
    remove_cache()

    for api_def, song_db_fetcher in apis:
        db = await song_db_fetcher()
        cover_path = Path(__file__).parents[1] / "covers" / api_def.identifier
        exist_covers = {Path(file).stem for file in os.listdir(cover_path)}
        inexist_covers = []
        for song in db.root:
            if str(song.songid) not in exist_covers:
                inexist_covers.append(song.songid)

        logger.info(f'{len(inexist_covers)} covers to fetch')
        await asyncio.gather(*[worker(songid, api_def.handler) for songid in inexist_covers])

asyncio.run(main())
