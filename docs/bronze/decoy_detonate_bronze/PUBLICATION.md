decoy_detonate_bronze Data Source Publication
=============================================

_Bronze-level decoy grenade detonation/termination events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/decoy_detonate_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`decoy_detonate_bronze` captures the point at which decoy grenades complete their lifecycle (detonate/expire) for each decoy entity. It provides both the thrower’s state at detonation and the final decoy coordinates, and is meant to be paired with `decoy_started_bronze`, `ticks_bronze`, and other utility tables to understand decoy lifetimes, placement, and interaction with combat events.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`), with `entityid` a high-cardinality decoy entity identifier.
- **Row count**: `50,142`
- **File count**: `29`
- **Logical size**: `3,082,194` bytes
- **Median rows per demo (`demo_id`)**: `3.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `1,795.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the decoy detonation/termination occurs.
  - `entityid` (int32): decoy entity identifier (high-cardinality, shared with `decoy_started_bronze`).
  - Thrower/owner context:
    - `user_steamid` (int64): player who owns/threw the decoy.
    - `user_team_num` (int32): team identifier.
    - `user_X`, `user_Y`, `user_Z` (float32): thrower’s position at detonation.
    - `user_yaw`, `user_pitch` (float32): orientation.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>): equipment state.
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Decoy world coordinates:
    - `x`, `y`, `z` (float32): decoy’s position at the time of detonation.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/decoy_detonate_bronze",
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

- **Decoy lifecycle with `decoy_started_bronze`**:
  - `decoy_started_bronze` → activation/start.
  - `decoy_detonate_bronze` → termination.
  - Both share:
    - `demo_id`
    - `entityid`
    - `x`, `y`, `z` in a consistent coordinate space.
  - **Pattern**:
    - For each `entityid` in a `demo_id`, sort by `tick` to compute:
      - Decoy lifetime.
      - Displacement between throw position (from `ticks_bronze` at throw time) and detonation position (`x`, `y`, `z`).

- **Context from `ticks_bronze`**:
  - Join to per-tick state via:
    - `decoy_detonate_bronze.demo_id = ticks_bronze.demo_id`
    - `decoy_detonate_bronze.tick = ticks_bronze.tick`
    - `decoy_detonate_bronze.user_steamid = ticks_bronze.steamid`
  - This supports:
    - Understanding what the thrower was doing when the decoy ended (e.g., rotating, holding angle).
    - Analyzing decoy usage relative to team positions and round timers.

- **Integration with other combat and utility events**:
  - Combine with:
    - `weapon_fire_bronze` (throws/weapon context for decoys).
    - `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `smokegrenade_*`, `inferno_expire_bronze` to compare placement and timing of various utility grenades.
  - **Association pattern** (approximate):
    - For a given decoy detonation:
      - Look backward in time for `weapon_fire_bronze` events in the same `demo_id` with the same `user_steamid` and grenade `weapon`, within a small tick window, to infer the throw.

**Governance & Caveats**

- Tracks detailed player behavior and decoy trajectories; treat as sensitive.
- Relationships with `decoy_started_bronze`, `ticks_bronze`, and `weapon_fire_bronze` rely on consistent semantics of (`demo_id`, `tick`, `entityid`, `user_steamid`); check for duplicates and missing matches when creating longitudinal analyses.

