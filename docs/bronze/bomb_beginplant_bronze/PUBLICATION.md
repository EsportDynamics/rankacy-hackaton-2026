bomb_beginplant_bronze Data Source Publication
=============================================

_Bronze-level bomb plant start events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/bomb_beginplant_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `120`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`bomb_beginplant_bronze` records the moment a player starts planting the bomb at a site, including planter position, aim, health, inventory, and site identifier. It acts as the first stage in the bomb lifecycle, intended to be joined with `bomb_planted_bronze`, `bomb_defused_bronze`, `bomb_exploded_bronze`, round-level tables, and the per-tick state in `ticks_bronze` to reconstruct complete bomb scenarios.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `user_steamid`) at a given `site`. This is inferred from columns and should be validated before assuming a strict key.
- **Row count**: `168,007`
- **File count**: `29`
- **Logical size**: `6,279,948` bytes
- **Median rows per demo (`demo_id`)**: `12.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `5,912.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when bomb planting is *started*.
  - `site` (int32): numeric site code (e.g. 173, 174) for different bombsites.
  - `user_steamid` (int64): planter’s player ID.
  - `user_team_num` (int32): planter team (typically Terrorists).
  - `user_X`, `user_Y`, `user_Z` (float32): planter world position at plant start.
  - `user_yaw`, `user_pitch` (float32): view direction at plant start.
  - `user_health` (int32), `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32): health and equipment state; `user_item_def_idx` is the bomb or currently held item (49 in the sample suggests a specific bomb item ID).
  - `user_inventory` (list<int32>): full inventory at start of plant.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/bomb_beginplant_bronze",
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

- **Bomb lifecycle across bomb_* tables**:
  - `bomb_beginplant_bronze` marks the *start* of the plant.
  - `bomb_planted_bronze` marks successful completion of planting.
  - `bomb_begindefuse_bronze` and `bomb_defused_bronze` capture CT defuse attempts/completions.
  - `bomb_exploded_bronze` captures eventual bomb explosions.
  - All share:
    - `demo_id`
    - `tick`
    - Planter/defuser `user_steamid`, `user_team_num`, and positions.
  - **Pattern**:
    - Within a given `demo_id` and `site`, order these events by `tick` to reconstruct bomb timelines and round outcomes.

- **Context from `ticks_bronze`**:
  - To enrich plant-start events with full world and player state:
    - Join on:
      - `bomb_beginplant_bronze.demo_id = ticks_bronze.demo_id`
      - `bomb_beginplant_bronze.tick = ticks_bronze.tick`
      - `bomb_beginplant_bronze.user_steamid = ticks_bronze.steamid`
  - This gives access to:
    - Economy, armor, teammates’ states, round timers, and other players’ positions at the moment planting is initiated.

- **Linkage to round tables**:
  - For each plant start:
    - Use `demo_id` and `tick` to locate the enclosing round via:
      - `round_start_bronze` (start tick)
      - `round_end_bronze` and `round_officially_ended_bronze` (end ticks and outcomes).
  - This allows computing:
    - At which round and scoreline bomb plants were attempted.
    - Plant success rate per site, round state, or economy.

- **Interaction with kill and damage events**:
  - `player_hurt_bronze` and `player_death_bronze` can be aligned around the plant start tick to:
    - See if planters are damaged or killed during plant attempts.
    - Attribute plant denials to specific attackers.
  - **Join pattern**:
    - `demo_id` in common, `tick` window around `bomb_beginplant_bronze.tick`, plus attacker/victim steam IDs and positional similarity.

**Governance & Caveats**

- Contains player identifiers and fine-grained spatial-temporal telemetry; treat as at least Internal/Confidential.
- No enforced foreign keys; all relationships described above rely on matching (`demo_id`, `tick`, role-specific steam IDs) and should be validated for your pipelines (especially tick windows when correlating with hurt/death events).

