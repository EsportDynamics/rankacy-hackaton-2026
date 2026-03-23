weapon_fire_bronze Data Source Publication
==========================================

_Bronze-level shot / weapon-fire event table derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/weapon_fire_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`weapon_fire_bronze` captures discrete weapon-fire events, one row per shot, including the firing player, weapon type, aim direction, position, and basic movement and flash state at the time of firing. It is the primary table for shot-level analysis and is designed to be joined to `ticks_bronze` for context and to other event tables (for example, projectiles and deaths) to understand the outcomes of shots.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `user_steamid`, `weapon`) combination; this is inferred from the presence of these fields and should be validated before being treated as a strict key.
- **Row count**: `47,807,489`
- **File count**: `29`
- **Logical size**: `1,617,344,737` bytes
- **Median rows per demo (`demo_id`)**: `3,300.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `1,685,533.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Key fields** (non-exhaustive):
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): creation/ingestion timestamp and partition key.
  - `tick` (int32): tick index when the shot was fired.
  - `user_steamid` (int64): identifier for the firing player (high-cardinality).
  - `user_team_num` (int32): firing player’s team.
  - `weapon` (string): weapon code at time of firing (for example, `"weapon_glock"`, `"weapon_smokegrenade"`).
  - `user_X`, `user_Y`, `user_Z` (float32): world position of the firing player.
  - `user_yaw`, `user_pitch` (float32): orientation of the firing player at the tick.
  - `user_active_weapon_ammo` (int32): ammo remaining (in magazine or equivalent) at fire time.
  - `user_inventory` (list<int32>): weapon/item identifiers held.
  - `user_health` (int32): health at moment of firing.
  - `silenced` (bool): whether the weapon was in silenced mode (if applicable).

- **Example row (abridged)**:

  - `demo_id = "[REDACTED_ID]"`
  - `tick = 3,470`
  - `user_steamid = 76561199043916660`
  - `weapon = "weapon_glock"`
  - `user_X ≈ -1,196.13`, `user_Y ≈ 2,129.30`, `user_Z ≈ 7.61`
  - `user_yaw ≈ 3.73`, `user_pitch ≈ 7.53`
  - `user_active_weapon_ammo = 11`, `user_health = 70`



**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/weapon_fire_bronze",
      storage_options={
        # Add storage options if necessary (e.g. AWS)
      }
    )
    .filter(
      pl.col("datetime_creation") == "YYYY-MM-DD",
      pl.col("demo_id") == demo_id,
      pl.col("weapon") == "weapon_ak47"  # optional: filter by weapon type,
    )
    .collect(engine="streaming")
  ```

- **Partition pruning**:
  - ALWAYS partition by `datetime_creation` and subsequently where possible by `demo_id` to avoid scanning the full table.

**Inter-table Relationships (Core Focus)**

- **Shot context from `ticks_bronze`**:
  - For each shot, you can recover detailed player and match context from `ticks_bronze` via:
    - `weapon_fire_bronze.demo_id = ticks_bronze.demo_id`
    - `weapon_fire_bronze.tick = ticks_bronze.tick`
    - `weapon_fire_bronze.user_steamid = ticks_bronze.steamid`
  - This enriches shots with:
    - Full per-tick state (economy, armor, status flags, movement, inventory) at fire time.
    - Team state, round phase, and match progression.

- **Relating to projectile trajectories (`projectiles_bronze`)**:
  - While descriptors do not expose an explicit shared projectile identifier, both tables share:
    - `demo_id` and `tick`.
    - A player identifier: `user_steamid` in `weapon_fire_bronze`, `proj_owner_steamid` in `projectiles_bronze`.
  - **Pattern** (approximate association, to be validated per use case):
    - Join on:
      - `weapon_fire_bronze.demo_id = projectiles_bronze.demo_id`
      - `weapon_fire_bronze.tick = projectiles_bronze.tick`
      - `weapon_fire_bronze.user_steamid = projectiles_bronze.proj_owner_steamid`
    - Use this to correlate shots with their resulting projectiles at the same tick, checking for one-to-one vs one-to-many relationships.

- **Relating to kill outcomes (`player_death_bronze`)**:
  - `player_death_bronze` records death events with:
    - `demo_id`, `tick`
    - `attacker_steamid`, `user_steamid` (victim), `weapon`, distance, hitgroup, and damage.
  - There is no guaranteed strict one-to-one mapping between shot and death events, but you can:
    - Inner-join or window-join `weapon_fire_bronze` and `player_death_bronze` on:
      - Shared `demo_id`
      - Ticks within a small window (e.g., same tick or neighbouring ticks)
      - Matching attacker IDs (`weapon_fire_bronze.user_steamid = player_death_bronze.attacker_steamid`)
      - Matching weapon (where semantics align: `"weapon_glock"` vs `"glock"`).
  - This enables:
    - Estimating shot-to-kill efficiencies by weapon, player, and position.
    - Labeling shots as “killing”, “damaging”, or “suppression/utility” based on nearby death/hurt events.

- **Relating to grenade and utility events**:
  - Grenade throws (shots where `weapon` corresponds to grenades) can be tied to:
    - `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `decoy_started_bronze`, `decoy_detonate_bronze`, `smokegrenade_detonate_bronze`, `smokegrenade_expired_bronze`, and `inferno_expire_bronze`.
  - **Pattern**:
    - From a set of grenade shots (filtered on `weapon`), join to corresponding detonation tables using `demo_id`, a tick window around the shot, and actor identifiers (for example, attacker or thrower steam IDs where present).
    - Then join all of this back to `ticks_bronze` for full state at shot and detonation times.

**Governance & Caveats**

- Contains pseudonymous player identifiers and detailed behavioral telemetry at the event level.
- `keys_hints` report low-confidence candidate primary keys; no explicit constraints are enforced in storage.
- Join recommendations above are based on shared columns and naming and should be validated for each analytical workflow, especially when assuming one-to-one relationships between shots and downstream events.
