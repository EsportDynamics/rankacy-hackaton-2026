flashbang_detonate_bronze Data Source Publication
=================================================

_Bronze-level flashbang detonation events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/flashbang_detonate_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`flashbang_detonate_bronze` records detonation events for flashbang grenades, including the thrower’s state and the explosive’s detonation coordinates at each event. This dataset is central for analyzing flash usage, pop-flash setups, and flash effectiveness when combined with `player_hurt_bronze`, `player_death_bronze`, and `ticks_bronze`.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `entityid`), where `entityid` identifies an individual flashbang. Confirm this assumption via constraints checks before using in production.
- **Row count**: `1,219,777`
- **File count**: `29`
- **Logical size**: `57,384,729` bytes
- **Median rows per demo (`demo_id`)**: `82.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `42,872.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the flashbang detonates.
  - `entityid` (int32): flashbang entity ID (high-cardinality).
  - Thrower context:
    - `user_steamid` (int64): player who threw the flashbang.
    - `user_team_num` (int32): team ID.
    - `user_X`, `user_Y`, `user_Z` (float32): thrower position at detonation time.
    - `user_yaw`, `user_pitch` (float32): view angles.
    - `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32), `user_inventory` (list<int32>): equipment and weapon state.
    - `user_health` (int32), `user_flash_duration` (float32, current flash effect on thrower), `user_is_in_reload` (bool).
  - Detonation coordinates:
    - `x`, `y`, `z` (float32): world-space position of the flashbang at detonation.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/flashbang_detonate_bronze",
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

- **Flashbang lifecycle and context**:
  - With `weapon_fire_bronze`:
    - `weapon_fire_bronze` logs when flashbangs are thrown (via `weapon = "weapon_flashbang"`).
    - `flashbang_detonate_bronze` logs where and when they explode.
  - **Approximate association**:
    - For each flash detonation, find the preceding `weapon_fire_bronze` rows with:
      - same `demo_id`
      - same `user_steamid`
      - `weapon` equal to a flashbang
      - `tick` slightly earlier than `flashbang_detonate_bronze.tick`

- **Per-tick context from `ticks_bronze`**:
  - Enrich each detonation by joining to `ticks_bronze`:
    - `flashbang_detonate_bronze.demo_id = ticks_bronze.demo_id`
    - `flashbang_detonate_bronze.tick = ticks_bronze.tick`
    - `flashbang_detonate_bronze.user_steamid = ticks_bronze.steamid`
  - Enables:
    - Understanding of thrower’s precise state, teammates’ positions, and enemy presence at the moment of detonation.
    - Mapping flash usage to phases of the round (entry, execute, retake, save).

- **Effect analysis with `player_hurt_bronze` and `ticks_bronze`**:
  - While flashbangs cause blindness, not damage, you can still:
    - Measure the impact of flashes by:
      - Looking at `player_hurt_bronze` / `player_death_bronze` events within a small tick window after detonation for the same `demo_id`.
      - Joining those victims and attackers to `ticks_bronze` to see who was likely exposed in line-of-sight from detonation coordinates.
  - Use detonation coordinates (`x`, `y`, `z`) as anchors for line-of-sight or zone-of-influence calculations in downstream analytics.

- **Comparison with other utility**:
  - Combine `flashbang_detonate_bronze` with:
    - `hegrenade_detonate_bronze` (HE grenades),
    - `smokegrenade_*_bronze` (smokes),
    - `inferno_expire_bronze` (fire),
  - All can be related through common keys:
    - `demo_id`, `tick`, `user_steamid`, and detonation/expiration coordinates.

**Governance & Caveats**

- Contains detailed combat utility usage and player behavior and should be treated as sensitive telemetry.
- Entity IDs (`entityid`) and their linkage to throws (`weapon_fire_bronze`) are not explicitly modeled as foreign keys; all relationships are inferred via shared IDs and timing and should be validated for your analytic use cases.

