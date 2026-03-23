hegrenade_detonate_bronze Data Source Publication
=================================================

_Bronze-level HE grenade detonation events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/hegrenade_detonate_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`hegrenade_detonate_bronze` records the explosions of HE grenades, including the thrower’s position and state and the location of the explosion. This table is particularly important when combined with `player_hurt_bronze` (damage events), `ticks_bronze`, and `weapon_fire_bronze` to analyze nade damage, spam spots, and utility efficiency.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`) for each HE grenade detonation. Entity IDs are reused across demos but unique per active entity in a demo.
- **Row count**: `865,635`
- **File count**: `29`
- **Logical size**: `41,377,360` bytes
- **Median rows per demo (`demo_id`)**: `59.0` (full-table median based on `stats.partition.demo_sample` with `method = \"full_table_demo_counts\"`)
- **Typical rows per `datetime_creation` partition**: median of `30,484.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the HE grenade explodes.
  - `entityid` (int32): grenade entity identifier.
  - Thrower context:
    - `user_steamid` (int64): grenade thrower.
    - `user_team_num` (int32): team ID.
    - `user_X`, `user_Y`, `user_Z` (float32): thrower’s world coordinates at detonation.
    - `user_yaw`, `user_pitch` (float32): orientation.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>): weapon/ammo/inventory snapshot.
    - `user_health` (int32), `user_flash_duration` (float32), `user_is_in_reload` (bool).
  - Explosion position:
    - `x`, `y`, `z` (float32): location of the HE explosion.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/hegrenade_detonate_bronze",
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

- **Damage attribution with `player_hurt_bronze`**:
  - HE grenades cause damage recorded in `player_hurt_bronze` where `weapon` corresponds to an HE grenade.
  - **Association pattern**:
    - Same `demo_id`.
    - Tick proximity: `player_hurt_bronze.tick` within a small window around `hegrenade_detonate_bronze.tick`.
    - `player_hurt_bronze.attacker_steamid = hegrenade_detonate_bronze.user_steamid`.
  - This enables:
    - Measuring per-grenade damage output.
    - Identifying nade stacks, spam, and common damage patterns by map region (via `x`, `y`, `z`).

- **Context from `ticks_bronze`**:
  - Join via:
    - `hegrenade_detonate_bronze.demo_id = ticks_bronze.demo_id`
    - `hegrenade_detonate_bronze.tick = ticks_bronze.tick`
    - `hegrenade_detonate_bronze.user_steamid = ticks_bronze.steamid`
  - This adds:
    - Detailed state of the thrower and all players at detonation (economy, HP, armor, positions).
    - Ability to compute “nade context” features such as number of enemies in radius, positions behind obstacles, etc.

- **Linkage to `weapon_fire_bronze`**:
  - `weapon_fire_bronze` contains shot events for grenade throws (`weapon = "weapon_hegrenade"`).
  - For each HE detonation:
    - Find the preceding `weapon_fire_bronze` event(s) for the same `demo_id` and `user_steamid` with a grenade weapon and a slightly earlier `tick`.
  - This provides:
    - Full throw context: throw tick, path through `projectiles_bronze` (if modeled), and explosion tick here.

- **Integration with other utility**:
  - Analyze HE usage alongside:
    - `flashbang_detonate_bronze` (flash support),
    - `smokegrenade_*_bronze` (smoke cover),
    - `inferno_expire_bronze` (fire damage),
  - All share similar schemas and can be combined using (`demo_id`, `tick`, `user_steamid`, `x`, `y`, `z`) to build a comprehensive utility timeline.

**Governance & Caveats**

- Contains battle-critical telemetry (damage-causing events plus positions and IDs); treat as sensitive.
- No explicit foreign keys; event alignment with `player_hurt_bronze` and `weapon_fire_bronze` relies on consistent semantics and must be validated for your analysis (especially when attributing damage to a specific grenade in multi-nade situations).

