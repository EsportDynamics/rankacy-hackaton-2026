bomb_exploded_bronze Data Source Publication
===========================================

_Bronze-level bomb explosion events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/bomb_exploded_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`bomb_exploded_bronze` records events where a planted bomb detonates. Each row captures the site, tick of the explosion, and the position and state of a representative player (often the last relevant actor at the site) at that time. It completes the bomb lifecycle on Terrorist wins and is intended to be joined with `bomb_planted_bronze`, `bomb_begindefuse_bronze`, `bomb_defused_bronze`, and the per-tick context in `ticks_bronze` to analyze clutch scenarios, retakes that fail, and map control.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `site`), with a single `user_steamid` around the explosion. Validate in your environment before treating this as a key.
- **Row count**: `25,556`
- **File count**: `29`
- **Logical size**: `1,506,333` bytes
- **Median rows per demo (`demo_id`)**: `2.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `892.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the bomb explodes.
  - `site` (int32): bombsite code (e.g. 173, 174).
  - `user_steamid` (int64): player associated with the event (often nearby or responsible, not necessarily the planter).
  - `user_team_num` (int32): that player’s team at explosion time.
  - `user_X`, `user_Y`, `user_Z` (float32): that player’s world coordinates at explosion.
  - `user_yaw`, `user_pitch` (float32): orientation.
  - `user_active_weapon_ammo`, `user_item_def_idx`, `user_inventory`: equipment snapshot.
  - `user_health` (int32): health at detonation; may be zero if the player is dead at that tick.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/bomb_exploded_bronze",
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
  - In conjunction with other bomb tables:
    - `bomb_planted_bronze`: bomb placement.
    - `bomb_begindefuse_bronze` / `bomb_defused_bronze`: CT defuse attempts/completions.
    - `bomb_exploded_bronze`: outcome when defuses do not complete in time.
  - **Timeline pattern** (per `demo_id`, `site`):
    - `bomb_planted_bronze.tick` < `bomb_exploded_bronze.tick`
    - `bomb_defused_bronze` for the same plant will *not* exist for these rounds.

- **Context from `ticks_bronze`**:
  - To get full state at the moment of explosion:
    - Join on:
      - `bomb_exploded_bronze.demo_id = ticks_bronze.demo_id`
      - `bomb_exploded_bronze.tick = ticks_bronze.tick`
      - `bomb_exploded_bronze.user_steamid = ticks_bronze.steamid`
  - This gives:
    - Surviving players’ state at detonation time.
    - Economic, positioning, and round-state information when the round is decided by explosion.

- **Integration with round tables**:
  - `round_end_bronze`:
    - `reason` for these rounds is typically `"bomb_exploded"` or equivalent; `winner` should be `T`.
    - Join via `demo_id` and a tick window that includes `bomb_exploded_bronze.tick`.
  - `round_start_bronze` / `round_officially_ended_bronze`:
    - Provide per-round spans; use these to segment sequences of plants/defuses/explosions by round index.

- **Relating to combat events**:
  - `player_hurt_bronze` and `player_death_bronze` around `bomb_exploded_bronze.tick` help answer:
    - Did additional players die to the explosion itself (e.g., deaths at the same tick or shortly after)?
    - How many CTs survived but lost on time vs were eliminated earlier?
  - Join patterns:
    - Shared `demo_id`, tick windows near `bomb_exploded_bronze.tick`, and matching `user_steamid` values for victim or attacker columns, depending on weapon/explosion semantics exposed in those tables.

**Governance & Caveats**

- Contains tight coupling between player identifiers, positions, and decisive round outcomes; treat with appropriate sensitivity.
- The player associated with each row (`user_steamid`) is determined by the event producer and may not always be the planter; treat it as “context at the explosion” rather than a canonical “owner of the event”.
- As with other bronze tables, no foreign keys are declared; always validate join assumptions and cardinality across `demo_id`, `tick`, and role-specific IDs.

