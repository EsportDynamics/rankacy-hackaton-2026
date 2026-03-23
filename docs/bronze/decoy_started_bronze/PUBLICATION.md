decoy_started_bronze Data Source Publication
============================================

_Bronze-level decoy grenade throw/activation events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/decoy_started_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`decoy_started_bronze` captures the start of decoy grenade effects for each decoy entity, including the thrower’s state at the moment the decoy becomes active and the decoy’s world coordinates. It complements `decoy_detonate_bronze` (decoy detonation/termination) and is intended to be joined with `ticks_bronze`, `weapon_fire_bronze`, and other grenade event tables to analyze utility usage, bait patterns, and space control.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`), where `entityid` is a high-cardinality decoy entity ID. Validate this assumption before using it as a strict key.
- **Row count**: `51,781`
- **File count**: `29`
- **Logical size**: `3,172,051` bytes
- **Median rows per demo (`demo_id`)**: `3.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `1,848.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when decoy effect is considered “started”.
  - `entityid` (int32): decoy entity identifier (high-cardinality).
  - Thrower context:
    - `user_steamid` (int64): player who owns/threw the decoy.
    - `user_team_num` (int32): team ID.
    - `user_X`, `user_Y`, `user_Z` (float32): thrower’s world coordinates at start.
    - `user_yaw`, `user_pitch` (float32): orientation.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32): ammo and specific weapon/grenade definition.
    - `user_inventory` (list<int32>): weapon/item inventory snapshot.
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Decoy position:
    - `x`, `y`, `z` (float32): decoy’s world coordinates at start of effect.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/decoy_started_bronze",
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

- **Decoy lifecycle with `decoy_detonate_bronze`**:
  - `decoy_started_bronze` marks activation; `decoy_detonate_bronze` marks termination or detonation.
  - Both share:
    - `demo_id`
    - `entityid`
    - Similar `x`, `y`, `z` coordinates and tick ranges.
  - **Pattern**:
    - For each `entityid` within a `demo_id`, track from start to detonation to compute decoy lifetime and spatial coverage.

- **Context from `ticks_bronze`**:
  - Enrich decoy throws with full player and match state by joining on:
    - `decoy_started_bronze.demo_id = ticks_bronze.demo_id`
    - `decoy_started_bronze.tick = ticks_bronze.tick`
    - `decoy_started_bronze.user_steamid = ticks_bronze.steamid`
  - This allows:
    - Analyzing decoy usage by economy, round phase, and positional context.
    - Correlating decoy throws with upcoming pushes, rotates, or baits.

- **Integration with `weapon_fire_bronze` and other grenades**:
  - Many grenade throws originate from `weapon_fire_bronze` rows where `weapon` is a grenade.
  - **Approximate association**:
    - Match decoy start events to preceding `weapon_fire_bronze` events with:
      - Same `demo_id`
      - Close `tick` values
      - Matching `user_steamid` and an appropriate grenade `weapon`.
  - Compare decoy usage patterns to other grenades via similar tables:
    - `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `smokegrenade_detonate_bronze`, `inferno_expire_bronze`.

**Governance & Caveats**

- Contains precise positional data for players and decoy entities; treat as sensitive telemetry.
- No explicit foreign keys are declared; relationships to `decoy_detonate_bronze`, `ticks_bronze`, and `weapon_fire_bronze` are based on shared (`demo_id`, `tick`, `user_steamid`, `entityid`) semantics and should be validated (especially when inferring trajectories or lifetimes).

