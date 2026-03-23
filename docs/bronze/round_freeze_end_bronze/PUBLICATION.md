round_freeze_end_bronze Data Source Publication
===============================================

_Bronze-level freeze-time end events (when buy time ends and movement is unlocked) derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/round_freeze_end_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`round_freeze_end_bronze` records the ticks at which the freeze period ends for each round within a demo. It does not carry round numbers directly, but defines a key temporal marker—the transition from buy time to live play. When combined with `round_start_bronze`, `round_officially_ended_bronze`, `ticks_bronze`, and event tables, it enables splitting rounds into phases (freeze, early round, mid-round, late round).

From descriptor metadata:

- **Grain**: one row per (`demo_id`, `tick`) representing a freeze-end event, typically one per round per demo.
- **Row count**: `293,916`
- **File count**: `29`
- **Logical size**: `1,729,650` bytes
- **Median rows per demo (`demo_id`)**: `20.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `10,354.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick at which freeze time ends and players can move and act freely.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/round_freeze_end_bronze",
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

- **Phase segmentation within rounds**:
  - With `round_start_bronze` and `round_officially_ended_bronze`:
    - `round_start_bronze.tick` → round introduction (includes freeze/buy time).
    - `round_freeze_end_bronze.tick` → start of live action.
    - `round_end_bronze.tick` / `round_officially_ended_bronze.tick` → outcome and official end.
  - **Usage pattern**:
    - For a given `demo_id` and `round` (via mapping described below):
      - Freeze phase: [round_start_tick, freeze_end_tick)
      - Live phase: [freeze_end_tick, round_end_tick]

- **Mapping to rounds and ticks**:
  - This table does not include `round`. To associate freeze ends with rounds:
    - For a given `demo_id`, order `round_start_bronze.tick` and `round_freeze_end_bronze.tick`.
    - Assign each freeze-end tick to the nearest preceding `round_start_bronze.tick`.
  - Once mapped, each `round` has:
    - A start tick (`round_start_bronze`),
    - A freeze-end tick (`round_freeze_end_bronze`),
    - An end/outcome tick (`round_end_bronze` / `round_officially_ended_bronze`).

- **Context from `ticks_bronze` and event tables**:
  - Join `round_freeze_end_bronze` with `ticks_bronze` on:
    - `demo_id` and `tick`.
  - This helps:
    - Snapshotting team compositions, buys, and positions exactly as the round goes live.
    - Comparing events occurring before vs after freeze end (e.g., early-nade vs late-round utility).
  - For combat and utility tables, you can:
    - Filter events to those with `tick` ≥ freeze-end tick for a round to focus on live-round action.

**Governance & Caveats**

- Contains structural timing only; no direct PII, but is important in reconstructing match dynamics when combined with player-level tables.
- Some demos/rounds may have atypical freeze durations (e.g., technical timeouts, restarts); validate assumptions when computing phase-based metrics.

