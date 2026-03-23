smokegrenade_expired_bronze Data Source Publication
===================================================

_Bronze-level smoke grenade expiration events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/smokegrenade_expired_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`smokegrenade_expired_bronze` captures events where smoke grenades fully dissipate, including the owner’s state and the smoke’s world coordinates at expiration. Paired with `smokegrenade_detonate_bronze`, it defines the temporal window for each smoke and can be used with `ticks_bronze` and combat tables to analyze timings for peaks, retakes, and pushes as smokes fade.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`) representing a smoke expiration event.
- **Row count**: `874,283`
- **File count**: `29`
- **Logical size**: `40,589,304` bytes
- **Median rows per demo (`demo_id`)**: `59.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `30,735.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the smoke cloud expires.
  - `entityid` (int32): smoke entity identifier (high-cardinality).
  - Owner context:
    - `user_steamid` (int64): player associated with the smoke (thrower/owner).
    - `user_team_num` (int32): team identifier.
    - `user_X`, `user_Y`, `user_Z` (float32): owner’s position at expiration.
    - `user_yaw`, `user_pitch` (float32): view orientation.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>).
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Smoke position:
    - `x`, `y`, `z` (float32): smoke center coordinates at expiration.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/smokegrenade_expired_bronze",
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

- **Smoke lifecycle with `smokegrenade_detonate_bronze`**:
  - Smoke activation: `smokegrenade_detonate_bronze`.
  - Smoke expiration: `smokegrenade_expired_bronze`.
  - Both share:
    - `demo_id`
    - `entityid`
    - Compatible `x`, `y`, `z` coordinate spaces.
  - **Pattern**:
    - For each (`demo_id`, `entityid`), use:
      - `detonate_tick = smokegrenade_detonate_bronze.tick`
      - `expire_tick = smokegrenade_expired_bronze.tick`
    - to compute smoke lifetimes and to identify exact windows when sightlines are blocked.

- **Context from `ticks_bronze`**:
  - Enrich expiration events via:
    - `smokegrenade_expired_bronze.demo_id = ticks_bronze.demo_id`
    - `smokegrenade_expired_bronze.tick = ticks_bronze.tick`
    - `smokegrenade_expired_bronze.user_steamid = ticks_bronze.steamid`
  - This enables:
    - Studying how teams reposition around smokes as they fade.
    - Defining “post-smoke” phases where teams often initiate re-peeks or executes.

- **Integration with combat and utility**:
  - Pair with `player_hurt_bronze` and `player_death_bronze` to:
    - See whether fights tend to break out immediately after smokes expire (ticks ≥ `expire_tick` for an entity near (`x`, `y`, `z`)).
  - Combine with other grenades (`flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `inferno_expire_bronze`) to:
    - Model layered utility usage (e.g., HE followed by smoke, then peek as smoke fades).

**Governance & Caveats**

- Contains tactical positional data and persistent identifiers; treat as sensitive telemetry.
- Lifecycle joins via (`demo_id`, `entityid`) assume entity ID stability within a demo; validate that each entity has one activation and one expiration event before making strong assumptions (for example, in simulations of coverage time).

