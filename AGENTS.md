# Agent and maintainer notes

Instructions for automated assistants and humans editing this repository.

## What `docs/` is for

Material under [`docs/`](docs/) (including [`docs/bronze/`](docs/bronze/README.md)) was **produced from an internal Delta Lake** setup. It describes **how bronze tables are shaped, how they relate, and how to reason about joins and game logic** (ticks, rounds, combat, utilities, bomb lifecycle, identifiers).

For the **hackaton**, participants receive **Parquet** exports and point notebooks at them via **`BRONZE_DATA_ROOT`** (see [README.md](README.md) and [`examples/`](examples/)). The **examples use Parquet**, not Delta, unless someone explicitly adds Delta tooling.

## Do not treat as ground truth for hackaton data

Sections such as **Storage & Identity** in each `PUBLICATION.md` (physical paths, Delta version, file counts, byte sizes, “current” locations) reflect the **internal snapshot** used when the docs were generated. **`dataset_descriptor.json`** carries similar **descriptor metadata** (lineage samples, partitioning notes, stats, `keys_hints`, etc.) tied to that environment.

For the public hackaton repo, those details are often **not accurate** for attendees’ machines: paths differ, versions drift, counts change, and exports may be subset or re-partitioned Parquet.

**Trust the documentation for:**

- **Conceptual model** — table roles, grain, relationships, join keys (`demo_id`, `tick`, steam ID variants).
- **Field meaning** — what columns represent in game terms (when the prose matches your export schema).
- **Patterns and caveats** — round boundaries, tick windows for cause→effect, entity id scoping with `demo_id`, etc.

**Do not assume accuracy without verification for:**

- Absolute storage paths, Delta versions, row counts, file counts, sizes.
- Descriptor-derived “primary key” hints and sample-based statistics.

When helping implement or debug code, **prefer inspecting the attendee’s actual Parquet schema and a small sample** (e.g. Polars `collect_schema()`, `head()`) over quoting **Storage & Identity** or raw **descriptor metadata** as facts.

## Bronze Parquet on disk

Loading is centralized in [`examples/bronze_io.py`](examples/bronze_io.py). **`resolve_bronze_directory(demo_id=...)`** accepts **`BRONZE_DATA_ROOT`** as: (1) warehouse parent of `ticks_bronze/`, …; (2) a hackaton **prep root** (parent of `<uuid>/bronze/`) — then **`demo_id`** must be the folder UUID set in notebooks; (3) a single **demo folder** or **`bronze/`** path. **`list_prep_demo_folder_ids()`** lists UUID folders under a prep root. **`scan_bronze_table(bronze_dir, logical_name)`** maps doc table names to globs for flat exports (not Hive-partitioned there).

## Repo touchpoints

- [README.md](README.md) — attendee-facing setup, data layout, notebook index.
- [examples/bronze_01_quickstart.ipynb](examples/bronze_01_quickstart.ipynb) — canonical pattern for loading bronze Parquet from `BRONZE_DATA_ROOT`.

`.dem` files are **playback-only in CS2**; this repo does not parse them for analysis.
