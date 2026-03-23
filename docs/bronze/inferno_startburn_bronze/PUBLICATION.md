inferno_startburn_bronze Data Source Publication
================================================

_Bronze-level fire/inferno start events (e.g. molotov/incendiary ignition) derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/inferno_startburn_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `115`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`inferno_startburn_bronze` captures the start of inferno/fire zones created by molotov/incendiary grenades, including the owner’s state and the inferno’s coordinates as it begins burning. Together with `inferno_expire_bronze`, grenade detonation tables, and `ticks_bronze`, it enables analysis of where and when teams deploy fire to control space, delay pushes, or secure post-plant positions.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`) representing the start of a single inferno instance. Validate this assumption before using it as a strict key.
- **Row count**: `728,985`
- **File count**: `29`
- **Logical size**: `34,900,672` bytes (approximate, from stats)
- **Median rows per demo (`demo_id`)**: `49.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `25,683.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the inferno starts burning.
  - `entityid` (int32): inferno entity identifier (high-cardinality within a demo).
  - Owner context:
    - `user_steamid` (int64): player associated with the inferno (thrower/owner).
    - `user_team_num` (int32): team identifier.
    - `user_X`, `user_Y`, `user_Z` (float32): owner’s world coordinates at inferno start.
    - `user_yaw`, `user_pitch` (float32): owner’s orientation.
    - `user_health` (int32): health at inferno start.
    - `user_active_weapon_ammo` (int32): ammo in the active weapon at that moment.
    - `user_item_def_idx` (int32): item definition index of the currently active weapon or item.
    - `user_inventory` (list<int32>): snapshot of the owner’s inventory (weapon and utility codes).
    - `user_flash_duration` (float32): remaining flash effect time on the owner, if any.
    - `user_is_in_reload` (bool): whether the owner is reloading.
  - Inferno coordinates:
    - `x`, `y`, `z` (float32): world coordinates of the inferno at start.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/inferno_startburn_bronze",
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

- **Inferno lifecycle (start → expire)**:
  - `inferno_startburn_bronze` records the start of a fire zone.
  - `inferno_expire_bronze` records when that zone expires.
  - Within a given `demo_id` and `entityid`, you typically expect:
    - `inferno_startburn_bronze.tick` < `inferno_expire_bronze.tick`.
  - To relate starts to expirations:
    - Join on:
      - `inferno_startburn_bronze.demo_id = inferno_expire_bronze.demo_id`
      - `inferno_startburn_bronze.entityid = inferno_expire_bronze.entityid`
    - Optionally ensure expiration ticks follow start ticks to enforce a lifecycle ordering.

- **Inferno damage and pressure**:
  - `player_hurt_bronze` contains damage events that may be attributed to fire weapons.
  - A typical association strategy for each inferno (`demo_id`, `entityid`):
    - Use `inferno_startburn_bronze.tick` as the lower bound and `inferno_expire_bronze.tick` as the upper bound for damage windows.
    - Link `player_hurt_bronze` rows where:
      - `player_hurt_bronze.demo_id = inferno_startburn_bronze.demo_id`
      - `player_hurt_bronze.attacker_steamid = inferno_startburn_bronze.user_steamid`
      - `player_hurt_bronze.tick` lies between the inferno’s start and expiration ticks.

- **Context from `ticks_bronze`**:
  - To enrich inferno starts with full round and map state:
    - Join on:
      - `inferno_startburn_bronze.demo_id = ticks_bronze.demo_id`
      - `inferno_startburn_bronze.tick = ticks_bronze.tick`
      - `inferno_startburn_bronze.user_steamid = ticks_bronze.steamid`
  - This allows analysis of:
    - How teams position themselves when fires are first deployed.
    - How inferno usage aligns with economy, round phase, and map control.

- **Integration with other utility**:
  - Combine with other grenade and projectile tables:
    - `hegrenade_detonate_bronze`, `flashbang_detonate_bronze`, `smokegrenade_*_bronze`, `decoy_*_bronze`, and `projectiles_bronze`.
  - Use shared keys (`demo_id`, `tick`, `user_steamid`, coordinates) to build full round-level utility timelines for each side.

**Governance & Caveats**

- Contains fine-grained spatial and behavioral telemetry; treat as sensitive.
- `keys_hints` in the descriptor are sample-based and low-confidence; keys such as (`demo_id`, `tick`, `entityid`) are not enforced as unique. Validate lifecycle and join assumptions within your workload.
- Entity IDs and their association to specific throws or weapons are implied by patterns in the data, not guaranteed by constraints; always validate inferred lifecycles, especially in rounds with overlapping utilities.
