ticks_bronze Data Source Publication
====================================

_Bronze-level per-tick player and match state table derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/ticks_bronze`
- **Storage format**: Delta Lake (`storage_type = "delta"`)
- **Current Delta version**: `143`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`ticks_bronze` captures a very high-volume stream of per-tick player and match state. Each row contains positional information, economic state, health and armor, round context, and various counters and flags, keyed by a demo identifier and tick counter. This table is the canonical “state backbone” for reconstructing what was happening in the game world at any given moment and for joining richer, event-level tables (weapon fire, projectiles, deaths, grenades, bomb events) back to a consistent context.

High-level characteristics:

- **Row count (sampled metadata)**: `17,762,920,750` rows
- **File count**: `2,849` data files
- **Logical size**: ~`505,296,254,044` bytes (≈ 471 GB)
- **Median rows per demo (`demo_id`)**: `1,136,670.0` (median rows per `demo_id` based on sampled files/demos from `stats.partition.demo_sample` with `method = "sampled_files_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `625,492,830.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)
- **Grain (operational)**: _Appears to be one row per (`demo_id`, `tick`, `steamid`) combination, representing a single player’s state at a specific tick._ This is inferred from the presence of `demo_id`, `tick`, and `steamid` plus extensive per-player attributes and should be validated before relying on it as a hard guarantee.

**Business / Simulation Context**

From column names and sampled values, this dataset represents low-level telemetry from a team-based shooter or similar game:

- Player identifiers (`steamid`, `name`, team numbers, scores, honors).
- Economy (`balance`, `cash_earned_total`, `total_cash_spent`, `equipment_value_*`).
- Combat/utility performance (`kills_total`, `deaths_total`, `assists_total`, `headshot_kills_total`, `utility_damage_total`, `enemies_flashed_total`).
- Round and match context (match/round start and end times, win reasons and statuses, losing streaks, timeouts).
- Player state in the world (`X`, `Y`, `Z`, `velocity_*`, view angles `pitch`/`yaw`, `view_offset_*`, stance and movement flags).

Typical use cases:

- Reconstructing per-tick timelines for a player, team, or match.
- Labeling discrete events (shots, kills, grenades, bomb actions) with rich state features at the time they occurred.
- Building training datasets for agent behavior modeling or strategy analysis at the tick level.

**Data Specification**

- **Key identifiers and context fields** (non-exhaustive):
  - `demo_id` (string): logical match/demo identifier.
  - `datetime_creation` (string): ingestion or creation time, also used for partitioning.
  - `steamid` (int64): player identifier; appears in key hints and is flagged as a high-cardinality identifier.
  - `team_num` (int32): team identifier.
  - `tick` (int32): engine tick counter; grows within a demo.
  - `X`, `Y`, `Z` (float32): player world coordinates.
  - `velocity_X`, `velocity_Y`, `velocity_Z` (float32): player movement velocity components.
  - `health` (int32): player health at the tick.
  - `armor_value` (int32): armor value.
  - `balance`, `cash_earned_total`, `cash_spent_this_round`, `total_cash_spent` (int32): economy-related measures.
  - `kills_total`, `deaths_total`, `assists_total`, `headshot_kills_total`, `utility_damage_total` (int32): performance counters.
  - `round_start_time`, `round_end_count`, `round_win_status`, `round_win_reason` (mixed types): round lifecycle.
  - `inventory` (list<int32>): weapon/item identifiers currently carried.
  - Various boolean flags such as `is_alive`, `is_bomb_planted`, `is_freeze_period`, `is_warmup_period`, `has_buy_zone`, `has_defuser`, `has_helmet`.

- **Example row (abridged)**:

  A sample row includes:

  - `demo_id = "[REDACTED_ID]"`, `tick = 1`
  - `steamid = 7656...6321`, `name = "Azazel"`, `team_num = 3`
  - `X ≈ 334.37`, `Y ≈ 2433.73`, `Z ≈ -120.36`
  - `health = 100`, `balance = 16000`, `equipment_value_this_round = 0`
  - `kills_total = 0`, `deaths_total = 0`, `assists_total = 0`
  - `in_buy_zone = true`, `is_alive = true`, `is_matchmaking = true`
  - Inventory and weapon details (`inventory`, `item_def_idx`, `active_weapon_ammo`, `active_weapon_original_owner`)

This pattern repeats for multiple players within the same `demo_id` and tick, as well as across ticks.

**Statistical Profile**

From metadata and sampled statistics:

- **Volume**:
  - Rows: `17,762,920,750`
  - Files: `2,849`
  - Bytes: `505,296,254,044`
- **Ranges and distribution examples**:
  - `tick`: min `1`, max `233,646` (global metadata).
  - Player coordinates:
    - `X` from about `-776.85` to `830.10`.
    - `Y` from about `-834.41` to `2,480.55`.
    - `Z` from about `-121.08` to `126.28`.
  - Player rank-related fields (`rank`, `rank_if_loss`, `rank_if_tie`, `rank_if_win`) span wide integer ranges.
  - Economy:
    - `balance` typically between `14,200` and `16,000` in the sample.
    - `cash_earned_total` and `total_cash_spent` are often `0` in early ticks but can be large over a full match.
