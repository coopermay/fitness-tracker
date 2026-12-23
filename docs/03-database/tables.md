# Tables

Every table, column, constraint and index in the database, with the SQLModel class that defines it and the code that reads or writes it. Relationships are drawn in the [ER diagram](README.md#entity-relationship-diagram).

Source of truth: [`backend/app/models.py`](../../backend/app/models.py) and the migrations in [`backend/migrations/versions/`](../../backend/migrations/versions/).

**Every table that holds someone's data has a `user_id`** (→ `users.id`, added in `0007_users`, with the foreign key `<table>_user_id_fkey` and the index `ix_<table>_user_id`). The API only reads and writes the logged-in user's rows. Someone else's id behaves exactly like an id that doesn't exist (404). See [Logins](../05-api/auth.md).

---

## users

A login. Migration `0007_users` creates the owner (id 1, blank username and password) and gives them all data that existed before logins. More users come from [`scripts/create_user.py`](../../backend/scripts/create_user.py).

**Model:** `User(SQLModel, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `username` | `varchar(100)` | no | — | Trimmed. May be blank (the owner's is). |
| `password_hash` | `varchar` | no | — | `scrypt$<salt hex>$<hash hex>` from `app.auth.hash_password` |
| `created_at` | `timestamptz` | no | `now()` | |

| Constraint / index | Definition |
| --- | --- |
| `users_pkey` | `PRIMARY KEY (id)` |
| `uq_users_username` | `UNIQUE INDEX ON users (lower(trim(username)))`. So "Mom" and "mom" are the same login. |

**Referenced by:** `user_id` in every other table except `alembic_version`
**Written by:** migration `0007_users`, `scripts/create_user.py`
**Read by:** `POST /api/auth/login`, every logged-in request (through `login_sessions`)

---

## login_sessions

One device that logged in. The browser's `lift_session` cookie holds a random token. Only its SHA-256 hash is stored, so a database backup can't be used to log in. A new row is **pending** (`approved_at` null) until the owner opens the emailed link and approves it; only approved rows let a device use the app.

**Model:** `LoginSession(SQLModel, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `user_id` | `integer` | no | — | → `users.id`, indexed |
| `token_hash` | `varchar(64)` | no | — | Hex SHA-256 of the cookie's token. Unique. |
| `created_at` | `timestamptz` | no | `now()` | |
| `expires_at` | `timestamptz` | no | — | 365 days after login. Expired rows are ignored (not deleted). |
| `approved_at` | `timestamptz` | yes | `NULL` | Null while waiting for approval (added in `0008_login_approval`, like the columns below) |
| `approval_token_hash` | `varchar(64)` | yes | `NULL` | Hex SHA-256 of the emailed link's token. Unique. Kept after approval so the link can show "Approved". |
| `approval_expires_at` | `timestamptz` | yes | `NULL` | 15 minutes after login. A pending login past this can't be approved and is treated as logged out. |
| `user_agent` | `varchar(500)` | yes | `NULL` | The browser's User-Agent, for the device name in the email |
| `ip_address` | `varchar(64)` | yes | `NULL` | First `X-Forwarded-For` entry, for the email |

| Constraint / index | Definition |
| --- | --- |
| `login_sessions_token_hash_key` | `UNIQUE (token_hash)` |
| `login_sessions_approval_token_hash_key` | `UNIQUE (approval_token_hash)` |
| `ix_login_sessions_user_id` | `INDEX ON login_sessions (user_id)` |

**Written by:** `POST /api/auth/login` (insert), `POST /api/auth/approvals/{token}` (approve sets `approved_at`; deny deletes), `POST /api/auth/logout` (delete)
**Read by:** `app.auth.get_current_user`, on every request that needs a login; `GET /api/auth/me`; the approval endpoints; the hourly email cap (counted per user)

---

## gyms

A place you train. Every user gets one ("Main gym") when the user is created. The UI currently assumes a single gym and creates new machines in the first one.

**Model:** `Gym(MetadataBase, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `name` | `varchar(100)` | no | — | Trimmed display name |
| `archived` | `boolean` | no | `false` | Hidden from `GET /gyms` unless `include_archived=true` |
| `created_at` | `timestamptz` | no | `now()` | |

| Constraint / index | Definition |
| --- | --- |
| `gyms_pkey` | `PRIMARY KEY (id)` |
| `uq_gyms_user_name` | `UNIQUE INDEX ON gyms (user_id, lower(trim(name)))` |

**Referenced by:** `machines.gym_id`
**Written by:** `POST /api/gyms`, the seed script
**Read by:** `GET /api/gyms` (the set form uses it to pick the gym for new machines)

---

## muscle_groups

A top-level category shown as a tile on Home.

**Model:** `MuscleGroup(MetadataBase, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `name` | `varchar(100)` | no | — | Trimmed display name; unique per user |
| `archived` | `boolean` | no | `false` | Archived groups disappear from Home |
| `created_at` | `timestamptz` | no | `now()` | |

| Constraint / index | Definition |
| --- | --- |
| `muscle_groups_pkey` | `PRIMARY KEY (id)` |
| `uq_muscle_groups_user_name` | `UNIQUE INDEX ON muscle_groups (user_id, lower(trim(name)))` |

**Referenced by:** `lifts.muscle_group_id`, `split_days.muscle_group_id`
**Written by:** `POST/PATCH /api/muscle-groups`, the seed script
**Read by:** `GET /api/muscle-groups`, `GET /api/insights` (via lifts), `PUT /api/split` (existence check)

Home shows muscle groups in **creation order** (`id`), except that today's split groups move to the top.

---

## lifts

An exercise. Belongs to exactly one muscle group.

**Model:** `Lift(MetadataBase, table=True)` with extra `muscle_group_id: int`, `strength_machine_id: int | None` and `also_works_ids: list[int]`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `name` | `varchar(100)` | no | — | Unique **within its muscle group** |
| `archived` | `boolean` | no | `false` | |
| `created_at` | `timestamptz` | no | `now()` | |
| `muscle_group_id` | `integer` | no | — | → `muscle_groups.id` |
| `strength_machine_id` | `integer` | yes | — | → `machines.id`. The machine that counts for relative strength on Insights; null = automatic (most-used). Added in `0006_lift_strength_machine`. |
| `also_works_ids` | `integer[]` | no | `'{}'` | Other muscle groups the lift works (→ `muscle_groups.id`, but an array has no foreign key). The body map on Insights counts them as half a set. Never contains the lift's own group. Added in `0009_lift_also_works`. |

| Constraint / index | Definition |
| --- | --- |
| `lifts_pkey` | `PRIMARY KEY (id)` |
| `lifts_muscle_group_id_fkey` | `FOREIGN KEY (muscle_group_id) REFERENCES muscle_groups(id)` |
| `uq_lifts_muscle_group_name` | `UNIQUE INDEX ON lifts (muscle_group_id, lower(trim(name)))` |
| `lifts_strength_machine_id_fkey` | `FOREIGN KEY (strength_machine_id) REFERENCES machines(id)` |

**Referenced by:** `sets.lift_id`
**Written by:** `POST/PATCH /api/lifts`, the seed script
**Read by:** `GET /api/lifts` (joined with `sets` for `last_performed_on`), `GET /api/lifts/{id}/records`, `GET /api/calendar` (names), `GET /api/insights` (muscle group of each set)

> There's no API to move a lift to a different muscle group; `PATCH /lifts/{id}` only renames or archives.

---

## machines

A piece of equipment (including Barbell and Dumbbell). Independent of lifts: any lift can use any machine.

**Model:** `Machine(MetadataBase, table=True)` with an extra `gym_id: int`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `name` | `varchar(100)` | no | — | Unique **within its gym** |
| `archived` | `boolean` | no | `false` | Archived machines vanish from the picker but stay on lift pages, labelled "(archived)" |
| `created_at` | `timestamptz` | no | `now()` | |
| `gym_id` | `integer` | no | — | → `gyms.id` |

| Constraint / index | Definition |
| --- | --- |
| `machines_pkey` | `PRIMARY KEY (id)` |
| `machines_gym_id_fkey` | `FOREIGN KEY (gym_id) REFERENCES gyms(id)` |
| `uq_machines_gym_name` | `UNIQUE INDEX ON machines (gym_id, lower(trim(name)))` |

**Referenced by:** `sets.machine_id`
**Written by:** `POST/PATCH /api/machines` (including "Add “name”" in the set form's combobox), the seed script
**Read by:** `GET /api/machines`, `GET /api/lifts/{id}/records`, `GET /api/calendar`

---

## sets

The main table: one row per logged set.

**Model:** `WorkoutSet(SQLModel, table=True)`, named so it doesn't clash with Python's built-in `set`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `integer` | no | serial | Primary key. Also the tie-breaker for "entered later". |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `lift_id` | `integer` | no | — | → `lifts.id`, indexed |
| `machine_id` | `integer` | **yes** | `NULL` | → `machines.id`, indexed. NULL = "No machine". |
| `weight_value` | `numeric(7,2)` | no | — | Exact decimal, 0–99999.99 |
| `weight_unit` | `weight_unit` enum | no | — | `lbs`, `kg` or `plates` (per side) |
| `reps` | `integer` | no | — | Must be > 0 |
| `approximate` | `boolean` | no | `false` | Shown as `7~` |
| `performed_on` | `date` | **yes** | `NULL` | NULL = unknown date (imported history) |
| `notes` | `varchar` | **yes** | `NULL` | Free text; the form stores blank as NULL |
| `created_at` | `timestamptz` | no | `now()` | |
| `updated_at` | `timestamptz` | no | `now()` | Bumped by SQLAlchemy on every ORM update |

| Constraint / index | Definition |
| --- | --- |
| `sets_pkey` | `PRIMARY KEY (id)` |
| `sets_lift_id_fkey` | `FOREIGN KEY (lift_id) REFERENCES lifts(id)` |
| `sets_machine_id_fkey` | `FOREIGN KEY (machine_id) REFERENCES machines(id)` |
| `ck_sets_reps_positive` | `CHECK (reps > 0)` |
| `ck_sets_weight_non_negative` | `CHECK (weight_value >= 0)` |
| `ix_sets_lift_id` | `INDEX ON sets (lift_id)` |
| `ix_sets_machine_id` | `INDEX ON sets (machine_id)` |

**Written by:** `POST/PATCH/DELETE /api/sets`, the seed script
**Read by:** `GET /api/sets`, `GET /api/lifts` (`max(performed_on)`), `GET /api/lifts/{id}/records`, `GET /api/calendar`, `GET /api/insights`, `POST /api/sets` (`previous_best_reps` before inserting)

**Rules that live in code, not constraints:**
- Records and PRs compare sets only within the same `(lift_id, machine_id, weight_unit, weight_value)`. `machine_id` NULLs compare equal (`IS NOT DISTINCT FROM`).
- "Most recent" ordering: dated before undated, then date, then `id`. See [Domain glossary → Recency order](../01-overview/domain-glossary.md#recency-order).

---

## settings

Each user's settings. **One row per user**, created with the user (`app.users.create_user`). Before `0007_users` this was a single row with `id = 1`.

**Model:** `Settings(SQLModel, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `user_id` | `integer` | no | — | Primary key, → `users.id` |
| `default_unit` | `weight_unit` enum | no | `'lbs'` | Unit preselected the first time you log a lift + machine |
| `theme_base` | `theme_base` enum | no | `'system'` | Background: `system`, `light`, `dark`, `black`, `navy` (added in `0003_settings_theme`) |
| `rep_range_min` | `integer` | no | `6` | Bottom of the Today page's target rep range (added in `0004_settings_rep_range`) |
| `rep_range_max` | `integer` | no | `8` | Top of the range; beat it and Today suggests the next weight |
| `sex` | `sex` enum | yes | | `male` / `female`, for the calorie formula (columns from here to `body_units` added in `0005_settings_body`) |
| `birth_date` | `date` | yes | | For the age |
| `height_cm` | `numeric(5,1)` | yes | | 50–275 |
| `weight_kg` | `numeric(5,2)` | yes | | 20–400 |
| `activity_level` | `activity_level` enum | no | `'moderate'` | `sedentary`, `light`, `moderate`, `active`, `very_active` |
| `body_units` | `body_units` enum | no | `'imperial'` | Display units for height/weight |
| `theme_accent` | `theme_accent` enum | no | `'blue'` | Accent: `blue`, `green`, `purple`, `orange`, `red`, `pink`, `teal`, `gold` |

| Constraint / index | Definition |
| --- | --- |
| `settings_pkey` | `PRIMARY KEY (user_id)` |
| `settings_user_id_fkey` | `FOREIGN KEY (user_id) REFERENCES users(id)` |
| `ck_settings_height` | `CHECK (height_cm BETWEEN 50 AND 275)` |
| `ck_settings_weight` | `CHECK (weight_kg BETWEEN 20 AND 400)` |
| `ck_settings_rep_range` | `CHECK (rep_range_min >= 1 AND rep_range_min <= rep_range_max AND rep_range_max <= 50)` |

The API reads and updates the logged-in user's row: `session.get(Settings, user.id)`.

**Written by:** `PATCH /api/settings`
**Read by:** `GET /api/settings`

---

## split_days

The weekly split: which muscle groups you train on which weekday. One row per (weekday, muscle group) pair. A weekday with no rows is a rest day.

**Model:** `SplitDay(SQLModel, table=True)`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `weekday` | `integer` | no | — | **0 = Monday … 6 = Sunday** (Python `date.weekday()`) |
| `user_id` | `integer` | no | — | → `users.id`, indexed. Owner of the row. |
| `muscle_group_id` | `integer` | no | — | → `muscle_groups.id` |

| Constraint / index | Definition |
| --- | --- |
| `split_days_pkey` | `PRIMARY KEY (weekday, muscle_group_id)`. The composite key stops the same group appearing twice on one day. |
| `split_days_muscle_group_id_fkey` | `FOREIGN KEY (muscle_group_id) REFERENCES muscle_groups(id)` |
| `ck_split_days_weekday` | `CHECK (weekday BETWEEN 0 AND 6)` |

**Written by:** `PUT /api/split`, which deletes **all of the user's** rows and inserts the new week in one transaction.
**Read by:** `GET /api/split`

Rows may point at **archived** muscle groups. The API returns them, and the UI ignores ids it can't find among visible muscle groups.

---

## alembic_version

Alembic's bookkeeping: a single row with the revision id the database is at.

| Column | Type | Notes |
| --- | --- | --- |
| `version_num` | `varchar(32)` | Primary key. The current head is `0009_lift_also_works`. |

Never edit it by hand except to recover from a broken migration. See [Migrations](migrations.md).

---

## Enum type: weight_unit

```sql
CREATE TYPE weight_unit AS ENUM ('lbs', 'kg', 'plates');
```

| Value | Meaning | Est. 1RM? |
| --- | --- | --- |
| `lbs` | Pounds, as shown on the machine/bar | Yes |
| `kg` | Kilograms, as shown | Yes |
| `plates` | Number of plates **per side** on a plate-loaded machine | No (null) |

In Python it's `WeightUnit(StrEnum)` (`models.py`); in TypeScript it's `type WeightUnit = 'lbs' | 'kg' | 'plates'` (`api/types.ts`). The migration's downgrade drops the type explicitly (`sa.Enum(name='weight_unit').drop(...)`), because Alembic doesn't drop enum types on its own.
