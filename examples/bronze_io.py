"""Resolve bronze Parquet paths for supported layouts:

1. **Warehouse** — ``BRONZE_DATA_ROOT`` is the parent of table folders (``ticks_bronze/``, …).

2. **Hackaton single demo** — ``.../<demo-uuid>`` with ``bronze/``, or ``.../<demo-uuid>/bronze``.

3. **Hackaton prep root** — ``BRONZE_DATA_ROOT`` is the parent of many ``<demo-uuid>/`` folders
   (each with ``bronze/``). Pass ``demo_id=<folder name>`` (same UUID as in ``demo_id`` column).

Set ``BRONZE_DATA_ROOT`` **without** embedding the demo UUID when using a prep root; choose the
demo in the notebook via ``demo_id``.
"""

from __future__ import annotations

import os
from pathlib import Path

import polars as pl

# Logical table name -> glob under the resolved bronze directory (hackaton flat export).
TABLE_GLOB: dict[str, str] = {
    "ticks_bronze": "*_ticks.parquet",
    "projectiles_bronze": "*_projectiles.parquet",
    "bomb_begindefuse_bronze": "*_event_bomb_begindefuse.parquet",
    "bomb_beginplant_bronze": "*_event_bomb_beginplant.parquet",
    "bomb_defused_bronze": "*_event_bomb_defused.parquet",
    "bomb_exploded_bronze": "*_event_bomb_exploded.parquet",
    "bomb_planted_bronze": "*_event_bomb_planted.parquet",
    "decoy_detonate_bronze": "*_event_decoy_detonate.parquet",
    "decoy_started_bronze": "*_event_decoy_started.parquet",
    "flashbang_detonate_bronze": "*_event_flashbang_detonate.parquet",
    "hegrenade_detonate_bronze": "*_event_hegrenade_detonate.parquet",
    "inferno_expire_bronze": "*_event_inferno_expire.parquet",
    "inferno_startburn_bronze": "*_event_inferno_startburn.parquet",
    "player_death_bronze": "*_event_player_death.parquet",
    "player_disconnect_bronze": "*_event_player_disconnect.parquet",
    "player_hurt_bronze": "*_event_player_hurt.parquet",
    "round_end_bronze": "*_event_round_end.parquet",
    "round_freeze_end_bronze": "*_event_round_freeze_end.parquet",
    "round_officially_ended_bronze": "*_event_round_officially_ended.parquet",
    "round_start_bronze": "*_event_round_start.parquet",
    "smokegrenade_detonate_bronze": "*_event_smokegrenade_detonate.parquet",
    "smokegrenade_expired_bronze": "*_event_smokegrenade_expired.parquet",
    "weapon_fire_bronze": "*_event_weapon_fire.parquet",
}


def _is_hackaton_prep_root(p: Path) -> bool:
    """True if ``p`` looks like the parent of per-demo folders ``<id>/bronze/``."""
    if (
        not p.is_dir()
        or (p / "ticks_bronze").is_dir()
        or (p / "bronze").is_dir()
    ):
        return False
    if list(p.glob("*_ticks.parquet")):
        return False
    subs = [c for c in p.iterdir() if c.is_dir() and not c.name.startswith(".")]
    return any((c / "bronze").is_dir() for c in subs)


def list_prep_demo_folder_ids(prep_root: Path) -> list[str]:
    """List ``<demo-uuid>`` folder names under a hackaton prep root (each with ``bronze/``)."""
    if not _is_hackaton_prep_root(prep_root):
        return []
    return sorted(
        c.name
        for c in prep_root.iterdir()
        if c.is_dir() and not c.name.startswith(".") and (c / "bronze").is_dir()
    )


def resolve_bronze_directory(demo_id: str | None = None) -> Path:
    raw = os.environ.get("BRONZE_DATA_ROOT")
    if not raw:
        raise RuntimeError(
            "Set BRONZE_DATA_ROOT. Examples:\n"
            "  Warehouse: parent of ticks_bronze/, …\n"
            "  Prep root: parent of <demo-uuid>/bronze/ (set demo_id in the notebook)\n"
            "  Single demo: folder containing bronze/ or path to bronze/"
        )
    p = Path(raw).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"BRONZE_DATA_ROOT does not exist: {p}")

    if (p / "ticks_bronze").is_dir():
        return p

    if (p / "bronze").is_dir():
        return p / "bronze"

    if p.name == "bronze":
        return p

    if list(p.glob("*_ticks.parquet")):
        return p

    if _is_hackaton_prep_root(p):
        if not demo_id:
            ids = list_prep_demo_folder_ids(p)
            preview = (
                f" Examples: {ids[:5]}…"
                if len(ids) > 5
                else f" Examples: {ids}"
            )
            raise RuntimeError(
                "BRONZE_DATA_ROOT is a hackaton prep root (parent of <demo-uuid>/bronze/). "
                "Set DEMO_ID in the notebook to a folder UUID, then call "
                f"resolve_bronze_directory(demo_id=DEMO_ID).{preview if ids else ''}"
            )
        b = p / demo_id / "bronze"
        if not b.is_dir():
            raise FileNotFoundError(
                f"Expected bronze data at {b}. Check DEMO_ID matches a folder under {p}."
            )
        return b

    raise FileNotFoundError(
        f"Unrecognized bronze layout under {p}.\n"
        "Expected one of:\n"
        "  • Directory containing ticks_bronze/ (warehouse layout), or\n"
        "  • Demo folder with bronze/ subfolder, or\n"
        "  • A bronze/ folder with *_ticks.parquet files, or\n"
        "  • Hackaton prep root + resolve_bronze_directory(demo_id=...)."
    )


def _is_warehouse_layout(bronze_dir: Path) -> bool:
    return (bronze_dir / "ticks_bronze").is_dir()


def scan_bronze_table(bronze_dir: Path, table_name: str) -> pl.LazyFrame:
    if _is_warehouse_layout(bronze_dir):
        root = bronze_dir / table_name
        if not root.is_dir():
            raise FileNotFoundError(
                f"Missing table folder: {root}\n"
                f"Expected {table_name!r} under BRONZE_DATA_ROOT."
            )
        pattern = str(root / "**" / "*.parquet")
        return pl.scan_parquet(pattern, hive_partitioning=True)

    glob_pat = TABLE_GLOB.get(table_name)
    if glob_pat is None:
        raise KeyError(
            f"Unknown table {table_name!r}. "
            f"For hackaton flat exports, supported keys include: {sorted(TABLE_GLOB)}"
        )
    files = sorted(bronze_dir.glob(glob_pat))
    if not files:
        raise FileNotFoundError(
            f"No files matching {glob_pat!r} under {bronze_dir}. "
            f"Check table name and that bronze Parquet export is present."
        )
    paths = [str(f) for f in files]
    return pl.scan_parquet(paths, hive_partitioning=False)


def list_bronze_tables(bronze_dir: Path) -> list[str]:
    if _is_warehouse_layout(bronze_dir):
        return sorted(
            p.name
            for p in bronze_dir.iterdir()
            if p.is_dir() and not p.name.startswith(".")
        )
    found: set[str] = set()
    for logical, pat in TABLE_GLOB.items():
        if list(bronze_dir.glob(pat)):
            found.add(logical)
    return sorted(found)
    return sorted(found)
