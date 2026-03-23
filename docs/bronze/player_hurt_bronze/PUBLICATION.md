player_hurt_bronze Data Source Publication
==========================================

_Bronze-level non-lethal damage events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/player_hurt_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`player_hurt_bronze` records individual “hurt” events where a player takes damage but is not necessarily killed at that instant. Each row ties together victim and attacker states, positions, damage amounts, armor and health changes, and weapon used. This table is a key component for modeling combat interactions, understanding utility damage, and is highly complementary to `player_death_bronze`, `weapon_fire_bronze`, `hegrenade_detonate_bronze`, `inferno_expire_bronze`, and `ticks_bronze`.

From descriptor metadata:

- **Approximate grain (operational)**: one row per damage tick for a given (`demo_id`, `tick`, victim `user_steamid`, attacker `attacker_steamid`). Multiple rows can occur within the same tick if multiple players are damaged.
- **Row count**: `8,543,491`
- **File count**: `29`
- **Logical size**: `532,403,213` bytes
- **Median rows per demo (`demo_id`)**: `593.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `301,222.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Victim fields**:
  - `user_steamid` (int64): victim player ID.
  - `user_team_num` (int32): victim team.
  - `user_X`, `user_Y`, `user_Z` (float32): victim’s coordinates at damage time.
  - `user_yaw`, `user_pitch` (float32): victim orientation.
  - `user_health` (int32): victim health **before** or **after** damage (interpretation depends on upstream engine; use `health` alongside `dmg_health` for before/after).
  - `health` (int32): alternate snapshot field reflecting victim health in the sample.
  - `armor` (int32), `user_item_def_idx` (int32), `user_active_weapon_ammo` (int32).
  - `user_inventory` (list<int32>), `user_flash_duration` (float32), `user_is_in_reload` (bool).

- **Attacker fields**:
  - `attacker_steamid` (int64): attacker player ID.
  - `attacker_team_num` (int32).
  - `attacker_X`, `attacker_Y`, `attacker_Z` (float32): attacker coordinates.
  - `attacker_yaw`, `attacker_pitch` (float32): attacker view angles.
  - `attacker_health` (int32), `attacker_item_def_idx` (int32), `attacker_active_weapon_ammo` (int32).
  - `attacker_inventory` (list<int32>), `attacker_flash_duration` (float32), `attacker_is_in_reload` (bool).

- **Damage fields**:
  - `dmg_health` (int32): damage to health in this event.
  - `dmg_armor` (int32): damage absorbed by armor.
  - `weapon` (string): weapon name (e.g. `"m4a1"`, `"mp9"`, or grenade identifiers).
  - `hitgroup` (int32): hit location (e.g. head, torso, legs), typically engine-specific codes.

- **Shared context**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): damage tick index within demo.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/player_hurt_bronze",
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

- **Relationship to `player_death_bronze`**:
  - `player_death_bronze` includes lethal events; `player_hurt_bronze` includes non-lethal damage.
  - **Usage pattern**:
    - For each death in `player_death_bronze`:
      - Aggregate preceding `player_hurt_bronze` rows with:
        - Same `demo_id`
        - Victim `user_steamid` matching `player_death_bronze.user_steamid`
        - Attacker `attacker_steamid` matching `player_death_bronze.attacker_steamid`
        - `tick` less than or equal to the death tick
    - This reconstructs full damage histories leading to kills (who softened whom and when).

- **Relationship to `weapon_fire_bronze`**:
  - Weapon fires produce potential hits; hurt events record realized hits.
  - To associate shots and damage:
    - Join or window on:
      - Shared `demo_id`
      - Close `tick` values (same or neighbouring ticks, depending on engine tick granularity).
      - Matching attacker:
        - `weapon_fire_bronze.user_steamid = player_hurt_bronze.attacker_steamid`
      - Matching weapon (e.g. `"weapon_m4a1"` vs `"m4a1"` semantics).
  - This enables:
    - Per-shot hit probability, headshot rate, and damage-per-shot metrics for each weapon/player.

- **Relationship to grenade and fire tables**:
  - For explosive and fire damage:
    - `hegrenade_detonate_bronze`: HE grenades.
    - `inferno_expire_bronze`: molotov/fire lifetime.
    - `flashbang_detonate_bronze`: flashbangs (for blind-followed-by-damage analysis).
  - **Association pattern**:
    - For each grenade/fire detonation:
      - Match `player_hurt_bronze` rows with:
        - Same `demo_id`
        - `attacker_steamid` equal to grenade thrower.
        - `tick` within a narrow window around the detonation tick.
        - `weapon` corresponding to the grenade/fire type in question.

- **Context from `ticks_bronze`**:
  - Join via:
    - `player_hurt_bronze.demo_id = ticks_bronze.demo_id`
    - `player_hurt_bronze.tick = ticks_bronze.tick`
    - For victim context: `player_hurt_bronze.user_steamid = ticks_bronze.steamid`
    - For attacker context: `player_hurt_bronze.attacker_steamid = ticks_bronze.steamid`
  - This supports:
    - Building rich combat features (movement, economy, previous damage) at the moment of each hurt.
    - Analyzing how position and state impact damage exchanges.

**Governance & Caveats**

- Contains detailed combat telemetry and persistent player identifiers; treat as sensitive and consider anonymization or aggregation when sharing.
- High event volume and lack of explicit foreign keys means relationships to `weapon_fire_bronze`, `hegrenade_detonate_bronze`, etc. should be verified statistically (for example via latency windows and expected cardinality).

