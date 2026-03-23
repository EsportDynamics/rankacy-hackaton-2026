# Rankacy Hackaton 2026

Public materials for the company hackaton: **documentation** for bronze-level CS2 demo-derived tables and **example notebooks** for analysis with [Polars](https://pola.rs/) and interactive charts with [Plotly](https://plotly.com/python/) (installed via `uv sync`).

## What is in this repository

- **`docs/bronze/`** — How bronze tables relate, join patterns, and per-table **`PUBLICATION.md`** files (columns, grain, caveats). Start with [docs/bronze/README.md](docs/bronze/README.md).
- **`examples/`** — Jupyter notebooks that load **bronze Parquet** exports and show joins, round windows, lazy scanning, and **Plotly** visualizations where helpful.

> [!NOTE]
> **Raw demos (`.dem`)** are for **Counter-Strike 2 in-game playback only** (watch the match). This repo does not parse `.dem` files; analysis uses the **Parquet** telemetry tables.

## Prerequisites

- **Python 3.13+** (see [`.python-version`](.python-version))
- [**uv**](https://docs.astral.sh/uv/) (recommended) or another environment manager

## Quick start

```bash
git clone https://github.com/EsportDynamics/rankacy-hackaton-2026.git
cd rankacy-hackaton-2026
uv sync
```

> [!IMPORTANT]
> Create `.env` from [`.env.example`](.env.example) and set **`BRONZE_DATA_ROOT`**. It can be a **prep root** (parent of many `<uuid>/bronze/`, no UUID in the path), a **single-demo** folder with `bronze/`, or the **warehouse** parent of `ticks_bronze/`, … — see [Data layout](#data-layout-parquet). For a prep root, set **`DEMO_ID`** in each notebook to the demo folder UUID. Run notebooks with the kernel **working directory** set to [`examples/`](examples/) (or the repo root) so [`examples/bronze_io.py`](examples/bronze_io.py) can be imported.

Open the notebooks under [`examples/`](examples/) (VS Code / Cursor / Jupyter).

### Example notebooks

| Notebook                                                                                           | Topic                                                                                                 |
| -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| [examples/bronze_01_quickstart.ipynb](examples/bronze_01_quickstart.ipynb)                         | `BRONZE_DATA_ROOT`, [`bronze_io`](examples/bronze_io.py), warehouse or flat `bronze/`, one-demo slice |
| [examples/bronze_02_joins_ticks_and_events.ipynb](examples/bronze_02_joins_ticks_and_events.ipynb) | Join `player_death_bronze` to `ticks_bronze` (victim and attacker)                                    |
| [examples/bronze_03_rounds_and_windows.ipynb](examples/bronze_03_rounds_and_windows.ipynb)         | Round intervals from `round_start_bronze` / `round_end_bronze`, tag kills                             |

## Data layout (Parquet)

Notebooks resolve paths with [`examples/bronze_io.py`](examples/bronze_io.py).

### Data root (many demos)

**`BRONZE_DATA_ROOT`** = parent of many **`/<demo-uuid>/`** trees. In each notebook, set **`DEMO_ID`** to the folder UUID (same value as the `demo_id` column). Use `list_prep_demo_folder_ids()` from [`bronze_io.py`](examples/bronze_io.py) or the printed sample in the quickstart cell to pick ids. For several demos, loop over a list of ids in your own code.

```text
.../data/<demo-uuid>/
  bronze/
    bronze_<demo-uuid>_..._ticks.parquet
    ...
  demo/
    <match>.dem
```

> [!TIP]
> **CS2 `.dem` files** can live anywhere convenient; use the CS2 client’s demo UI to play them. Keep a note of which `demo_id` in the tables corresponds to which file if you need to cross-check visually.

## Documentation map

| Resource                                             | Purpose                                                         |
| ---------------------------------------------------- | --------------------------------------------------------------- |
| [docs/bronze/README.md](docs/bronze/README.md)       | Table families, relationship diagram, recommended join patterns |
| `docs/bronze/<table>_bronze/PUBLICATION.md`          | Storage notes, columns, filtering hints                         |
| `docs/bronze/<table>_bronze/dataset_descriptor.json` | Machine-oriented metadata (partitioning, lineage samples)       |

## Analysis conventions (short)

- Always scope work with **`demo_id`** (and usually a **tick** range or **round**) so scans stay bounded.
- **`ticks_bronze.steamid`** is the per-tick player key; other tables use role-specific ids (`user_steamid`, `attacker_steamid`, `proj_owner_steamid`, …) — map those to **`steamid`** when joining to ticks.
- **Exact `tick` equality** suits ticks ↔ events aligned on the same tick; **shot → hit → kill** chains often need a **small tick window** — see caveats in [docs/bronze/README.md](docs/bronze/README.md).
- Descriptor **`keys_hints`** are not guaranteed unique keys; validate for your workload.
