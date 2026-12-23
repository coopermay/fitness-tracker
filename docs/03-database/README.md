# Database overview

Lift Tracker stores everything in **PostgreSQL 16**: nine application tables plus Alembic's bookkeeping table. Every table that holds someone's data has a `user_id`, so each login has its own muscle groups, lifts, machines, sets, split and settings. This page shows how they relate and the conventions they share. Column-by-column detail is in [Tables](tables.md).

---

## Entity-relationship diagram

```mermaid
erDiagram
    USERS ||--o{ LOGIN_SESSIONS : "logged in as"
    USERS ||--|| SETTINGS : "has"
    USERS ||--o{ GYMS : "owns"
    USERS ||--o{ MUSCLE_GROUPS : "owns"
    GYMS ||--o{ MACHINES : "has"
    MUSCLE_GROUPS ||--o{ LIFTS : "contains"
    MUSCLE_GROUPS ||--o{ SPLIT_DAYS : "scheduled on"
    LIFTS ||--o{ SETS : "logged as"
    MACHINES |o--o{ SETS : "used for"

    USERS {
        int id PK
        varchar username "unique on lower(trim(username))"
        varchar password_hash "scrypt"
        timestamptz created_at "default now()"
    }
    LOGIN_SESSIONS {
        int id PK
        int user_id FK
        varchar token_hash "SHA-256 of the cookie token, unique"
        timestamptz created_at "default now()"
        timestamptz expires_at "login + 365 days"
        timestamptz approved_at "null while waiting"
        varchar approval_token_hash "SHA-256 of the emailed link token"
        timestamptz approval_expires_at "login + 15 minutes"
        varchar user_agent "for the email"
        varchar ip_address "for the email"
    }
    GYMS {
        int id PK
        int user_id FK
        varchar name "unique per user"
        boolean archived "default false"
        timestamptz created_at "default now()"
    }
    MUSCLE_GROUPS {
        int id PK
        int user_id FK
        varchar name "unique per user"
        boolean archived "default false"
        timestamptz created_at "default now()"
    }
    LIFTS {
        int id PK
        int user_id FK
        varchar name "unique per muscle group"
        boolean archived "default false"
        timestamptz created_at "default now()"
        int muscle_group_id FK "required"
        int strength_machine_id FK "nullable, relative strength"
        int_array also_works_ids "other muscle groups, default empty"
    }
    MACHINES {
        int id PK
        int user_id FK
        varchar name "unique per gym"
        boolean archived "default false"
        timestamptz created_at "default now()"
        int gym_id FK "required"
    }
    SETS {
        int id PK
        int user_id FK
        int lift_id FK "required, indexed"
        int machine_id FK "nullable, indexed"
        numeric weight_value "NUMERIC 7,2 and >= 0"
        weight_unit weight_unit "lbs, kg or plates"
        int reps "> 0"
        boolean approximate "default false"
        date performed_on "nullable"
        varchar notes "nullable"
        timestamptz created_at "default now()"
        timestamptz updated_at "now(), bumped on update"
    }
    SETTINGS {
        int user_id PK, FK
        weight_unit default_unit "default lbs"
        theme_base theme_base "default system"
        theme_accent theme_accent "default blue"
        int rep_range_min "default 6"
        int rep_range_max "default 8"
        sex sex "nullable"
        date birth_date "nullable"
        numeric height_cm "nullable"
        numeric weight_kg "nullable"
        activity_level activity_level "default moderate"
        body_units body_units "default imperial"
    }
    SPLIT_DAYS {
        int weekday PK "0 = Monday ... 6 = Sunday"
        int user_id FK
        int muscle_group_id PK, FK
    }
```