- **Completeness**:
  - Many fields are nullable and may be sparsely populated depending on tick context (for example, damage-related columns when no damage occurred).
  - The descriptor reports `missingness_sample` as empty, so null patterns should be inferred directly from query-level profiling for specific analyses.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/ticks_bronze",
      storage_options={
        # Add storage options if necessary (e.g. AWS)
      }
    )
    .filter(
      pl.col("datetime_creation") == "YYYY-MM-DD",
      pl.col("demo_id") == demo_id,
      pl.col("steamid") == player_id,
    )
    .collect(engine="streaming")
  ```

- **Partition pruning**:
  - ALWAYS partition by `datetime_creation` and subsequently where possible by `demo_id` to avoid scanning the full table.

**Inter-table Relationships (Core Focus)**

The `ticks_bronze` table is the central hub for relating all other bronze-level event tables:

- **Temporal spine for events**:
  - Most event tables (for example `weapon_fire_bronze`, `projectiles_bronze`, `player_death_bronze`, grenade and bomb event tables) include a `demo_id` and `tick` column.
  - **Pattern**: use (`demo_id`, `tick`) as the temporal join key to align an event with the corresponding world state row(s) in `ticks_bronze`.

- **Linking players across tables**:
  - In `ticks_bronze` the player identifier is `steamid`.
  - Other tables use role-specific identifiers such as:
    - `weapon_fire_bronze.user_steamid`
    - `projectiles_bronze.proj_owner_steamid`
    - `player_death_bronze.user_steamid`, `player_death_bronze.attacker_steamid`, and optionally `assister_steamid`.
  - **Pattern**:
    - Join on `demo_id` and `tick` and map role-specific IDs back to `ticks_bronze.steamid`, for example:

      - Shot-centric join:
        - `weapon_fire_bronze` → `ticks_bronze` on:
          - `weapon_fire_bronze.demo_id = ticks_bronze.demo_id`
          - `weapon_fire_bronze.tick = ticks_bronze.tick`
          - `weapon_fire_bronze.user_steamid = ticks_bronze.steamid`

      - Projectile-centric join:
        - `projectiles_bronze` → `ticks_bronze` on:
          - `projectiles_bronze.demo_id = ticks_bronze.demo_id`
          - `projectiles_bronze.tick = ticks_bronze.tick`
          - `projectiles_bronze.proj_owner_steamid = ticks_bronze.steamid`

      - Death-centric join:
        - `player_death_bronze` → `ticks_bronze` twice, once for victim and once for attacker:
          - Victim: `player_death_bronze.user_steamid = ticks_bronze.steamid`
          - Attacker: `player_death_bronze.attacker_steamid = ticks_bronze.steamid`
          - Both also constrained by shared `demo_id` and `tick`.

  - These join patterns are **schema-consistent** with the descriptors but not enforced as declared foreign keys; you should validate them for your specific analysis (for example by checking for duplicate keys and join cardinality).

- **Relating to round-level tables**:
  - Round lifecycle tables such as `round_start_bronze`, `round_end_bronze`, `round_freeze_end_bronze`, and `round_officially_ended_bronze` use `demo_id` and `tick` to mark important points in time.
  - Joining them to `ticks_bronze` on (`demo_id`, `tick`) lets you:
    - Attach a “round phase” label to each tick.
    - Slice continuous player timelines by round, side, or phase.

- **Bomb and grenade events**:
  - Bomb event tables (`bomb_planted_bronze`, `bomb_exploded_bronze`, `bomb_defused_bronze`, `bomb_beginplant_bronze`, `bomb_begindefuse_bronze`) can be joined to `ticks_bronze` using `demo_id` and `tick`, plus actor IDs (for example, planter/defuser steam IDs) where present.
  - Grenade event tables (`flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `decoy_started_bronze`, `decoy_detonate_bronze`, `smokegrenade_detonate_bronze`, `smokegrenade_expired_bronze`, `inferno_expire_bronze`) likewise key off `demo_id` and `tick` and may carry attacker or thrower identifiers.
  - **Usage pattern**:
    - Treat `ticks_bronze` as the base table and left-join event tables onto it when you want a dense timeline, or start from sparse event tables and right/inner join back to `ticks_bronze` when you only care about specific events.

**Governance, Sensitivity, and Caveats**

- **Sensitivity**:
  - Contains pseudonymous player identifiers (`steamid`, `name`) and rich behavioral telemetry.
  - The descriptor does not explicitly classify sensitivity; for governance you should treat identifiers as at least **Internal** and possibly **PII-like** depending on your organizational policy.
- **Retention and lineage**:
  - Delta metadata shows log and deleted file retention configured to `interval 3 days`, indicating active vacuuming of obsolete files.
  - Upstream systems are not explicitly documented; lineage is inferred only from Delta history and storage location.
- **Caveats**:
  - Keys are **not declared**; primary keys in `keys_hints` are based on samples with low confidence.
  - Many statistical ranges are sample- or metadata-derived; exhaustive profiling should be done for production-quality modeling.
  - Because the table is extremely large, _always_ rely on predicate, projection, and partition pruning, and consider materializing downsampled or aggregated derivatives for heavy analytical workloads.

**Appendix: Data Preview**

The descriptor includes 5 fully-populated sample rows showing realistic combinations of:

- Player identity (`steamid`, `name`, `team_num`, color).
- Position and movement (`X`, `Y`, `Z`, `velocity_*`, `view_offset_*`, `yaw`, `pitch`).
- Economy and progression metrics (`balance`, `cash_*`, `equipment_value_*`, `score`, `rounds_played_this_phase`).
- Combat/utility state (`kills_total`, `headshot_kills_total`, `enemies_flashed_total`, `utility_damage_total`).
- Round and match flags (`is_warmup_period`, `is_game_restart?`, `round_in_progress`, `round_win_status`).

For full detail, refer to `dataset_descriptor.json` in the same directory and use the join patterns above as the primary way to relate `ticks_bronze` to the rest of the bronze-layer tables.
