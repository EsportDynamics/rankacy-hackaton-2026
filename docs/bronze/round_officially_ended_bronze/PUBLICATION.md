round_officially_ended_bronze Data Source Publication
=====================================================

_Bronze-level “round officially ended” events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/round_officially_ended_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`round_officially_ended_bronze` captures the tick at which the game engine declares a round as officially ended, including a round index. This can be slightly later than `round_end_bronze.tick` (which marks the outcome decision) due to post-round animations or scoreboard updates. Together with `round_start_bronze`, `round_end_bronze`, and `ticks_bronze`, this table helps define clean round-level windows for analytics and modeling.

From descriptor metadata:

- **Grain**: one row per (`demo_id`, `round`) with a corresponding official end `tick`.
- **Row count**: `293,916`
- **File count**: `29`
- **Logical size**: `1,786,770` bytes
- **Median rows per demo (`demo_id`)**: `20.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `10,354.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `round` (int32): round index (including warmup index 0).
  - `tick` (int32): tick when the round is officially concluded.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/round_officially_ended_bronze",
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

- **Defining round windows**:
  - Combined with:
    - `round_start_bronze` (round introduction / freeze start).
    - `round_freeze_end_bronze` (buy-freeze exit).
    - `round_end_bronze` (outcome tick).
  - Typical pattern for a `demo_id` and `round`:
    - `round_start.tick` ≤ `round_end.tick` ≤ `round_officially_ended.tick`
  - For analytics:
    - Use [`round_start.tick`, `round_officially_ended.tick`] as the inclusive round window.
    - Optionally restrict to [`round_freeze_end.tick`, `round_officially_ended.tick`] to focus on live play.

- **Alignment with event tables**:
  - Any event table with a `tick` and `demo_id` (for example, `weapon_fire_bronze`, `player_hurt_bronze`, `player_death_bronze`, bomb/grenade tables) can be:
    - Attached to a specific `round` by locating which [`round_start.tick`, `round_officially_ended.tick`] window the event’s `tick` falls into.
  - This is particularly useful when:
    - Some events (e.g., scoreboard updates or disconnects) happen slightly after `round_end_bronze.tick` but before the official end.

- **Consistency checks between round tables**:
  - Because this table, `round_start_bronze`, and `round_end_bronze` all carry `round` indices:
    - You can validate that counts and ordering match for a given `demo_id`.
    - Any missing or extra round indices may signal truncated demos or parsing anomalies.

**Governance & Caveats**

- Contains structural timing only; sensitive only to the extent it is joined with player identity tables.
- Rounds with overtime, pauses, or restarts may have non-uniform spacing between start, end, and officially-ended ticks; be conservative when inferring semantics beyond “this is the engine’s formal round boundary”.

