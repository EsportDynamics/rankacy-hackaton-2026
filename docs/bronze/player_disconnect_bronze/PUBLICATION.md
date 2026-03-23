player_disconnect_bronze Data Source Publication
===============================================

_Bronze-level player disconnect events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/player_disconnect_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`player_disconnect_bronze` captures discrete events when players disconnect from the server, including their identity, network IDs, reason codes, and last known position and state. It is especially useful for cleaning analytic datasets (for example, filtering rounds ruined by disconnects), understanding churn patterns, and joining with `ticks_bronze` and event tables to study the impact of disconnects on game outcomes.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `user_steamid`) at the moment of disconnect. This is inferred from schema and should be validated.
- **Row count**: `80,757`
- **File count**: `29`
- **Logical size**: `5,631,383` bytes
- **Median rows per demo (`demo_id`)**: `6.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `2,852.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick when the disconnect is registered.
  - `name` (string): player name at disconnect time.
  - `networkid` (string): Steam-style network identifier (e.g. `[U:1:xxxx]`).
  - `xuid` (int64): underlying numeric Steam ID (mirrors `user_steamid`).
  - `reason` (int32): numeric reason code for disconnect (e.g., `2`, `59`), semantics defined by the source system.
  - `PlayerID` (int32): in-demo player index.
  - Position and state at disconnect:
    - `user_steamid` (int64): player identifier.
    - `user_team_num` (int32): team ID.
    - `user_X`, `user_Y`, `user_Z` (float32): last known position; ranges can hit map boundaries.
    - `user_yaw`, `user_pitch` (float32): orientation.
    - `user_health` (int32), `user_active_weapon_ammo` (int32), `user_item_def_idx` (int32).
    - `user_inventory` (list<int32>): weapons/items held.
    - `user_flash_duration` (float32), `user_is_in_reload` (bool).

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/player_disconnect_bronze",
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

- **Context from `ticks_bronze`**:
  - Each disconnect can be enriched with full per-tick state:
    - Join on:
      - `player_disconnect_bronze.demo_id = ticks_bronze.demo_id`
      - `player_disconnect_bronze.tick = ticks_bronze.tick`
      - `player_disconnect_bronze.user_steamid = ticks_bronze.steamid`
  - This enables:
    - Understanding match context when disconnections occur (scoreline, timeouts, economy).
    - Identifying whether a player disconnected while alive, dead, frozen, etc.

- **Impact on combat and bomb events**:
  - Disconnects often explain anomalies in:
    - `player_hurt_bronze` / `player_death_bronze` (missing expected combat, sudden 5v4s).
    - Bomb events (`bomb_planted_bronze`, `bomb_exploded_bronze`, etc.) where teams forfeit retakes.
  - **Usage pattern**:
    - For each disconnect, check nearby ticks for missing or unusual events.
    - Exclude or tag rounds where a disconnect occurs before a certain tick threshold in the round.

- **Relationship to round tables**:
  - Join to `round_start_bronze` / `round_end_bronze`:
    - `demo_id` shared.
    - `tick` windows to map disconnects into specific rounds.
  - This allows:
    - Per-round flags such as “round with CT disconnect” or “T disconnect at X score”.

**Governance & Caveats**

- Contains personally-identifiable account metadata (`name`, `networkid`, `xuid`/`user_steamid`); treat as **sensitive** and apply appropriate anonymization where required.
- Reason codes are opaque integers in this descriptor; treat them as categorical labels from the source engine and avoid inferring semantics beyond documented values in the game server’s API.

