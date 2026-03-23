Bronze Layer Dataset Overview
=============================

This document summarizes the bronze-level Delta Lake tables under **Bronze Level** and how they relate to each other. All tables are derived from the same game demo telemetry and are intended to be joined primarily via `demo_id`, `tick`, and role-specific player identifiers (for example `steamid`, `user_steamid`, `attacker_steamid`).

This README is a **map of relationships**; column-level details and examples live in each table's `PUBLICATION.md`.

---

High-Level Structure
--------------------

- **Core temporal spine**
  - `ticks_bronze`: per-tick player and match state; the central hub for joins.
  - `round_start_bronze`, `round_freeze_end_bronze`, `round_end_bronze`, `round_officially_ended_bronze`: define round and phase boundaries.

- **Core combat tables**
  - `weapon_fire_bronze`: one row per shot/weapon fire event.
  - `player_hurt_bronze`: one row per non-lethal damage event.
  - `player_death_bronze`: one row per lethal kill event.

- **Projectile / utility tables**
  - `projectiles_bronze`: projectile positions per tick (e.g. grenades, bullets with trajectories).
  - `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `decoy_started_bronze`, `decoy_detonate_bronze`,
    `smokegrenade_detonate_bronze`, `smokegrenade_expired_bronze`, `inferno_startburn_bronze`, `inferno_expire_bronze`:
    utility grenade and inferno lifecycles.

- **Bomb lifecycle tables**
  - `bomb_beginplant_bronze`, `bomb_planted_bronze`: plant attempts and completions.
  - `bomb_begindefuse_bronze`, `bomb_defused_bronze`: defuse attempts and completions.
  - `bomb_exploded_bronze`: bomb explosions.

- **Player meta-event tables**
  - `player_disconnect_bronze`: player disconnects (with reasons and last state).

---

Core Relationship Diagram
-------------------------

The diagram below focuses on the most important join patterns. All relationships are **logical** (no enforced foreign keys) and should be validated per workload.

```mermaid
flowchart LR
  subgraph Rounds
    RS[round_start_bronze]
    RF[round_freeze_end_bronze]
    RE[round_end_bronze]
    RO[round_officially_ended_bronze]
  end

  subgraph CoreState
    TICKS[ticks_bronze]
  end

  subgraph Combat
    WF[weapon_fire_bronze]
    PH[player_hurt_bronze]
    PD[player_death_bronze]
  end

  subgraph ProjectilesUtility
    PROJ[projectiles_bronze]
    FB[flashbang_detonate_bronze]
    HE[hegrenade_detonate_bronze]
    DEC_S[decoy_started_bronze]
    DEC_D[decoy_detonate_bronze]
    SMK_D[smokegrenade_detonate_bronze]
    SMK_E[smokegrenade_expired_bronze]
    INF_S[inferno_startburn_bronze]
    INF_E[inferno_expire_bronze]
  end

  subgraph Bombs
    BBP[bomb_beginplant_bronze]
    BP[bomb_planted_bronze]
    BBD[bomb_begindefuse_bronze]
    BD[bomb_defused_bronze]
    BX[bomb_exploded_bronze]
  end

  PDISC[player_disconnect_bronze]

  %% Rounds to core state
  RS -- demo_id, tick window --> TICKS
  RF -- demo_id, tick --> TICKS
  RE -- demo_id, tick --> TICKS
  RO -- demo_id, tick --> TICKS

  %% Core state as hub
  WF -- demo_id, tick, user_steamid ~= steamid --> TICKS
  PH -- demo_id, tick, user_steamid/attacker_steamid ~= steamid --> TICKS
  PD -- demo_id, tick, user_steamid/attacker_steamid ~= steamid --> TICKS

  PROJ -- demo_id, tick, proj_owner_steamid ~= steamid --> TICKS
  FB & HE & DEC_S & DEC_D & SMK_D & SMK_E & INF_E -- demo_id, tick, user_steamid ~= steamid --> TICKS

  BBP & BP & BBD & BD & BX -- demo_id, tick, user_steamid ~= steamid --> TICKS

  PDISC -- demo_id, tick, user_steamid ~= steamid --> TICKS

  %% Weapon/damage/kill relationships
  WF -- demo_id, near tick, user_steamid ~= attacker_steamid --> PH
  WF -- demo_id, near tick, user_steamid ~= attacker_steamid --> PD
  PH -- demo_id, tick, user_steamid ~= user_steamid --> PD

  %% Bomb lifecycle
  BBP -- demo_id, site, tick <--> BP
  BP -- demo_id, site, tick <--> BBD
  BBD -- demo_id, site, tick <--> BD
  BP -- demo_id, site, tick <--> BX

  %% Smoke & inferno lifecycles
  SMK_D -- demo_id, entityid <--> SMK_E
  DEC_S -- demo_id, entityid <--> DEC_D
  INF_S -- demo_id, entityid <--> INF_E
