import os
from pathlib import Path


CACHE_PATH = Path(__file__).parent / 'cache'
# COVER_PATH = Path(__file__).parent / 'covers'


def remove_cache():
    cache_files = os.walk(CACHE_PATH)
    for root, _, files in cache_files:
        for file in files:
            os.remove(os.path.join(root, file))
    print("Cache cleared")
