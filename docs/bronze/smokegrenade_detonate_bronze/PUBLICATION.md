smokegrenade_detonate_bronze Data Source Publication
====================================================

_Bronze-level smoke grenade detonation/activation events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/smokegrenade_detonate_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`smokegrenade_detonate_bronze` records the activation events for smoke grenades, including the thrower’s state and the smoke’s world coordinates. It marks the start of a smoke volume and is naturally paired with `smokegrenade_expired_bronze`, plus `ticks_bronze` and combat tables, to analyze map control, sightline denial, and timing of smokes in relation to pushes and retakes.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`) for each smoke grenade detonation.
- **Row count**: `965,665`
- **File count**: `29`
- **Logical size**: `45,587,293` bytes
- **Median rows per demo (`demo_id`)**: `65.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `33,879.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the smoke cloud activates.
  - `entityid` (int32): smoke entity identifier (high-cardinality).
  - Thrower context:
    - `user_steamid` (int64): player who threw the smoke.
    - `user_team_num` (int32): team.
    - `user_X`, `user_Y`, `user_Z` (float32): thrower’s position.
    - `user_yaw`, `user_pitch` (float32): view direction.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>).
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Smoke center coordinates:
    - `x`, `y`, `z` (float32): detonation position of the smoke grenade.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/smokegrenade_detonate_bronze",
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

- **Smoke lifecycle with `smokegrenade_expired_bronze`**:
  - `smokegrenade_detonate_bronze` — start of smoke.
  - `smokegrenade_expired_bronze` — end of smoke.
  - Both share:
    - `demo_id`, `entityid`, and consistent coordinate space.
  - **Pattern**:
    - For each (`demo_id`, `entityid`), sort by `tick` to compute smoke duration and analyze how long key areas are obscured.

- **Context from `ticks_bronze`**:
  - Join activation events to per-tick state:
    - `smokegrenade_detonate_bronze.demo_id = ticks_bronze.demo_id`
    - `smokegrenade_detonate_bronze.tick = ticks_bronze.tick`
    - `smokegrenade_detonate_bronze.user_steamid = ticks_bronze.steamid`
  - Use this to:
    - Understand which team controlled which area when the smoke bloomed.
    - Measure common timing patterns (e.g., instant smokes off spawn vs late smokes).

- **Integration with combat and movement**:
  - Combine with:
    - `player_hurt_bronze` / `player_death_bronze` to see fights occurring around or through smokes.
    - `weapon_fire_bronze` and `projectiles_bronze` to study spam through smokes and pre-smoke shots.
  - **Usage pattern**:
    - For each smoke activation, look at events within the smoke’s time window (from `smokegrenade_detonate_bronze.tick` to `smokegrenade_expired_bronze.tick`) within spatial proximity of (`x`, `y`, `z`).

**Governance & Caveats**

- Contains tactical positional data and player IDs; handle as sensitive telemetry.
- Entity-based lifecycle (`entityid`) and association with grenade throws (`weapon_fire_bronze`) are inferred from semantics; validate relationships using (`demo_id`, `tick`, `user_steamid`, `entityid`) and expected cardinality in your pipelines.

