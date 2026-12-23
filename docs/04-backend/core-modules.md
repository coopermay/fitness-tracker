# Core modules

The backbone of the backend: the app object, database connection, logins, table definitions and API schemas.

- [`app/__init__.py` and `app/routers/__init__.py`](#package-markers)
- [`app/main.py`](#mainpy)
- [`app/db.py`](#dbpy)
- [`app/auth.py`](#authpy)
- [`app/approvals.py`](#approvalspy)
- [`app/users.py`](#userspy)
- [`app/models.py`](#modelspy)
- [`app/schemas.py`](#schemaspy)

---

## Package markers

**Files:** [`backend/app/__init__.py`](../../backend/app/__init__.py), [`backend/app/routers/__init__.py`](../../backend/app/routers/__init__.py)

Both files are empty. Their only job is to make `app` and `app.routers` regular Python packages, so imports like `from app.routers import lifts` work. Python finds `app` because:
- pytest is configured with `pythonpath = ["."]` (`pyproject.toml`),
- Alembic has `prepend_sys_path = .` (`alembic.ini`),
- uvicorn and `python -m scripts.seed` are run from `backend/`.

---

## main.py

**File:** [`backend/app/main.py`](../../backend/app/main.py)
**Role:** creates the FastAPI application and wires every router under `/api`.

| Name | What it is |
| --- | --- |
| `app` | `FastAPI(title="Lift Tracker API")`. uvicorn loads it as `app.main:app`. |
| `api` | `APIRouter(prefix="/api")`, the parent router. Every endpoint lives under `/api` so the frontend (Vite in dev, nginx in Docker) only has to proxy one prefix. |
| `health()` | `GET /api/health` → `{"status": "ok"}`. A liveness check that **doesn't touch the database**. |

The auth router (login, logout, me) is included as is. Every other router needs a login:

```python
api.include_router(auth.router)

data_routers = [
    gyms, muscle_groups, lifts, machines, sets, settings, calendar, split, insights, today, body,
]
for module in data_routers:
    api.include_router(module.router, dependencies=[Depends(get_current_user)])
```

The router-level dependency is a safety net. Each endpoint also takes `user: CurrentUser` to filter by the user, and FastAPI runs `get_current_user` only once per request. If an endpoint forgets the parameter, it still answers 401 to anyone who isn't logged in. The list order only affects how `/docs` groups them.

**Adding a router:** import the module in the `from app.routers import …` line and add it to `data_routers` (or include it on its own if it must work without a login).

There's no CORS middleware, because the browser always reaches the API through a same-origin proxy. See [Design decisions → Same origin](../01-overview/design-decisions.md#17-same-origin-no-cors).

---

## db.py

**File:** [`backend/app/db.py`](../../backend/app/db.py)
**Role:** the single place that knows how to connect to the database.

| Name | What it is |
| --- | --- |
| `DATABASE_URL` | `os.environ.get("DATABASE_URL", "postgresql+psycopg://lifts:lifts@localhost:5432/lifts")`. The default matches `docker-compose.yml`. Docker sets it to `…@db:5432/lifts`. The `postgresql+psycopg` scheme selects the psycopg 3 driver. |
| `engine` | `create_engine(DATABASE_URL)`. A SQLAlchemy engine with a connection pool, created at import time. |
| `get_session()` | Generator dependency: opens `Session(engine)`, yields it for one request, closes it afterwards. |
| `SessionDep` | `Annotated[Session, Depends(get_session)]`. Write `session: SessionDep` in a route signature to get a session. |

**Who uses it:**
- every router (`SessionDep`),
- `migrations/env.py` (`DATABASE_URL`),
- `scripts/seed.py` (`engine`),
- the tests, which replace `get_session` via `app.dependency_overrides` so requests use the test database's session.

---

## auth.py

**File:** [`backend/app/auth.py`](../../backend/app/auth.py)
**Role:** password hashing, session tokens and the `CurrentUser` dependency. Uses only Python's standard library (`hashlib`, `hmac`, `secrets`).

| Name | What it is |
| --- | --- |
| `SESSION_COOKIE` | `"lift_session"`, the cookie's name |
| `SESSION_LIFETIME` | `timedelta(days=365)`. A device stays logged in for about a year. |
| `hash_password(password)` | `scrypt$<salt hex>$<hash hex>` with a random 16-byte salt (`n=2**14, r=8, p=1`) |
| `verify_password(password, stored)` | Recomputes with the stored salt and compares in constant time (`hmac.compare_digest`) |
| `hash_token(token)` | Hex SHA-256. The database stores this, never the token itself. |
| `find_user(session, username)` | Case-insensitive, trimmed lookup (mirrors `uq_users_username`) |
| `start_session(session, user, response, user_agent, ip_address)` | Inserts a **pending** `LoginSession` with two fresh `secrets.token_urlsafe(32)` tokens (the cookie's, and the approval link's, which expires in 15 minutes), stores the device's User-Agent and IP, and sets the cookie: `HttpOnly`, `Secure`, `SameSite=Lax`, `Max-Age` one year. Returns `(login, approval_token)`. |
| `recent_login_count(session, user)` | That user's logins created in the last hour (each sent an email), counted in the database |
| `is_pending(login)` / `approval_expired(login)` | Not approved yet / not approved and the link's time is up |
| `find_login(session, token)` | This device's unexpired `LoginSession` (approved or not), or `None` |
| `end_session(session, token, response)` | Deletes that device's `LoginSession` (if any) and clears the cookie |
| `SessionToken` | `Annotated[str \| None, Cookie(alias="lift_session")]` |
| `get_current_user(session, token)` | `find_login`; returns its `User` only if it's **approved**, else **401** `"Not logged in"` |
| `CurrentUser` | `Annotated[User, Depends(get_current_user)]`. Write `user: CurrentUser` in a route signature. |

The cookie is `Secure`, so browsers only send it over HTTPS. `http://localhost` is the exception browsers make for development. Plain `http://homelab:8080` can't keep a login; use the HTTPS address.

---

## approvals.py

**File:** [`backend/app/approvals.py`](../../backend/app/approvals.py)
**Role:** the approval email. Standard library only (`smtplib`, `email`).

| Name | What it is |
| --- | --- |
| `APPROVAL_LINK_LIFETIME` | 15 minutes |
| `MAX_APPROVAL_EMAILS_PER_HOUR` | 5 per account, so a bot filling the blank owner login's allowance doesn't block Mom |
| `describe_device(user_agent)` | A rough name from the User-Agent: device (`iPhone`, `iPad`, `Android phone`, `Mac`, `Windows PC`, `Linux computer`) and browser (Edge, Chrome, Firefox, Google app, Safari; checked in that order because Chrome's User-Agent also says "Safari"). `"Unknown device"` otherwise. |
| `app_url()` | `APP_URL` without a trailing slash (default `http://localhost:5173`) |
| `approval_email(username, device, ip_address, approval_token)` | The `EmailMessage`: subject `Lift Tracker: approve a login for mom?` (or `you (blank username)`), device, IP and `{APP_URL}/approve/{token}` |
| `send_email(message)` | Sends through `smtp.gmail.com:465` (SSL) as `GMAIL_ADDRESS` with `GMAIL_APP_PASSWORD`, to `APPROVAL_EMAIL_TO` (default the sender). **Without the password it prints the subject and text to the log** instead. The tests replace it with a list (the `outbox` fixture). |
| `send_approval_email(...)` | `send_email(approval_email(...))`. Looks `send_email` up at call time so tests can swap it. |

---

## users.py

**File:** [`backend/app/users.py`](../../backend/app/users.py)
**Role:** creating users. Used by [`scripts/create_user.py`](../07-operations/docker-and-deployment.md#adding-a-login) and the test fixtures.

| Name | What it is |
| --- | --- |
| `DEFAULT_GYM_NAME` | `"Main gym"` |
| `STARTER_MUSCLE_GROUPS` | Chest, Back, Shoulders, Biceps, Triceps, Forearms, Abs, Glutes, Quads, Hamstrings, Adductors, Calves: one per muscle the body drawings show |
| `create_user(session, username, password)` | Adds the user (username trimmed, password hashed), their settings row (all defaults) and one gym. No muscle groups (the test owner starts empty). Flushes; the caller commits. |
| `add_starter_muscle_groups(session, user_id)` | Adds every starter group the user doesn't have yet, matching names case-insensitively and counting archived ones (which stay archived). Returns the names added. Used for new accounts, and to give existing accounts the groups added later. |

---

## models.py

**File:** [`backend/app/models.py`](../../backend/app/models.py)
**Role:** defines every database table as a SQLModel class. These classes are used for queries and inserts. They're **not** the API's request/response shapes; those live in `schemas.py`.

### `WeightUnit(StrEnum)`
Members `lbs`, `kg`, `plates`. As a `StrEnum` it compares equal to its string value (`WeightUnit.lbs == "lbs"`).

### `weight_unit_type`
`SAEnum(WeightUnit, name="weight_unit")`. One shared SQLAlchemy enum type so both `sets.weight_unit` and `settings.default_unit` use the same Postgres type named `weight_unit`.

`ThemeBase` (`system`, `light`, `dark`, `black`, `navy`) and `ThemeAccent` (`blue`, `green`, `purple`, `orange`, `red`, `pink`, `teal`, `gold`) are `StrEnum`s stored as Postgres enums `theme_base` and `theme_accent`. Likewise `Sex` (`male`, `female`), `ActivityLevel` (`sedentary` … `very_active`) and `BodyUnits` (`imperial`, `metric`), stored as enums `sex`, `activity_level` and `body_units`.

### `created_at_field()`
A factory returning a fresh `Field(...)` for `created_at`: `timestamptz`, `server_default=func.now()`, `nullable=False`, Python default `None` (the database fills it in). It's a function rather than a shared constant so each table gets its own column object.

### `MetadataBase(SQLModel)`
**Not a table.** The shared columns for the metadata tables:

| Field | Python type | Column |
| --- | --- | --- |
| `id` | `int \| None` | primary key (`None` until inserted) |
| `user_id` | `int` | FK `users.id`, `index=True` (from `user_id_field()`) |
| `name` | `str` | `varchar(100)` |
| `archived` | `bool` | `server_default false` |
| `created_at` | `datetime \| None` | see `created_at_field()` |

### Table classes

| Class | Table | Extra fields | Table args |
| --- | --- | --- | --- |
| `User(SQLModel)` | `users` | `id`, `username: str`, `password_hash: str`, `created_at` | `uq_users_username` on `lower(trim(username))` |
| `LoginSession(SQLModel)` | `login_sessions` | `id`, `user_id` (FK, index), `token_hash: str` (unique), `created_at`, `expires_at: datetime` | — |
| `Gym(MetadataBase)` | `gyms` | — | `Index("uq_gyms_user_name", "user_id", text("lower(trim(name))"), unique=True)` |
| `MuscleGroup(MetadataBase)` | `muscle_groups` | — | `uq_muscle_groups_user_name` on `(user_id, lower(trim(name)))` |
| `Lift(MetadataBase)` | `lifts` | `muscle_group_id: int` (FK), `strength_machine_id: int \| None` (FK to `machines`; null = automatic), `also_works_ids: list[int]` (a Postgres `ARRAY(Integer)` column, default `{}`) | `uq_lifts_muscle_group_name` on `(muscle_group_id, lower(trim(name)))` |
| `Machine(MetadataBase)` | `machines` | `gym_id: int` (FK) | `uq_machines_gym_name` on `(gym_id, lower(trim(name)))` |
| `WorkoutSet(SQLModel)` | `sets` | see below | `ck_sets_reps_positive`, `ck_sets_weight_non_negative` |
| `Settings(SQLModel)` | `settings` | `user_id: int` (PK, FK), `default_unit: WeightUnit`, `theme_base: ThemeBase`, `theme_accent: ThemeAccent`, `rep_range_min: int = 6`, `rep_range_max: int = 8`, `sex: Sex \| None`, `birth_date: date \| None`, `height_cm: Decimal \| None` (5,1), `weight_kg: Decimal \| None` (5,2), `activity_level: ActivityLevel`, `body_units: BodyUnits` | `ck_settings_rep_range` (`1 ≤ min ≤ max ≤ 50`), `ck_settings_height` (50–275), `ck_settings_weight` (20–400) |
| `SplitDay(SQLModel)` | `split_days` | `weekday: int` (PK), `user_id: int` (FK, index), `muscle_group_id: int` (PK, FK) | `ck_split_days_weekday` (`0..6`) |

### `WorkoutSet` fields

| Field | Python type | Column details |
| --- | --- | --- |
| `id` | `int \| None` | primary key |
| `user_id` | `int` | FK `users.id`, `index=True` |
| `lift_id` | `int` | FK `lifts.id`, `index=True` |
| `machine_id` | `int \| None` | FK `machines.id`, `index=True`, nullable |
| `weight_value` | `Decimal` | `Numeric(7, 2)` |
| `weight_unit` | `WeightUnit` | `weight_unit_type` |
| `reps` | `int` | |
| `approximate` | `bool` | `server_default false` |
| `performed_on` | `date \| None` | nullable |
| `notes` | `str \| None` | nullable |
| `created_at` | `datetime \| None` | `created_at_field()` |
| `updated_at` | `datetime \| None` | `server_default now()` and `onupdate now()` |

Full column/constraint reference: [Tables](../03-database/tables.md).

> **Changing models** requires a migration. See [Migrations → Writing a new migration](../03-database/migrations.md#writing-a-new-migration).

---

## schemas.py

**File:** [`backend/app/schemas.py`](../../backend/app/schemas.py)
**Role:** Pydantic models for every request body and response. FastAPI uses them to validate input, serialise output, and generate the `/docs` schema.

### Shared types

| Name | Definition | Effect |
| --- | --- | --- |
| `Name` | `Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]` | Trims, then requires 1–100 characters. `"   "` → 422. |
| `Weight` | `Annotated[Decimal, Field(ge=0, max_digits=7, decimal_places=2)]` | 0 ≤ value ≤ 99999.99, at most 2 decimals; parsed exactly. |
| `ReadModel` | `BaseModel` with `ConfigDict(from_attributes=True)` | Lets a response be built straight from an ORM object (`Model.model_validate(orm_obj)`). |

### Metadata schemas

| Schema | Fields | Used as |
| --- | --- | --- |
| `MetadataRead(ReadModel)` | `id`, `name`, `archived`, `created_at` | Base for read models |
| `GymRead` | (same) | `GET/POST /gyms` responses |
| `MuscleGroupRead` | (same) | `POST/PATCH /muscle-groups` responses |
| `MuscleGroupListItem` | + `last_performed_on: date \| None` | `GET /muscle-groups` items |
| `LiftRead` | + `muscle_group_id`, `strength_machine_id`, `also_works_ids` | `POST/PATCH /lifts` responses; `lift` in records |
| `LiftListItem(LiftRead)` | + `last_performed_on: date \| None` | `GET /lifts` items |
| `MachineRead` | + `gym_id` | `GET/POST/PATCH /machines`; `machine` in records |
| `GymCreate` | `name: Name` | `POST /gyms` body |
| `MuscleGroupCreate` | `name: Name` | `POST /muscle-groups` body |
| `LiftCreate` | `name: Name`, `muscle_group_id: int` | `POST /lifts` body |
| `MachineCreate` | `name: Name`, `gym_id: int` | `POST /machines` body |
| `MetadataUpdate` | `name: Name \| None = None`, `archived: bool \| None = None` | `PATCH` body for muscle groups and machines. Omitted (or null) fields are unchanged. |
| `LiftUpdate(MetadataUpdate)` | + `muscle_group_id: int \| None = None` (move; `null` and omitted both mean "don't move"), `strength_machine_id: int \| None = None`, `also_works_ids: list[int] \| None = None` (replaces the list) | `PATCH /lifts` body. Here `null` **is** meaningful (back to automatic), so the router checks `model_fields_set` to tell "sent as null" from "not sent". |

### Set schemas

| Schema | Fields | Used as |
| --- | --- | --- |
| `SetCreate` | `lift_id`, `machine_id: int \| None = None`, `weight_value: Weight`, `weight_unit`, `reps: int (gt=0)`, `approximate = False`, `performed_on: date \| None = None`, `notes: str \| None = None` | `POST /sets` body |
| `SetUpdate` | every `SetCreate` field except `lift_id`, all optional | `PATCH /sets/{id}` body |
| `SetRead(ReadModel)` | all `sets` columns; `weight_value: float` | `GET /sets`, `PATCH` response, `history` in records |
| `SetCreated(SetRead)` | + `is_new_record: bool` | `POST /sets` response |

**How `SetUpdate` handles nulls.** The handler uses `model_dump(exclude_unset=True)`, so only the fields you send are changed. Fields declared with `| None` (`machine_id`, `performed_on`, `notes`) can be **set to null**. Fields declared without it (`weight_value`, `weight_unit`, `reps`, `approximate`) have a default of `None` that is **never validated**: you can leave them out, but sending `null` explicitly fails validation with a 422. That's a deliberate Pydantic idiom, documented in the class docstring.

### Records schemas

| Schema | Fields |
| --- | --- |
| `RecordRow` | `set_id`, `weight_value: float`, `weight_unit`, `reps`, `approximate`, `performed_on`, `notes`, `estimated_1rm: float \| None` |
| `ProgressPoint` | `date`, `value: float` (est. 1RM, or weight for plates), `weight_value`, `reps`, `approximate` |
| `UnitRecords` | `weight_unit`, `records: list[RecordRow]` (heaviest first), `progress: list[ProgressPoint]` (oldest first) |
| `MachineRecords` | `machine: MachineRead \| None`, `last_performed_on`, `units: list[UnitRecords]`, `history: list[SetRead]` |
| `LiftRecords` | `lift: LiftRead`, `machine_groups: list[MachineRecords]` |

### Calendar schemas

| Schema | Fields |
| --- | --- |
| `CalendarSet` | `id`, `machine_name: str \| None`, `weight_value`, `weight_unit`, `reps`, `approximate`, `is_pr` |
| `CalendarLift` | `lift_id`, `lift_name`, `sets: list[CalendarSet]` (entry order) |
| `CalendarDay` | `date`, `set_count`, `pr_count`, `lifts: list[CalendarLift]` (order first trained) |

### Login schemas

| Schema | Fields |
| --- | --- |
| `LoginBody` | `username: str` (max 100), `password: str` (max 200). Blank is allowed for both. |
| `UserRead(ReadModel)` | `id`, `username` |

### Split, insights, settings schemas

| Schema | Fields |
| --- | --- |
| `SplitDayBody` | `weekday: int (0..6)`, `muscle_group_ids: list[int]` |
| `SplitBody` | `days: list[SplitDayBody]`, used for both the `PUT /split` body and the `GET`/`PUT` response |
| `MuscleGroupSets` | `muscle_group_id`, `last_7_days: float`, `previous_7_days: float` (halves from also-works) |
| `Insights` | `plateaued_lift_ids: list[int]`, `muscle_group_sets: list[MuscleGroupSets]` |
| `SettingsRead(ReadModel)` | `default_unit`, `theme_base`, `theme_accent`, `rep_range_min`, `rep_range_max`, `sex`, `birth_date`, `height_cm`, `weight_kg` (floats), `activity_level`, `body_units` |
| `SettingsUpdate` | the same fields, all optional; rep counts `ge=1, le=50`; `sex`, `birth_date`, `height_cm` (50–275, 1 dp), `weight_kg` (20–400, 2 dp) may be `null` to clear, the rest not |
| `BodyStats` | `age`, `calories: CalorieTargets \| None`, `protein: ProteinRange \| None`, `water: WaterTarget \| None`, `strength_score: StrengthScore \| None`, `relative_strength: list[RelativeStrength]`, `missing: list[str]` |
| `WaterTarget` | `daily_ml`, `training_day_ml` |
| `StrengthScore` | `score: int` (0–100), `level`, `graded_lifts` |
| `StandardGuide` | `key`, `equipment`, `label`, `name_words`, `excluded_words`, `levels`, `male`, `female` |
| `CalorieTargets` | `bmr`, `maintenance`, `cut`, `lean_bulk` (ints) |
| `ProteinRange` | `min_g`, `max_g` |
| `RelativeStrength` | `lift_id`, `lift_name`, `machine_id`, `machine_name`, `automatic`, `weight_value`, `reps`, `one_rep_max`, `weight_unit`, `ratio`, `level: str \| None`, `score: float \| None` |
| `TodayResponse` | `date`, `groups: list[TodayGroup]`, `next_training: NextTraining \| None`, `lifts_done`, `set_count`, `pr_count`, `rep_range_min`, `rep_range_max` |
| `TodayGroup` | `id`, `name`, `lifts`, `other_lifts` (both `list[TodayLift]`) |
| `TodayLift` | `id`, `name`, `plateaued`, `machine_id`, `machine_name`, `best: TodaySet \| None`, `best_date: date \| None`, `target: Target \| None` (the goal), `sets_today: list[TodaySet]` |
| `Target` | `weight_value: float`, `weight_unit`, `reps`, `move_up: bool` |
| `TodaySet` | `id`, `weight_value: float`, `weight_unit`, `reps`, `approximate`, `is_pr` |
| `NextTraining` | `date`, `muscle_groups: list[str]` |

### Why weights change type
Input weights are `Decimal`, so validation is exact and they match `NUMERIC` in the database. Output weights are `float`, so JSON carries plain numbers (`185.0`, `72.5`) rather than strings, which is what Pydantic does with `Decimal` by default. Values have at most 2 decimals, so floats represent them closely enough for display.

The frontend mirrors these shapes in [`frontend/src/api/types.ts`](../06-frontend/data-layer.md#typests).
