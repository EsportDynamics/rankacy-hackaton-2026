player_death_bronze Data Source Publication
===========================================

_Bronze-level player death (kill) event table derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/player_death_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`player_death_bronze` records individual death events, capturing detailed information about the victim, attacker, optional assister, damage, hitgroup, headshot flags, distances, and associated weapon identifiers. It is the canonical source for kill events and is intended to be joined with `weapon_fire_bronze` (shots), `ticks_bronze` (per-tick state), and other bronze tables to understand how kills arise from specific actions and contexts.

From descriptor metadata:

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `user_steamid`, `attacker_steamid`) combination; this is inferred from the presence of these fields plus kill-specific attributes and should be validated before being used as a hard key.
- **Row count**: `2,136,001`
- **File count**: `29`
- **Logical size**: `192,948,750` bytes
- **Median rows per demo (`demo_id`)**: `149.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `75,263.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Core fields** (non-exhaustive):
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): creation/ingestion timestamp and partition key.
  - `tick` (int32): tick at which the death was registered.
  - Victim:
    - `user_steamid` (int64): victim player ID (high-cardinality, noted in quality notes).
    - `user_team_num` (int32), `user_X`, `user_Y`, `user_Z` (float32): victim team and position.
    - `user_health` (int32), `user_item_def_idx` (int32), `user_active_weapon_ammo` (int32).
  - Attacker:
    - `attacker_steamid` (int64): attacker player ID.
    - `attacker_team_num` (int32), `attacker_X`, `attacker_Y`, `attacker_Z` (float32).
    - `attacker_health` (int32), `attacker_item_def_idx` (int32), `attacker_active_weapon_ammo` (int32).
    - `attacker_yaw`, `attacker_pitch` (float32).
  - Optional assister:
    - `assister_steamid` (int64), `assister_team_num` (int32), `assister_X/Y/Z`, `assistedflash` (bool).
  - Combat outcome:
    - `dmg_health`, `dmg_armor` (int32).
    - `headshot` (bool), `hitgroup` (int32), `distance` (float32).
    - `thrusmoke`, `noscope`, `attackerblind`, `attackerinair` (bool).
  - Weapon identifiers:
    - `weapon` (string, e.g. `"glock"`, `"usp_silencer"`).
    - `weapon_itemid` (string), `weapon_fauxitemid` (string), `weapon_originalowner_xuid` (string).

- **Example row (abridged)**:

  - `demo_id = "[REDACTED_ID]"`, `tick = 2,740`
  - Victim: `user_steamid = 76561199054598232`, `user_team_num = 3`, `user_X ≈ -1,770.97`, `user_Y ≈ 1,814.03`, `user_Z ≈ 79.03`, `user_health = 87`
  - Attacker: `attacker_steamid = 76561198269236370`, `attacker_team_num = 2`, `attacker_X ≈ -1,758.17`, `attacker_Y ≈ 2,089.03`, `attacker_Z ≈ -4.68`, `attacker_health = 55`
  - Outcome: `dmg_health = 109`, `headshot = true`, `distance ≈ 7.31`, `hitgroup = 1`
  - Weapon: `weapon = "glock"`, `weapon_itemid = "41271719480"`

- **Filtering suggestions**:
  - Filter by `demo_id` and tick ranges to narrow to specific matches or time windows.
  - Filter by `weapon`, `headshot`, `hitgroup`, or `thrusmoke` for specific pattern analysis.
  - Filter by `user_team_num`/`attacker_team_num` to analyze team-vs-team dynamics.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/player_death_bronze",
      storage_options={
        # Add storage options if necessary (e.g. AWS)
      }
    )
    .filter(
      pl.col("datetime_creation") == "YYYY-MM-DD",
      pl.col("demo_id") == demo_id,
      # pl.col("weapon") == "ak47"  # optional: filter by weapon, headshot,
    )
    .collect(engine="streaming")
  ```

- **Partition pruning**:
  - ALWAYS partition by `datetime_creation` and subsequently where possible by `demo_id` to avoid scanning the full table.

**Inter-table Relationships (Core Focus)**

- **Kill context from `ticks_bronze`**:
  - To contextualize each kill with full per-tick state for victim and attacker:
    - Join victim context:
      - `player_death_bronze.demo_id = ticks_bronze.demo_id`
      - `player_death_bronze.tick = ticks_bronze.tick`
      - `player_death_bronze.user_steamid = ticks_bronze.steamid`
    - Join attacker context:
      - `player_death_bronze.demo_id = ticks_bronze.demo_id`
      - `player_death_bronze.tick = ticks_bronze.tick`
      - `player_death_bronze.attacker_steamid = ticks_bronze.steamid`
  - This yields, for each death:
    - The complete state of both players (economy, movement, previous performance, etc.) at kill time.
    - The broader state of the round and match via `ticks_bronze`.

- **Relating kills to shots (`weapon_fire_bronze`)**:
  - For a given death event, find candidate shots that produced it by joining or windowing on:
    - `demo_id` in common.
    - Tick proximity between `player_death_bronze.tick` and `weapon_fire_bronze.tick`.
    - Attacker identity:
      - `player_death_bronze.attacker_steamid = weapon_fire_bronze.user_steamid`
    - Weapon semantics:
      - `player_death_bronze.weapon` should correspond to `weapon_fire_bronze.weapon` (allowing for naming differences such as `"glock"` vs `"weapon_glock"`).
  - This relationship is not guaranteed to be strictly one-to-one; validate using event counts and timing windows for your specific analysis.

- **Relating kills to projectile trajectories (`projectiles_bronze`)**:
  - When kills result from projectile arcs (for example, grenades or other projectiles), you can:
    - Join `player_death_bronze` → `ticks_bronze` as above.
    - Join `projectiles_bronze` → `ticks_bronze` via (`demo_id`, `tick`, `proj_owner_steamid` ↔ `steamid`).
  - Then, within the joined context, analyze:
    - How projectile positions (`proj_x`, `proj_y`, `proj_z`) at or near kill time relate to victim and attacker positions and `distance`.

- **Integration with other event tables**:
  - Combine with:
    - `player_hurt_bronze` for sub-lethal damage events leading up to a kill.
    - Bomb and round tables to see whether kills occur during plants, defuses, or key round transitions.
  - All of these can be coordinated through shared keys in `ticks_bronze` (`demo_id`, `tick`, `steamid` or role-specific IDs).

**Governance & Caveats**

- Contains strongly identifying behavioral telemetry linked to persistent player identifiers (`user_steamid`, `attacker_steamid`, `assister_steamid`).
- `keys_hints` report low-confidence candidate keys; no foreign-key constraints are enforced in storage.
- Joins described above rely on schema-level consistency and event semantics and should be validated (for example, check for duplicate joins, missing matches, and expected cardinality) before being embedded into production pipelines.