```

**Legend (relationship semantics)**:

- **`demo_id`**: shared across all tables; always include it in joins.
- **`tick`**:
  - Exact equality joins when aligning events with `ticks_bronze`.
  - Small windows (`near tick`) when matching causes (e.g., `weapon_fire_bronze`) to effects (`player_hurt_bronze`, detonation tables).
- **Player identifiers**:
  - `ticks_bronze.steamid` is the canonical per-tick player ID.
  - Other tables use role-specific IDs: `user_steamid`, `attacker_steamid`, `proj_owner_steamid`, etc.
  - Joins map these role-specific IDs back to `steamid`.

---

Bomb Lifecycle Diagram
----------------------

This diagram focuses on bomb-related tables and their typical temporal order within a round.

```mermaid
sequenceDiagram
  participant RS as round_start_bronze
  participant BPB as bomb_beginplant_bronze
  participant BP as bomb_planted_bronze
  participant BBD as bomb_begindefuse_bronze
  participant BD as bomb_defused_bronze
  participant BX as bomb_exploded_bronze
  participant RE as round_end_bronze

  RS->>BPB: demo_id, round, plant begin (T side)
  BPB->>BP: demo_id, site, tick (plant completes)
  BP->>BBD: demo_id, site, tick (CT starts defuse) [optional]
  BBD->>BD: demo_id, site, tick (defuse completes) [CT win path]
  BP->>BX: demo_id, site, tick (bomb explodes) [T win path]
  BD->>RE: winner = CT, reason = "bomb_defused"
  BX->>RE: winner = T, reason matches explosion reason
```

**Key join fields in the bomb lifecycle**:

- `demo_id` — match within a single demo.
- `site` — distinguish between A/B sites when present.
- `tick` — order events in time; plant begins < plant completes < defuse begins < defuse completes or explosion.
- `user_steamid` — identifies planter and defuser and allows joining back into `ticks_bronze` and combat tables.

---

Recommended Join Patterns
-------------------------

- **Enrich any event with player+match state**:
  - Start from an event table (e.g. `weapon_fire_bronze`, `player_death_bronze`, any grenade/bomb table).
  - Join to `ticks_bronze` on:
    - `demo_id`
    - `tick`
    - Role-specific ID (e.g. `user_steamid`, `attacker_steamid`, `proj_owner_steamid`) → `steamid`.

- **Assign events to rounds**:
  - Use `round_start_bronze`, `round_end_bronze`, and/or `round_officially_ended_bronze` for each `demo_id` to build [start_tick, end_tick] windows per `round`.
  - For any event row with `demo_id`, `tick`:
    - Find the round whose window contains that tick.

- **Relate shots, hits, and kills**:
  - `weapon_fire_bronze` → `player_hurt_bronze`:
    - `demo_id`, attacker steam ID, and ticks in a small window.
  - `player_hurt_bronze` → `player_death_bronze`:
    - `demo_id`, victim `user_steamid`, attacker `attacker_steamid`, and tick ordering.

- **Relate throws and utility effects**:
  - For `flashbang_detonate_bronze`, `hegrenade_detonate_bronze`, `decoy_*`, `smokegrenade_*`, `inferno_startburn_bronze`, `inferno_expire_bronze`:
    - Link back to `weapon_fire_bronze` by `demo_id`, `user_steamid`, grenade `weapon`, and near-by ticks.
    - Link to `player_hurt_bronze` / `player_death_bronze` using `demo_id`, `attacker_steamid`, and ticks around the detonation.

---

Notes and Caveats
-----------------

- **Keys are hints, not guarantees**:
  - `keys_hints` in each descriptor are sample-based and low confidence; do not assume strict uniqueness without validation.
- **Time windows vs equality**:
  - Equality joins on `tick` are appropriate when aligning to `ticks_bronze`.
  - For causal relationships (shot → hit, detonation → damage), use carefully chosen tick windows, and verify expected cardinality.
- **Entity IDs**:
  - `entityid` is reused across different demos and sometimes across different utility types; always pair with `demo_id`.
  - Within a single demo, treat (`demo_id`, `entityid`) as representing the lifecycle of a single projectile or area-of-effect object, but validate lifecycles (start/end) before building hard assumptions. 
