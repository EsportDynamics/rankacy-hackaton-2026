projectiles_bronze Data Source Publication
==========================================

_Bronze-level projectile trajectory and position table derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/projectiles_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `145`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`projectiles_bronze` records per-projectile state at individual ticks within a demo, including world coordinates, projectile type, and an owner identifier. It complements `weapon_fire_bronze` (shot-level events) and the per-player state in `ticks_bronze`, allowing analysis of projectile paths, coverage, and effectiveness over time and space.

High-level characteristics (from descriptor metadata):

- **Approximate grain (operational)**: one row per (`demo_id`, `tick`, `proj_entid`), representing a single projectile instance at a particular tick. This is inferred from the presence of `demo_id`, `tick`, and `proj_entid` plus positional fields, and should be validated before relying on it as a strict key.
- **Row count**: `2,169,347,474`
- **File count**: `86`
- **Logical size**: `12,022,253,180` bytes
- **Median rows per demo (`demo_id`)**: `146,298.5` (median rows per `demo_id` based on sampled files/demos from `stats.partition.demo_sample` with `method = "sampled_files_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `76,130,521.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Key fields** (non-exhaustive):
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): creation/ingestion timestamp (also used for partitioning).
  - `tick` (int32): time index within the demo.
  - `proj_entid` (int32): high-cardinality projectile entity identifier (flagged in `keys_hints`).
  - `proj_owner_steamid` (int64): identifier for the player who owns or launched the projectile.
  - `proj_type` (string): projectile type (for example, grenade types or other projectiles; actual labels are redacted in the sample).
  - `proj_x`, `proj_y`, `proj_z` (float32): world-space coordinates of the projectile.
  - `proj_smoke_voxel_data` (list<int32>): optional high-dimensional data for smoke volumes; empty in sampled rows.

- **Example row (abridged)**:

  - `demo_id = "[REDACTED_ID]"`
  - `proj_entid = 454`
  - `proj_owner_steamid = 76561198087936437`
  - `proj_type = "[REDACTED_ID]"` (type label)
  - `proj_x ≈ -1293.91`, `proj_y ≈ 2313.97`, `proj_z ≈ 9.16`
  - `tick = 58,952`

**Statistical Profile**

- **Spatial ranges** (from metadata):
  - `proj_x` from about `-7,791.28` to `8,195.66`.
  - `proj_y` from about `-7,377.53` to `8,252.69`.
  - `proj_z` from about `-6,352.66` to `1,681.59`.
- **Identifier ranges**:
  - `proj_entid` between `66` and `511`.
  - `proj_owner_steamid` spans a wide 64-bit range and is specifically noted as high-cardinality.
- **Temporal range**:
  - `tick` from `1` to `232,141`.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/projectiles_bronze",
      storage_options={
        # Add storage options if necessary (e.g. AWS)
      }
    )
    .filter(
      pl.col("datetime_creation") == "YYYY-MM-DD",
      pl.col("demo_id") == demo_id,
      pl.col("proj_owner_steamid") == player_id,
    )
    .collect(engine="streaming")
  ```

- **Partition pruning**:
  - ALWAYS partition by `datetime_creation` and subsequently where possible by `demo_id` to avoid scanning the full table.

**Inter-table Relationships (Core Focus)**

- **Backbone context: join to `ticks_bronze`**:
  - To recover player and match context for a projectile, join back to `ticks_bronze` using:
    - `projectiles_bronze.demo_id = ticks_bronze.demo_id`
    - `projectiles_bronze.tick = ticks_bronze.tick`
    - `projectiles_bronze.proj_owner_steamid = ticks_bronze.steamid`
  - This yields, for each projectile position, the launching player’s state (health, economy, location, team, etc.) at the same tick.

- **Alignment with `weapon_fire_bronze`**:
  - `weapon_fire_bronze` tracks shot events with:
    - `demo_id`, `tick`, `user_steamid`, `weapon`, and player position `user_X`, `user_Y`, `user_Z`.
  - While there is no explicit shared projectile ID between the two tables in the descriptors, you can:
    - Align projectiles with weapon fires by (`demo_id`, `tick`) and matching `proj_owner_steamid` with `user_steamid`.
    - Treat this as an approximate association (a projectile likely corresponds to a nearby shot in the same tick by the same player), and validate cardinality and timing assumptions for your analysis.

- **Alignment with impact/area-of-effect tables**:
  - Grenade-related tables (for example, `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `smokegrenade_detonate_bronze`, `smokegrenade_expired_bronze`, `inferno_expire_bronze`) can be used alongside `projectiles_bronze` to:
    - Study where projectiles travelled and where/when they ultimately detonated or took effect.
  - **Pattern**:
    - Join grenade detonation tables to `ticks_bronze` using (`demo_id`, `tick`, actor identifiers).
    - Join `projectiles_bronze` to the same `ticks_bronze` rows to project trajectories into the same coordinate and time frame.

- **Global relationship map**:
  - `projectiles_bronze` is one of several event tables keyed by `demo_id` and `tick` that hang off the central `ticks_bronze` state table.
  - Typical analysis “star”:
    - Center: `ticks_bronze`
    - Spokes: `weapon_fire_bronze`, `projectiles_bronze`, `player_death_bronze`, and the bomb/grenade/round event tables.

**Governance & Caveats**

- Contains pseudonymous but potentially identifying information (`proj_owner_steamid`), plus spatial trajectories and event timing.
- No explicit foreign-key constraints are declared; all relationships described above are derived from shared column names and semantics and should be validated, especially when relying on them for key-based joins.
- Because of the high row count, always avoid unfiltered full scans; consider building derived, aggregated tables (for example, per-trajectory summaries) for downstream modeling or visualization.
