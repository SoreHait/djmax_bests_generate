# DJMAX Score Image Generator

This library uses the following data sources.
- [V-ARCHIVE](https://v-archive.net/)
- [鳕烩查分器](https://djmax.xh0721.cn/)

## Setup

- Python 3.10+
- Dependencies: `pip install httpx pydantic pillow` (pydantic v2)
- Copy `data_sources/xh/config_example.py` to `data_sources/xh/config.py`, and fill in the client ID and secret of your 鳕烩查分器 OAuth application.
    - **NOTE:** `config.py` must exist even if you only use V-ARCHIVE, otherwise importing the library will fail. The values can be left empty in that case.

## Usage

Use the whole folder as a package. All generators are async and return a `PIL.Image.Image`.

```python
import asyncio
import djmax_bests_generate as djmax

async def main():
    image = await djmax.generate_bests_va("username", 4)
    image.save("bests.png")

asyncio.run(main())
```

Every generator has two versions, one for each data source. They only differ in the suffix and the first parameter, which identifies the player:

| Data source | Suffix | First parameter |
| --- | --- | --- |
| V-ARCHIVE | `_va` | `username`: the user's V-ARCHIVE account username. |
| 鳕烩查分器 | `_xh` | `credential`: the `access_token` authorized by the player through OAuth. |

The first parameter is written as `player` below.

Common parameters:
- `bmode`: button mode, can be one of 4, 5, 6, 8.
- `diff`: difficulty, can be one of NM, HD, MX, SC.

### Top 100 Generators

- `generate_bests_va(player, bmode)` / `generate_bests_xh(player, bmode)`
    - Generate the user's top 100 chart.

- `generate_bests_theoretical_va(bmode)` / `generate_bests_theoretical_xh(bmode)`
    - Generate the theoretical (max djpower) top 100 chart of the current version.

### Scorelist Generators

- `generate_scorelist_va(player, bmode, is_sc, level)` / `generate_scorelist_xh(player, bmode, is_sc, level)`
    - Generate the user's score overview of a certain level.
    - `is_sc`: (boolean) indicate whether the `level` is in SC levels.
    - `level`: the level to generate, 1-15.

- `generate_scorelist_new_va(player, bmode, diff)` / `generate_scorelist_new_xh(player, bmode, diff)`
    - Generate the user's score overview of new songs in current version.

- `generate_scorelist_pack_va(player, bmode, diff, pack)` / `generate_scorelist_pack_xh(player, bmode, diff, pack)`
    - Generate the user's score overview of songs in a certain pack.
    - `pack`: the `dlc_code` of the pack to generate.
    - **NOTE:** You should validate the `pack` param before passing it in, see [DLC List](#dlc-list).

- `generate_scorelist_pp_va(player, bmode)` / `generate_scorelist_pp_xh(player, bmode)`
    - Generate the user's perfect-played score overview.

### DLC List

`await DMDLCList.from_va()` / `await DMDLCList.from_xh()` retrieves the full dlc list of the data source. Each item in its `root` has a `dlc_code` and a `dlc_name`.

## Utilities

- `remove_cache()`: delete all files under the `cache` folder (song database and dlc list). Covers are kept.
- `scripts/prefetch_covers.py`: clear the cache, then download all missing covers from both data sources. Run it from outside the library folder:

    ```sh
    python -m djmax_bests_generate.scripts.prefetch_covers
    ```

## Troubleshooting

- `KeyError` when generating scorelists / missing new songs or packs / anything outdated
    - The cache never expires on its own. Call `remove_cache()`, or delete all files under the `cache` folder.
- `ModuleNotFoundError: No module named '...data_sources.xh.config'`
    - Create `data_sources/xh/config.py`, see [Setup](#setup).