- `USERS` → everything: each user has one settings row and their own gyms, muscle groups and (through them) lifts, machines, sets and split. `lifts`, `machines`, `sets` and `split_days` also carry `user_id` directly (lines left out to keep the diagram readable), so every query can filter with one `WHERE user_id = …`.
- `USERS` → `LOGIN_SESSIONS`: one row per device that logged in, pending until the owner approves it.
- `GYMS` → `MACHINES`: every machine belongs to exactly one gym.
- `MUSCLE_GROUPS` → `LIFTS`: every lift belongs to exactly one muscle group.
- `LIFTS` → `SETS`: every set is for exactly one lift.
- `MACHINES` → `SETS`: a set has **zero or one** machine (`machine_id` is nullable).
- `MUSCLE_GROUPS` → `SPLIT_DAYS`: a muscle group can be scheduled on any number of weekdays.
- `SETTINGS` stands alone: exactly one row.
- Not shown: `alembic_version` (Alembic's record of which migration the database is at).

---

## Tables at a glance

| Table | Rows represent | Model class | Created in migration |
| --- | --- | --- | --- |
| [`users`](tables.md#users) | A login | `User` | `0007_users` |
| [`login_sessions`](tables.md#login_sessions) | A device that logged in (pending or approved) | `LoginSession` | `0007_users` (approval columns in `0008_login_approval`) |
| [`gyms`](tables.md#gyms) | A place you train | `Gym` | `0001_initial_schema` |
| [`muscle_groups`](tables.md#muscle_groups) | A Home-screen category | `MuscleGroup` | `0001_initial_schema` |
| [`lifts`](tables.md#lifts) | An exercise | `Lift` | `0001_initial_schema` |
| [`machines`](tables.md#machines) | A piece of equipment | `Machine` | `0001_initial_schema` |
| [`sets`](tables.md#sets) | One logged set | `WorkoutSet` | `0001_initial_schema` |
| [`settings`](tables.md#settings) | One user's settings (one row per user) | `Settings` | `0001_initial_schema` |
| [`split_days`](tables.md#split_days) | One muscle group on one weekday | `SplitDay` | `0002_split_days` |
| [`alembic_version`](tables.md#alembic_version) | Current migration revision | — | Alembic itself |

Model classes are defined in [`backend/app/models.py`](../../backend/app/models.py) (see [Core modules → models.py](../04-backend/core-modules.md#modelspy)).

---

## Conventions

### Metadata columns
`gyms`, `muscle_groups`, `lifts` and `machines` all share five columns from the `MetadataBase` class:

| Column | Type | Rule |
| --- | --- | --- |
| `id` | `integer` (serial) | Primary key |
| `user_id` | `integer` | → `users.id`. The owner. |
| `name` | `varchar(100)` | Stored **trimmed** but with original casing. Unique on `lower(trim(name))` within scope (per user for gyms and muscle groups, per muscle group for lifts, per gym for machines). |
| `archived` | `boolean` | Default `false`. Archived rows are hidden from lists but never deleted. |
| `created_at` | `timestamptz` | Set by the database (`now()`) |

### Naming
| Prefix | Kind | Example |
| --- | --- | --- |
| `uq_` | Unique (expression) index | `uq_lifts_muscle_group_name` |
| `ck_` | Check constraint | `ck_sets_reps_positive` |
| `ix_` | Plain index (generated by SQLAlchemy for `index=True`) | `ix_sets_lift_id` |
| `*_pkey`, `*_fkey` | Postgres default names for primary/foreign keys | `sets_lift_id_fkey` |

### Enum type
`weight_unit` is a Postgres `ENUM ('lbs', 'kg', 'plates')`, shared by `sets.weight_unit` and `settings.default_unit`. Adding a unit means an `ALTER TYPE weight_unit ADD VALUE …` migration.

### Time
- `date` columns (`performed_on`) hold plain calendar dates with no timezone.
- `timestamptz` columns are stored in UTC. Postgres's `now()` fills them in.
- `sets.updated_at` is refreshed by SQLAlchemy's `onupdate=func.now()` whenever the ORM updates a set. Raw SQL updates don't touch it.

### Deletion semantics
- Foreign keys have **no `ON DELETE` action** (the default, `NO ACTION`). Trying to delete a lift that has sets fails. That's intentional, since metadata is archived, never deleted.
- Only `sets` rows are deleted in normal use (`DELETE /api/sets/{id}`).
- `split_days` rows are deleted and re-inserted whenever the split is saved.

### What the database enforces (vs the app)
| Rule | Database | API | Frontend |
| --- | --- | --- | --- |
| Unique names per scope (case/space-insensitive) | ✅ unique index | ✅ returns existing / 409 | — |
| `reps > 0` | ✅ check | ✅ `gt=0` | ✅ form validation |
| `weight_value >= 0`, max 2 decimals | ✅ check + `NUMERIC(7,2)` | ✅ `ge=0`, `decimal_places=2` | ✅ regex |
| Unit is lbs/kg/plates | ✅ enum | ✅ enum | ✅ segmented control |
| One settings row per user | ✅ primary key `user_id` | — | — |
| Weekday 0–6 | ✅ check | ✅ `ge=0, le=6` | ✅ fixed list |
| Ids exist | ✅ foreign keys | ✅ `get_or_404` → 404 | — |
| Rows belong to the logged-in user | — | ✅ `get_or_404(..., user.id)` and `WHERE user_id` → 404 | — |

---

## Connecting with psql

```bash
docker compose exec db psql -U lifts -d lifts
```

| Command | Does |
| --- | --- |
| `\dt` | List tables |
| `\d sets` | Describe a table (columns, indexes, constraints) |
| `\dT+ weight_unit` | Show the enum's values |
| `\q` | Quit |

End every SQL statement with `;`. If the prompt changes from `lifts=#` to `lifts-#`, psql is waiting for the rest of a statement.

### Useful queries

```sql
-- Row counts
SELECT (SELECT count(*) FROM muscle_groups) AS groups,
       (SELECT count(*) FROM lifts)         AS lifts,
       (SELECT count(*) FROM machines)      AS machines,
       (SELECT count(*) FROM sets)          AS sets;

-- One lift's sets, with machine names, newest first
SELECT s.id, m.name AS machine, s.weight_value, s.weight_unit, s.reps, s.approximate, s.performed_on
FROM sets s
JOIN lifts l ON l.id = s.lift_id
LEFT JOIN machines m ON m.id = s.machine_id
WHERE l.name = 'Bench'
ORDER BY s.performed_on DESC NULLS LAST, s.id DESC;

-- The weekly split, readable
SELECT sd.weekday, mg.name
FROM split_days sd JOIN muscle_groups mg ON mg.id = sd.muscle_group_id
ORDER BY sd.weekday, mg.name;

-- Archived items
SELECT 'lift' AS kind, name FROM lifts WHERE archived
UNION ALL SELECT 'machine', name FROM machines WHERE archived
UNION ALL SELECT 'muscle group', name FROM muscle_groups WHERE archived;

-- Which migration is applied
SELECT * FROM alembic_version;
```

### Databases in the container
| Database | Used by |
| --- | --- |
| `lifts` | The app (dev servers and the Docker stack) |
| `lifts_test` | pytest (created automatically, rebuilt on every test run) |
| `postgres` | Postgres's default maintenance database. The test suite connects to it to create `lifts_test`. |
