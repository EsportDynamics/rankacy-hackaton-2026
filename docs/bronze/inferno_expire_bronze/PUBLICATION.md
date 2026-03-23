inferno_expire_bronze Data Source Publication
=============================================

_Bronze-level fire/inferno expiration events (e.g. molotov/incendiary) derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/inferno_expire_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `121`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`inferno_expire_bronze` captures the moment when fire zones (from molotov/incendiary grenades) expire, including the owner’s state and the inferno’s coordinates at expiration. Combined with `ticks_bronze`, `player_hurt_bronze`, `weapon_fire_bronze`, and the various grenade detonation tables, it enables analysis of area denial, zoning, and utility timing.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`) representing the expiration of a single inferno instance.
- **Row count**: `725,922`
- **File count**: `29`
- **Logical size**: `34,520,102` bytes (approximate, from stats)
- **Median rows per demo (`demo_id`)**: `48.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `25,569.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the inferno/fire area expires.
  - `entityid` (int32): inferno entity identifier (high-cardinality).
  - Owner context:
    - `user_steamid` (int64): player associated with the inferno (thrower/owner).
    - `user_team_num` (int32): team identifier.
    - `user_X`, `user_Y`, `user_Z` (float32): owner’s position at expiration.
    - `user_yaw`, `user_pitch` (float32): orientation.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>): weapon and inventory snapshot.
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Inferno coordinates:
    - `x`, `y`, `z` (float32): world coordinates of the inferno at expiration.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/inferno_expire_bronze",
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

- **Inferno lifecycle and damage**:
  - Inferno start/detonation may appear in other tables (for example, an incendiary grenade detonation table) while expiration is logged here.
  - `player_hurt_bronze` includes damage ticks attributed to fire weapons.
  - **Association pattern**:
    - For a given inferno (`demo_id`, `entityid`):
      - Use `tick` here as an upper bound on damage.
      - Associate damage events where:
        - `player_hurt_bronze.demo_id = inferno_expire_bronze.demo_id`
        - `player_hurt_bronze.attacker_steamid = inferno_expire_bronze.user_steamid`
        - `player_hurt_bronze.tick` lies between the inferno’s start tick (from the relevant detonation table) and `inferno_expire_bronze.tick`.

- **Context from `ticks_bronze`**:
  - Enrich each expiration event via:
    - `inferno_expire_bronze.demo_id = ticks_bronze.demo_id`
    - `inferno_expire_bronze.tick = ticks_bronze.tick`
    - `inferno_expire_bronze.user_steamid = ticks_bronze.steamid`
  - This allows:
    - Studying how teams reposition as fires end (for example, retakes after mollies expire).
    - Interpreting inferno usage relative to economy, round phase, and map control.

- **Integration with other utility events**:
  - Pair with:
    - `hegrenade_detonate_bronze`, `flashbang_detonate_bronze`, `smokegrenade_*_bronze`, `decoy_*_bronze`.
  - Use shared keys (`demo_id`, `tick`, `user_steamid`, and coordinates) to build a full timeline of utility for each round.
  - For start-of-fire context, join with incindiary/molotov detonation-equivalent tables (if present) using `entityid` and `demo_id`, and treat `inferno_expire_bronze.tick` as the end of that window.

**Governance & Caveats**

- Contains fine-grained spatial and tactical behavior; treat as sensitive.
- Entity IDs and their association to weapon throws are implied, not enforced; all lifecycle relationships (start → damage → expire) should be validated, especially in complex multi-utility scenarios.

