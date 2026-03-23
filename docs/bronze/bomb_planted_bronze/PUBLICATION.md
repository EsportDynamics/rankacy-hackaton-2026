bomb_planted_bronze Data Source Publication
===========================================

_Bronze-level bomb plant completion events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/bomb_planted_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`bomb_planted_bronze` captures events where the bomb has been successfully planted at a site, along with the planter’s state (position, aim, health, inventory) at the moment of completion. It represents the transition point from the plant phase into the post-plant phase of the round and is intended to be used together with the other bomb lifecycle tables and `ticks_bronze` to analyze site takes, post-plant setups, and win-condition pressure.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `site`, `user_steamid`) representing a unique bomb plant completion. Validate this assumption before treating it as a strict key.
- **Row count**: `149,389`
- **File count**: `29`
- **Logical size**: `5,707,133` bytes (approximate, from stats)
- **Median rows per demo (`demo_id`)**: `10.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `5,267.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `site` (int32): numeric bomb site identifier (for example, values in the 171–174 range in the sample; validate mapping to map-specific sites).
  - `tick` (int32): tick at which the bomb plant completes.
  - Planter context:
    - `user_steamid` (int64): planter’s player ID (high-cardinality).
    - `user_team_num` (int32): team identifier (T side in standard competitive rulesets).
    - `user_X`, `user_Y`, `user_Z` (float32): planter’s world coordinates at plant completion.
    - `user_yaw`, `user_pitch` (float32): planter’s orientation.
    - `user_health` (int32): health at plant completion.
    - `user_active_weapon_ammo` (int32): ammo in the active weapon (often 0 at the exact plant moment in the sample).
    - `user_item_def_idx` (int32): item definition index for the currently active weapon or item.
    - `user_inventory` (list<int32>): snapshot of the planter’s full inventory (weapon and utility codes).
    - `user_flash_duration` (float32): remaining flash effect time on the planter, if any.
    - `user_is_in_reload` (bool): whether the player is currently reloading.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/bomb_planted_bronze",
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
  - `bomb_beginplant_bronze` records the start of the plant attempt.
  - `bomb_planted_bronze` (this table) records the point at which the plant succeeds at a given `site`.
  - `bomb_begindefuse_bronze` and `bomb_defused_bronze` capture the CT defuse attempt and completion.
  - `bomb_exploded_bronze` records bombs that explode without being defused.
  - Within a single `demo_id` and `site`, you typically expect:
    - `bomb_beginplant_bronze.tick` ≤ `bomb_planted_bronze.tick` < (`bomb_begindefuse_bronze.tick` or `bomb_exploded_bronze.tick`).

- **Context from `ticks_bronze`**:
  - To enrich plant events with full player and world state, join:
    - `bomb_planted_bronze.demo_id = ticks_bronze.demo_id`
    - `bomb_planted_bronze.tick = ticks_bronze.tick`
    - `bomb_planted_bronze.user_steamid = ticks_bronze.steamid`
  - This exposes economy state, teammate positions, and round context (for example, time remaining, players alive) at the instant of the plant.

- **Relating to rounds and outcomes**:
  - To attribute plants to specific rounds:
    - Build per-round windows from `round_start_bronze`, `round_end_bronze`, and/or `round_officially_ended_bronze` using (`demo_id`, `round`, tick ranges).
    - Place each `bomb_planted_bronze` row into the window whose tick range contains its `tick`.
  - To analyze whether plants lead to wins or losses:
    - Combine plant rows with `bomb_defused_bronze` and `bomb_exploded_bronze` on:
      - `demo_id`
      - `site`
      - Tick ordering windows that reflect typical bomb timers.

- **Integration with combat and utility**:
  - Use `weapon_fire_bronze`, `player_hurt_bronze`, and `player_death_bronze` around plant ticks to study:
    - Entry duels into sites.
    - Post-plant fights and trade patterns.
  - Join via:
    - Shared `demo_id`
    - Ticks in a small window around the plant (`near tick` joins)
    - Planter or involved players’ `user_steamid` / `attacker_steamid` mapped to `ticks_bronze.steamid`.

**Governance & Caveats**

- Contains player identifiers (`user_steamid`) and fine-grained state at critical objective events; treat as sensitive behavioral telemetry.
- `keys_hints` in the descriptor are sample-based and low-confidence; no primary or foreign keys are enforced. Always validate uniqueness and join assumptions (for example, per (`demo_id`, `tick`, `site`, `user_steamid`)) within your workload.
- Partitioning on `datetime_creation` and the presence of optimization operations mean physical layout is tuned for storage and query efficiency, not for enforcing any analytic key constraints.
