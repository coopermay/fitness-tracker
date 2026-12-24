# Routers

Each file in [`backend/app/routers/`](../../backend/app/routers/) defines one `APIRouter` for one resource. Routers are deliberately thin: they validate ids, call [domain logic](domain-logic.md), choose status codes and return schemas. Request/response details for every endpoint are in the [API reference](../05-api/README.md); this page documents the **code**.

All routers are mounted under `/api` by [`main.py`](core-modules.md#mainpy).

| File | Prefix | OpenAPI tag | Endpoints | Main helpers used |
| --- | --- | --- | --- | --- |
| [`auth.py`](#authpy) | `/auth` | auth | POST login, POST logout, GET me, GET/POST approvals | `find_user`, `verify_password`, `start_session`, `find_login`, `end_session`, `send_approval_email` |
| [`gyms.py`](#gymspy) | `/gyms` | gyms | GET, POST | `list_items`, `create_or_restore` |
| [`muscle_groups.py`](#muscle_groupspy) | `/muscle-groups` | muscle groups | GET, POST, PATCH | `create_or_restore`, `get_or_404`, `update_item` |
| [`lifts.py`](#liftspy) | `/lifts` | lifts | GET, POST, PATCH, GET records | `create_or_restore`, `get_or_404`, `update_item`, `build_lift_records` |
| [`machines.py`](#machinespy) | `/machines` | machines | GET, POST, PATCH | `list_items`, `create_or_restore`, `get_or_404`, `update_item` |
| [`sets.py`](#setspy) | `/sets` | sets | GET, POST, PATCH, DELETE | `get_or_404`, `previous_best_reps` |
| [`settings.py`](#settingspy) | `/settings` | settings | GET, PATCH | — |
| [`calendar.py`](#calendarpy) | `/calendar` | calendar | GET | `build_calendar` |
| [`split.py`](#splitpy) | `/split` | split | GET, PUT | `get_or_404` |
| [`insights.py`](#insightspy) | `/insights` | insights | GET | `plateaued_lift_ids`, `muscle_group_sets` |
| [`today.py`](#todaypy) | `/today` | today | GET | `build_today` |
| [`body.py`](#bodypy) | `/body` | body | GET, GET standards | `build_body_stats`, `standards_guide` |

### Patterns every router follows
- Every handler takes **`session: SessionDep`**, a database session for the request (see [db.py](core-modules.md#dbpy)).
- Every data handler takes **`user: CurrentUser`** (see [auth.py](core-modules.md#authpy)) and touches only that user's rows: `get_or_404(..., user.id)`, `list_items(..., user.id, ...)`, `.where(Model.user_id == user.id)` on every `select`, and `user_id=user.id` on every insert. The tables below leave `user` out of the signatures to stay short.
- **Collection paths are `""`** (e.g. `@router.get("")`), so the URL is `/api/lifts`, not `/api/lifts/`.
- **Idempotent creates** declare `status_code=201` and take `response: Response`. When `create_or_restore` reports the item already existed, they set `response.status_code = 200`.
- **Ids in request bodies** are checked with `get_or_404` before use (e.g. `POST /lifts` checks `muscle_group_id`).
- **`response_model`** is always set, so `/docs` shows exact shapes and extra fields never leak.

---

## auth.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `login(body: LoginBody, request, session, response)` | `POST /auth/login` | `find_user` (case-insensitive) + `verify_password`; either failing is the same **401**. Then **429** if `recent_login_count(session, user)` has reached that account's hourly cap. Otherwise `start_session` (pending, with `client_ip(request)` and the User-Agent) and `send_approval_email`; if sending raises, the login is deleted and it's **503**. Returns **202** `LoginPending`. |
| `logout(session, token: SessionToken)` | `POST /auth/logout` | `end_session` deletes this device's session (approved or pending) and clears the cookie. Always **204**. |
| `me(session, token)` | `GET /auth/me` | `find_login`: **401** if none or the approval link expired, **403** `"Waiting for approval"` if pending, else the user. The frontend polls it while waiting. |
| `get_approval(approval_token, session)` | `GET /auth/approvals/{token}` | `find_approval` (by the token's hash; **404** if unknown), then `approval_read`: username, `describe_device`, IP, `created_at`, status `pending`/`approved`/`expired` |
| `decide_approval(approval_token, body: ApprovalDecision, session)` | `POST /auth/approvals/{token}` | **409** unless pending. `approve: true` sets `approved_at`; `false` deletes the login and returns status `denied`. |

`client_ip(request)` takes the first `X-Forwarded-For` entry, else the direct peer. It's only shown in the email.

These are the only endpoints besides `/health` that work without a login. The two approval endpoints use the link's token as the proof instead.

---

## gyms.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `list_gyms(session, include_archived=False)` | `GET /gyms` | `list_items(Gym, include_archived)` |
| `create_gym(body: GymCreate, session, response)` | `POST /gyms` | `create_or_restore(Gym, body.name)` → 201 or 200 |

There's no PATCH for gyms yet: multi-gym management is a future feature.

---

## muscle_groups.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `list_muscle_groups(session, include_archived=False)` | `GET /muscle-groups` | One query: each group outer-joined to its lifts and their sets, with `max(sets.performed_on)` as `last_performed_on` (like `list_lifts`), creation order |
| `create_muscle_group(body, session, response)` | `POST /muscle-groups` | `create_or_restore(MuscleGroup, body.name)` → 201 or 200 |
| `update_muscle_group(muscle_group_id, body: MetadataUpdate, session)` | `PATCH /muscle-groups/{id}` | `get_or_404`, then `update_item(..., user_id=…)` (names are unique per user) |

---

## lifts.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `list_lifts(session, muscle_group_id=None, include_archived=False)` | `GET /lifts` | Custom query (below) adding `last_performed_on` |
| `create_lift(body: LiftCreate, session, response)` | `POST /lifts` | `get_or_404(MuscleGroup, body.muscle_group_id)`, then `create_or_restore(Lift, name, muscle_group_id=…)` |
| `update_lift(lift_id, body: LiftUpdate, session)` | `PATCH /lifts/{id}` | If `muscle_group_id` is sent and differs, checks the group is the user's (404) and that it has no lift with the (new) name (`find_by_name`, 409), then moves the lift. If `also_works_ids` is sent, checks each group is the user's (404) and stores them without repeats. Either way the lift's own group is then removed from `also_works_ids` (so a move onto one of them drops it). If `strength_machine_id` was **sent** (`body.model_fields_set`), checks the machine exists (404) unless it's `null`, and sets it. Then `update_item(..., muscle_group_id=lift.muscle_group_id)` for the name/archived part, which commits. |
| `get_lift_records(lift_id, session)` | `GET /lifts/{id}/records` | Loads the lift, its sets, and the machines those sets reference, including archived ones, then `build_lift_records` |

### The `list_lifts` query
`list_lifts` doesn't use `list_items` because it adds a computed column:

```python
select(Lift, func.max(WorkoutSet.performed_on))
  .outerjoin(WorkoutSet, WorkoutSet.lift_id == Lift.id)   # lifts with no sets still appear
  .group_by(Lift.id)
  .order_by(Lift.id)
  [.where(Lift.muscle_group_id == …)]
  [.where(Lift.archived == False)]
```

Each `(lift, last_date)` row becomes `LiftListItem(**LiftRead.model_validate(lift).model_dump(), last_performed_on=last_date)`. `max()` ignores NULLs, so undated sets don't count, and a lift with only undated sets has `last_performed_on: null`.

### Loading machines for records
```python
machine_ids = {s.machine_id for s in sets if s.machine_id is not None}
machines = session.exec(select(Machine).where(col(Machine.id).in_(machine_ids)))
```
There's no `archived` filter, so archived machines still label their old sets.

---

## machines.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `list_machines(session, gym_id=None, include_archived=False)` | `GET /machines` | `list_items(Machine, include_archived, gym_id=gym_id)`. `gym_id=None` lists every gym. |
| `create_machine(body: MachineCreate, session, response)` | `POST /machines` | `get_or_404(Gym, body.gym_id)`, then `create_or_restore(Machine, name, gym_id=…)` |
| `update_machine(machine_id, body, session)` | `PATCH /machines/{id}` | `update_item(..., gym_id=machine.gym_id)` |
| `list_machine_lifts(machine_id, session, today=None)` | `GET /machines/{id}/lifts` | `get_or_404(Machine)`, then `build_machine_lifts(...)` with the user's sets, lifts and rep range |

---

## sets.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `list_sets(session, lift_id=None)` | `GET /sets` | Orders by `performed_on DESC NULLS LAST, id DESC`. Optional `lift_id` filter. |
| `create_set(body: SetCreate, session)` | `POST /sets` | Validates `lift_id` and `machine_id` (if given), computes `previous_best_reps` **before** inserting, inserts, returns `SetCreated` with `is_new_record` |
| `update_set(set_id, body: SetUpdate, session)` | `PATCH /sets/{id}` | `changes = body.model_dump(exclude_unset=True)`. Validates a new non-null `machine_id`, `setattr`s each change, commits. `updated_at` is bumped by `onupdate`. |
| `delete_set(set_id, session)` | `DELETE /sets/{id}` | `get_or_404`, then `session.delete`, commit, return an empty `Response(status_code=204)` |

`WorkoutSet(**body.model_dump(), user_id=user.id)` works because `SetCreate`'s field names match the model's columns exactly.

---

## settings.py

| Name | Behaviour |
| --- | --- |
| `get_settings(session)` → `GET /settings` | `session.get(Settings, user.id)`, the user's own row |
| `update_settings(body: SettingsUpdate, session)` → `PATCH /settings` | Merges the fields sent (`model_dump(exclude_unset=True)`) with the saved rep range and returns **422** if min would be above max, or if a `birth_date` is in the future or before 1900, **before** changing the row. Then applies the fields, commits, returns the row. |

There's no 404 handling. `create_user` makes the row with the user, so it always exists.

---

## calendar.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `get_calendar(session)` | `GET /calendar` | Loads **all** the user's sets, lifts (by id) and machines (by id), including archived ones, then `build_calendar` |

---

## split.py

| Name | Behaviour |
| --- | --- |
| `read_split(session, user_id) -> SplitBody` | Starts with `{0: [], …, 6: []}`, fills it from the user's `split_days` ordered by `(weekday, muscle_group_id)`, and returns all 7 days, Monday first. |
| `get_split(session)` → `GET /split` | `read_split` |
| `replace_split(body: SplitBody, session)` → `PUT /split` | 1. Rejects repeated weekdays with **422** (`"Each weekday may appear only once"`). 2. `get_or_404(MuscleGroup, id)` for every distinct id, so an unknown id returns **404** before anything changes. 3. Deletes the user's `split_days` rows. 4. Inserts one row per `(weekday, muscle_group_id)`, de-duplicating ids within a day. 5. Commits once and returns `read_split`. |

Weekday range (0–6) is validated by the `SplitDayBody` schema (`ge=0, le=6`) before the handler runs.

---

## insights.py

| Handler | Route | Behaviour |
| --- | --- | --- |
| `get_insights(session, today: date \| None = None)` | `GET /insights` | `today = today or date.today()`. Loads the user's sets and each of their lifts' muscle group and also-works groups (archived lifts too), and returns `Insights(plateaued_lift_ids=plateaued_lift_ids(sets, today), muscle_group_sets=muscle_group_sets(sets, groups_of_lift, today))`. |

The frontend always passes `today` from the phone. The server-date fallback exists for manual use (e.g. in `/docs`).

---

## today.py

**File:** [`routers/today.py`](../../backend/app/routers/today.py)

| Handler | Route | Does |
| --- | --- | --- |
| `get_today(session, today: date \| None = None)` | `GET /today` | `today = today or date.today()`. Loads the user's settings row (for the rep range) and their sets, lifts, muscle groups, machines and split rows (the in-function `mine(model)` helper), and returns `build_today(...)`. |

---

## body.py

**File:** [`routers/body.py`](../../backend/app/routers/body.py)

| Handler | Route | Does |
| --- | --- | --- |
| `get_body_stats(session, today: date \| None = None)` | `GET /body` | Loads the user's settings row, sets, lifts and machines, and returns `build_body_stats(...)` |
| `get_strength_standards()` | `GET /body/standards` | Returns `standards_guide()`; no database access. Takes `user` only so it needs a login like everything else. |

