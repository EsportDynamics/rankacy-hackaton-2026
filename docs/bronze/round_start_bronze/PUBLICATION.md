round_start_bronze Data Source Publication
==========================================

_Bronze-level round start events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/round_start_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`round_start_bronze` records the beginning of each round within a demo, with a round index and the corresponding tick. It is a structural table that defines the temporal segmentation of matches, and serves as the anchor for joining virtually all other bronze tables (ticks, bomb events, combat events) into round-centric analytics.

From descriptor metadata:

- **Grain**: one row per (`demo_id`, `round`), with a unique `tick` indicating the start of that round.
- **Row count**: `293,916`
- **File count**: `29`
- **Logical size**: `1,785,851` bytes
- **Median rows per demo (`demo_id`)**: `20.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `10,354.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `round` (int32): round index (0-based warmup or pistol round baseline; exact semantics depend on source).
  - `tick` (int32): tick at which the round start occurs.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/round_start_bronze",
      storage_options={
        # Add storage options if necessary (e.g. AWS)
      }
    )
    .filter(
      pl.col("datetime_creation") == "YYYY-MM-DD",
      pl.col("demo_id") == demo_id,
    )
    .collect(engine="streaming")
  ```

- **Partition pruning**:
  - ALWAYS partition by `datetime_creation` and subsequently where possible by `demo_id` to avoid scanning the full table.

**Inter-table Relationships (Core Focus)**

- **Segmenting `ticks_bronze` by rounds**:
  - `ticks_bronze` holds continuous per-tick state; `round_start_bronze` defines boundaries.
  - To assign a round to each tick:
    - For a given `demo_id`:
      - For each round R, use `round_start_bronze.tick` for R and the succeeding round’s start (or match end) as the upper bound.
  - This enables:
    - Round-level aggregates (per-round economy, damage, utility).
    - Aligning time series of events by round and phase.

- **Aligning with round end tables**:
  - `round_end_bronze` and `round_officially_ended_bronze` provide end-of-round ticks and outcomes.
  - Join via:
    - Shared `demo_id`.
    - Round index where available (`round`).
  - Combined, they define full [start_tick, end_tick] windows for each round.

- **Relating combat and bomb tables to rounds**:
  - For any event table with a `tick` column (e.g. `weapon_fire_bronze`, `player_hurt_bronze`, `player_death_bronze`, bomb and grenade tables):
    - For each row, determine which [`round_start_bronze.tick`, `round_end_bronze.tick`] window it falls into to assign a `round` index.
  - This is the primary mechanism for:
    - Computing per-round KPIs, and
    - Normalizing events across matches (e.g., “event occurs at X seconds into the round”).

**Governance & Caveats**

- Contains only structural metadata and no PII beyond what is implicit in `demo_id`, but it is integral to reconstructing match flow when combined with other bronze tables.
- `round` numbering and warmup handling may differ slightly across demos or engine versions; cross-check semantics with `round_officially_ended_bronze` and `ticks_bronze` when building higher-level models.

