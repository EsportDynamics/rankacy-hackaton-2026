round_end_bronze Data Source Publication
========================================

_Bronze-level round end events derived from game demo telemetry._

**Storage & Identity**

- **Physical location**: `/storage1/public/delta_tables/bronze/round_end_bronze`
- **Storage format**: Delta Lake
- **Current Delta version**: `118`
- **Partitioning**: `datetime_creation`

**Executive Summary**

`round_end_bronze` records the “round end” signal for each round, including the winner and the reason (e.g. `bomb_defused`, `t_killed`, `ct_killed`, `time_ran_out`). It defines one of the key temporal landmarks for rounds and, combined with `round_start_bronze`, `round_officially_ended_bronze`, and event tables, allows robust round-level outcome analysis.

From descriptor metadata:

- **Grain**: one row per (`demo_id`, `round`) with a `tick` and outcome fields.
- **Row count**: `293,916`
- **File count**: `29`
- **Logical size**: `2,001,974` bytes
- **Median rows per demo (`demo_id`)**: `20.0` (full-table median based on `stats.partition.demo_sample` with `method = "full_table_demo_counts"`)
- **Typical rows per `datetime_creation` partition**: median of `10,354.0` rows per partition (from `stats.partition.median_rows_per_partition.datetime_creation`)

**Data Specification**

- **Fields**:
  - `demo_id` (string): demo/match identifier.
  - `datetime_creation` (string): ingestion timestamp and partition key.
  - `tick` (int32): tick near or at the end of the round.
  - `round` (int32): round index.
  - `winner` (string): `"CT"` or `"T"`.
  - `reason` (string): textual reason code such as `"t_killed"`, `"ct_killed"`, `"bomb_defused"`, `"time_ran_out"`.

**Access & Usage Patterns**

_These patterns assume you have access to the Delta Lake path and compatible libraries._

- **Delta Lake + Polars** (pattern only; adjust for your environment):

  ```python
  import polars as pl

  df = pl.scan_delta(
      "/storage1/public/delta_tables/bronze/round_end_bronze",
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

- **Round outcome and boundaries**:
  - Paired with `round_start_bronze`:
    - `round_start_bronze.tick` marks the logical start.
    - `round_end_bronze.tick` marks the point at which a winner and reason are determined.
  - `round_officially_ended_bronze` may provide a later, “official” termination tick (e.g., after scoreboard animations).

- **Mapping bomb events to reasons**:
  - For bomb-related rounds:
    - `reason = "bomb_defused"` should align with presence of `bomb_planted_bronze` and `bomb_defused_bronze` events for the same `demo_id` and `round`.
    - Rounds where the bomb explodes should have `reason` values consistent with an explosion and corresponding `bomb_exploded_bronze` records.
  - **Join pattern**:
    - Match on `demo_id` and `round` (or align via `tick` windows) to attribute each round’s outcome to specific bomb lifecycle events.

- **Combining with combat tables**:
  - Rounds ending with `"t_killed"` or `"ct_killed"`:
    - Join to `player_death_bronze` and `player_hurt_bronze` where:
      - `demo_id` matches.
      - Their `tick` values fall within the round’s [start, end] window.
    - This allows quantifying:
      - Which team achieved the final elimination.
      - How damage was distributed before the round-ending kill(s).

- **Relationship to `ticks_bronze`**:
  - `ticks_bronze` contains per-tick state across the entire match.
  - For each row in `round_end_bronze`, you can:
    - Join to the tick-level state to snapshot scoreboard-like information and map control at `tick`.
    - Use this to compute features such as “economy at end of round”, “players alive at end of round”, and “positions of surviving players”.

**Governance & Caveats**

- Contains only demo-level identifiers and round outcomes; sensitivity arises when joined with player-level tables.
- `reason` strings are engine-defined; avoid inventing new categories and instead handle them as categorical labels from the source.

