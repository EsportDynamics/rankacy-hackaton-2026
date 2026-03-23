bomb_defused_bronze Data Source Publication
==========================================

_Bronze-level bomb successfully defused events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/bomb_defused_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`bomb_defused_bronze` records discrete events when the bomb has been successfully defused. Each row describes the bombsite, the tick at which the defuse completes, and the CT player’s identity and position. It is the resolution of the bomb lifecycle on CT wins and should be used in concert with `bomb_planted_bronze`, `bomb_begindefuse_bronze`, and `bomb_exploded_bronze` to understand round outcomes and bomb play patterns.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `site`), with a single defusing player per site and tick. This is inferred from sampled data; validate before enforcing as a constraint.
- **Row count**: `29,969`
- **File count**: `29`
- **Logical size**: `1,196,806` bytes
- **Median rows per demo (`demo_id`)**: `2.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `1,063.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when bomb defuse **completes**.
  - `site` (int32): numeric site code (e.g. 173, 174).
  - `user_steamid` (int64): CT player who completed the defuse (high-cardinality, flagged in quality notes).
  - `user_team_num` (int32): team identifier (CT side).
  - `user_X`, `user_Y`, `user_Z` (float32): defuser’s world coordinates at completion.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/bomb_defused_bronze",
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

- **Bomb lifecycle closure**:
  - Combine with:
    - `bomb_planted_bronze` (bomb planted, starting the post-plant phase).
    - `bomb_begindefuse_bronze` (defuse attempts).
    - `bomb_exploded_bronze` (cases where no defuse was completed).
  - **Pattern**:
    - For a given `demo_id` and `site`:
      - Plant tick: `bomb_planted_bronze.tick`.
      - Defuse start tick(s): `bomb_begindefuse_bronze.tick`.
      - Defuse completion tick: `bomb_defused_bronze.tick`.
    - Use these to compute:
      - Time between planting and defuse start.
      - Duration of successful defuses vs failures (when a `bomb_exploded_bronze` event occurs instead).

- **Context from `ticks_bronze`**:
  - To understand round state at defuse completion:
    - Join on:
      - `bomb_defused_bronze.demo_id = ticks_bronze.demo_id`
      - `bomb_defused_bronze.tick = ticks_bronze.tick`
      - `bomb_defused_bronze.user_steamid = ticks_bronze.steamid`
  - This yields:
    - Defuser’s economy, remaining teammates and enemies, utility counts, and timer state at the moment the bomb is defused.

- **Integration with round outcome tables**:
  - `round_end_bronze`:
    - `reason` may be `"bomb_defused"` for these rounds.
    - `winner` should align with CT for matching `demo_id`, `tick` windows, and inferred round numbers.
  - `round_start_bronze` / `round_officially_ended_bronze`:
    - Provide start/end ticks and round indices for the same `demo_id`, allowing you to situate the defuse within the round timeline.

- **Relating to kill and damage events**:
  - `player_death_bronze` and `player_hurt_bronze` can be aligned around `bomb_defused_bronze.tick` to analyze:
    - How many players survived a successful defuse.
    - Whether defuses are completed under fire vs after all opponents are eliminated.

**Governance & Caveats**

- Contains persistent player identifiers and detailed event positions; treat as sensitive.
- Relationships to other tables are based on consistent naming (`demo_id`, `tick`, `site`, `user_steamid`) but are not guaranteed by the storage layer; you should validate join cardinality when building analytics or models.

