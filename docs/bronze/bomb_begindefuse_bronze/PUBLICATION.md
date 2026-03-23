bomb_begindefuse_bronze Data Source Publication
===============================================

_Bronze-level bomb defuse start events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/bomb_begindefuse_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `147`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`bomb_begindefuse_bronze` captures events where a CT player begins defusing the bomb, including whether they have a defuse kit (`haskit`), their position, aim, health, and inventory. It forms the mid-phase of the bomb lifecycle, bridging from `bomb_planted_bronze` to `bomb_defused_bronze` or `bomb_exploded_bronze`, and is designed to be used with these tables and `ticks_bronze` to reconstruct clutch and retake scenarios.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `user_steamid`) at a site, indicating a unique defuse attempt start. Validate this assumption before using it as a strict key.
- **Row count**: `44,204`
- **File count**: `29`
- **Logical size**: `2,228,342` bytes
- **Median rows per demo (`demo_id`)**: `3.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `1,543.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick at which the defuse is begun.
  - `haskit` (bool): whether the defuser has a defuse kit (affects defuse time).
  - `user_steamid` (int64): defusing player’s ID.
  - `user_team_num` (int32): team ID (CT side in typical matches).
  - `user_X`, `user_Y`, `user_Z` (float32): defuser’s world coordinates at defuse start.
  - `user_yaw`, `user_pitch` (float32): orientation of the defuser.
  - `user_health` (int32), `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32): health and current weapon/item state (items such as 60 indicate specific weapons or gear).
  - `user_inventory` (list<int32>): full inventory at that moment.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/bomb_begindefuse_bronze",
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

- **Bomb lifecycle**:
  - `bomb_planted_bronze` indicates when and where the bomb was planted.
  - `bomb_begindefuse_bronze` marks when a CT begins defusing.
  - `bomb_defused_bronze` indicates successful defuse; `bomb_exploded_bronze` indicates failure/timeout.
  - **Timeline pattern** (within a `demo_id` and bomb `site`):
    - `bomb_planted_bronze.tick` < `bomb_begindefuse_bronze.tick` < (`bomb_defused_bronze.tick` or `bomb_exploded_bronze.tick`).

- **Context from `ticks_bronze`**:
  - To enrich defuse starts with full world and player state:
    - Join on:
      - `bomb_begindefuse_bronze.demo_id = ticks_bronze.demo_id`
      - `bomb_begindefuse_bronze.tick = ticks_bronze.tick`
      - `bomb_begindefuse_bronze.user_steamid = ticks_bronze.steamid`
  - This exposes:
    - Economy (e.g. kit purchase), teammate positions, remaining players alive, and round timers when defusing begins.

- **Relating to `bomb_defused_bronze` and `bomb_exploded_bronze`**:
  - To understand which defuse attempts succeed:
    - Link attempts to outcomes using:
      - `demo_id` and `site`.
      - Ticks within a reasonable window (defuse duration) and optionally the same defuser `user_steamid`.
  - This allows:
    - Measuring defuse success rate with and without kit.
    - Analyzing risky defuse starts under fire (using `player_hurt_bronze` and `player_death_bronze` around the same ticks).

- **Integration with other bomb tables**:
  - Combine:
    - `bomb_beginplant_bronze` → `bomb_planted_bronze` (plant side),
    - `bomb_begindefuse_bronze` → `bomb_defused_bronze` (defuse side),
  - Joined through:
    - Shared `demo_id`, `site`, and round context from `round_start_bronze` / `round_end_bronze`.

**Governance & Caveats**

- Contains player identifiers and precise event timing and positioning; treat as sensitive behavioral telemetry.
- `keys_hints` are low confidence; there are no enforced primary or foreign keys, so join assumptions should be validated by checking for duplicate or missing matches.

