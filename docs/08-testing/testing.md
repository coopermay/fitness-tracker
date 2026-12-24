# Testing

How Lift Tracker is tested: the backend's automated pytest suite (174 tests), what each test covers, how to write new ones, and the manual checks used for the frontend.

---

## Strategy

| Layer | How it's tested | Why |
| --- | --- | --- |
| Business rules (records, PRs, split, insights, idempotent create, archiving) | **pytest through the real API** against a real Postgres database | The rules span Python and database constraints, so testing end to end catches both |
| Migrations | Run **down and up** at the start of every test session | A broken migration fails the suite |
| Pure helpers (Epley) | Direct unit tests | Simple maths, many cases |
| Frontend types | `npm run build` (`tsc -b`) | Type errors fail the build |
| Frontend code quality | `npm run lint` (oxlint) | Rules of hooks, purity, export hygiene |
| Frontend behaviour and layout | **Manual** smoke tests + headless Chrome screenshots | No frontend test framework was added (no extra dependencies) |

---

## Running the tests

```bash
docker compose up -d db          # tests need Postgres
cd backend
uv run pytest                    # all tests (~5 seconds)
uv run pytest -q                 # quieter
uv run pytest tests/test_records.py              # one file
uv run pytest -k "plateau"                       # tests whose name matches
uv run pytest -x                                 # stop at the first failure
```

Expected output ends with `174 passed, 1 warning`. The warning is a harmless Starlette deprecation notice about `httpx`.

---

## Test infrastructure: `tests/conftest.py`

**File:** [`backend/tests/conftest.py`](../../backend/tests/conftest.py)

```mermaid
flowchart TD
    A["pytest starts"] --> B["engine fixture (once per session)"]
    B --> C["create lifts_test DB if missing<br/>(connects to 'postgres' with AUTOCOMMIT)"]
    C --> D["alembic downgrade base<br/>alembic upgrade head<br/>(against lifts_test)"]
    D --> E["for each test"]
    E --> F["session fixture:<br/>TRUNCATE every table RESTART IDENTITY CASCADE<br/>+ create_user for the owner (id 1, blank login,<br/>default settings, Main gym)"]
    F --> G["client fixture:<br/>override get_session → test session<br/>TestClient on https, logs in as the owner<br/>and approves with the link from the outbox"]
    G --> H["test runs real HTTP requests"]
    H --> E
```

| Name | Scope | What it provides |
| --- | --- | --- |
| `TEST_DATABASE_URL` | module constant | `$TEST_DATABASE_URL`, or `postgresql+psycopg://lifts:lifts@localhost:5432/lifts_test` |
| `create_test_database_if_missing()` | helper | Connects to the `postgres` database in `AUTOCOMMIT` mode (`CREATE DATABASE` can't run in a transaction) and creates `lifts_test` if needed |
| `engine` | session | Creates the DB, runs Alembic **down then up** with `sqlalchemy.url` set on the Config (which `migrations/env.py` respects), yields an engine |
| `session` | function | Empties every table (ids restart at 1), creates the owner with `create_user(session, "", "")` (user 1 with default settings and "Main gym"), then yields a `Session` |
| `outbox` | function, **autouse** | Replaces `approvals.send_email` with a list, so approval emails are collected instead of sent |
| `approval_token(message)` | helper | The token from the link in an approval email |
| `logged_in_client(username, password, outbox)` | helper | A `TestClient` with `base_url="https://testserver"` (the session cookie is `Secure`, so it isn't sent over plain http) that has logged in **and approved** the login with the emailed link |
| `anonymous_client` | function | `app.dependency_overrides[get_session] = lambda: session`, so API requests use the test DB; yields a client that **isn't** logged in; clears the overrides afterwards |
| `client` | function | Logged in as the owner. Almost every test uses this. |
| `mom_client` | function | Creates user `mom`/`mom` and returns a client logged in as her, for tests that check users can't see each other's data |
| `gym_id` | function | Returns the owner's "Main gym" (an idempotent create of the gym every user already has) |
| `muscle_group_id` | function | Creates "Chest", returns its id |
| `lift_id` | function | Creates "Bench" in Chest, returns its id |

Because tables are truncated **before** each test (not after), the last test's data stays in `lifts_test` for inspection if something fails.

---

## Every test

### `test_health.py` (1)
| Test | Checks |
| --- | --- |
| `test_health_returns_ok` | `GET /api/health` → 200 `{"status": "ok"}`. Uses its own `TestClient` with no database. |

### `test_auth.py` (59): logins, approvals and separate data
| Test | Checks |
| --- | --- |
| `test_password_hash_round_trip` (×3) | Blank, short and long passwords verify; a wrong one doesn't; the password isn't in the stored hash |
| `test_same_password_hashes_differently_each_time` | Random salt |
| `test_owner_logs_in_with_blank_fields_after_approval` | Blank fields → 202 pending; `/auth/me` 403 and data 401 until the link is approved, then both work |
| `test_wrong_credentials_are_401` (×3) | Wrong password, unknown user, missing password → 401 with the same message; still logged out |
| `test_username_ignores_case_and_spaces` | `" Mom "` logs in as `mom` |
| `test_password_is_case_sensitive` | `Mom` ≠ `mom` for passwords |
| `test_session_cookie_is_httponly_secure_and_only_its_hash_is_stored` | Cookie flags; the stored `token_hash` isn't the token; the approval token is hashed too |
| `test_wrong_password_sends_no_email` | No email for a wrong password |
| `test_approval_email_says_who_which_device_and_has_the_link` | Subject, `iPhone, Safari`, the first `X-Forwarded-For` IP, and `{APP_URL}/approve/{token}` |
| `test_owner_email_says_blank_username` | "you (blank username)" in the subject |
| `test_link_uses_app_url_not_the_request_host` | A forged `Host` header doesn't change the link |
| `test_approval_page_shows_the_request` | `GET /auth/approvals/{token}` → pending, username, device |
| `test_approving_works_without_being_logged_in` | A browser with no cookie can approve; it isn't logged in by doing so |
| `test_deny_deletes_the_login` | Denied → no login row, the device gets 401, the link 404s |
| `test_link_works_once` | A second decision → 409; the first one stands |
| `test_expired_link_cant_approve_and_the_device_is_logged_out` | After 15 minutes: status expired, 409 to approve, `/auth/me` 401 |
| `test_unknown_link_is_404` | GET and POST |
| `test_approval_emails_are_capped_per_hour` | The 6th correct login in an hour → 429, no 6th email |
| `test_email_cap_is_per_account` | With the owner's allowance used up, Mom still gets 202 |
| `test_failed_email_leaves_no_login` | Sending raises → 503 and nothing stored |
| `test_cancelling_a_pending_login` | Logout while waiting deletes it |
| `test_describe_device` (×7) | iPhone Safari/Chrome, Android Chrome, Mac Safari, Windows Edge, curl, none |
| `test_data_endpoints_need_a_login` (×13) | Every data GET → 401 without a login |
| `test_writes_need_a_login` | POST, PATCH, DELETE → 401 |
| `test_health_needs_no_login` | `/api/health` stays public |
| `test_bogus_cookie_is_401`, `test_expired_session_is_401` | Unknown or expired tokens don't work |
| `test_logout_ends_the_session` | 204, session row deleted, then 401 |
| `test_logout_when_logged_out_is_fine` | 204 |
| `test_logout_only_ends_this_device` | The other user stays logged in |
| `test_other_users_lists_are_empty` | Mom sees none of the owner's muscle groups, lifts, machines, sets, calendar, split or relative strength, and has her own gym |
| `test_other_users_items_are_404` | 12 attempts to read, change, delete or reference the owner's lift, muscle group, machine, gym or set all → 404 |
| `test_owner_data_is_unchanged_by_the_other_user` | Mom's settings and split changes don't touch the owner's |
| `test_both_users_can_use_the_same_names` | Both can create "Chest" (201 each) |
| `test_new_username_is_trimmed` | `create_user` trims the username |
| `test_new_user_gets_every_starter_muscle_group` | `add_starter_muscle_groups` on a new user adds the whole starter list, in order |
| `test_starter_groups_skip_names_the_user_already_has` | A name the user has in any case, even archived, isn't added again (and stays archived); their other groups are kept |

### `test_metadata.py` (22): idempotent create, archive, rename, move, also works
| Test | Checks |
| --- | --- |
| `test_create_returns_201_for_new_item` | A new muscle group → 201 |
| `test_create_matching_name_returns_existing_with_200` | `"  cHEST "` after `"Chest"` → 200, same id, original name, still one group |
| `test_create_trims_whitespace_from_stored_name` | `"  Back  "` is stored as `"Back"` |
| `test_create_rejects_blank_name` | `"   "` → 422 |
| `test_lift_names_are_unique_per_muscle_group` | "Curl"/"curl" in Biceps is one lift; "Curl" in Forearms is a new one |
| `test_machine_names_are_unique_per_gym` | The same rule, per gym |
| `test_create_lift_with_unknown_muscle_group_is_404` | Bad `muscle_group_id` → 404 |
| `test_archived_items_are_hidden_from_lists_by_default` | Archived groups are hidden; `include_archived=true` shows them |
| `test_creating_an_archived_name_unarchives_it` | POSTing an archived name → 200, unarchived |
| `test_unarchive_via_patch` | `PATCH {"archived": false}` unarchives |
| `test_archived_lifts_are_hidden_from_lift_list` | The lift list filters archived; `include_archived` includes them |
| `test_sets_on_archived_machine_still_appear_in_records` | Archived machine: gone from `/machines`, still in records with `archived: true` |
| `test_rename_changes_display_name` | `chest` → `Chest` (a case-only rename of the same item) is allowed |
| `test_rename_onto_another_items_name_is_409` | Renaming "Back" to "CHEST" → 409 |
| `test_patch_unknown_id_is_404` | PATCH on a missing id → 404 |
| `test_lift_moves_to_another_muscle_group_with_its_sets` | PATCH `muscle_group_id` → the lift is listed under the new group only, and its set history comes along |
| `test_moving_onto_a_lift_with_the_same_name_is_409` | The target group has "squat" → 409, and the lift stays where it was |
| `test_moving_to_an_unknown_or_other_users_muscle_group_is_404` | A missing group id, or Mom's group → 404 |
| `test_also_works_is_saved_without_its_own_group_or_repeats` | New lifts start with `[]`; `[glutes, quads, hams, glutes]` on a Quads lift is saved as `[glutes, hams]`, and records return it |
| `test_moving_a_lift_onto_a_group_it_also_works_drops_that_group` | Squat (Quads, also Glutes) moved to Glutes → `also_works_ids` is `[]` |
| `test_also_works_with_an_unknown_or_other_users_group_is_404` | A missing id, or Mom's group → 404, and nothing is saved |
| `test_muscle_groups_list_their_latest_set_date` | `last_performed_on` is the latest dated set over the group's lifts (an archived lift's too, an undated set ignored); `null` with no sets |

### `test_records.py` (19): Epley, records, new-best flag, progress
| Test | Checks |
| --- | --- |
| `test_estimated_one_rep_max_rounds_to_half` (×4, parametrised) | 185×5→216, 100×1→103.5, 100×8→126.5, 72.5×9→94.5 (half rounds up) |
| `test_estimated_one_rep_max_is_none_for_plates` | Plates → `None` |
| `test_keeps_most_reps_per_weight_sorted_heaviest_first` | One row per weight, the most reps kept, heaviest first, est. 1RM present |
| `test_tie_on_reps_prefers_most_recent_date` | Equal reps → the newer date holds the record |
| `test_tie_on_reps_prefers_dated_over_undated` | Equal reps → a dated set beats an undated one |
| `test_undated_set_can_hold_the_record` | An undated 16 reps beats a dated 12 |
| `test_history_is_newest_first_with_undated_last` | History order, and `last_performed_on` |
| `test_mixed_units_on_one_machine_are_kept_separate` | `8` plates / lbs / kg → three separate unit sections, most recent unit first, no 1RM for plates |
| `test_sets_without_machine_form_their_own_group` | A null machine is its own group |
| `test_machine_groups_ordered_by_most_recent_use` | Group order by the newest set; undated last |
| `test_records_for_lift_with_no_sets` | `machine_groups: []` |
| `test_records_for_unknown_lift_is_404` | 404 |
| `test_records_only_include_this_lift` | Another lift's sets aren't included |
| `test_new_record_flag` | `is_new_record`: first at a weight ✅, beat ✅, tie ❌, worse ❌, other unit ✅, no machine compared separately |
| `test_progress_has_one_point_per_day_oldest_first` | The day's best est. 1RM per date; undated skipped |
| `test_progress_for_plates_uses_heaviest_weight` | Plates chart the heaviest weight |

### `test_sets.py` (7): set validation
| Test | Checks |
| --- | --- |
| `test_reps_must_be_positive` | `reps: 0` → 422 |
| `test_weight_supports_half_increments` | `72.5` round-trips exactly |
| `test_unknown_unit_is_rejected` | `"stone"` → 422 |
| `test_patch_changes_only_sent_fields` | PATCH only touches the fields sent |
| `test_patch_can_clear_nullable_fields` | `machine_id: null`, `performed_on: null` clear them |
| `test_patch_rejects_null_for_required_fields` | `reps: null` → 422 |
| `test_delete_set` | 204, then gone, then a second delete → 404 |

### `test_settings.py` (5)
| Test | Checks |
| --- | --- |
| `test_defaults` | `{default_unit: lbs, theme_base: system, theme_accent: blue, rep_range_min: 6, rep_range_max: 8}` |
| `test_patch_changes_only_the_fields_sent` | Changing the unit leaves the theme alone, and vice versa; the change persists |
| `test_unknown_theme_values_are_rejected` | Unknown base/accent → 422, `null` → 422, nothing changes |
| `test_rep_range_can_change_one_end_at_a_time` | `{rep_range_max: 10}`, then `{rep_range_min: 8}` |
| `test_rep_range_min_cannot_pass_max` | min 9 with max 8 → 422; 0 and 51 → 422; nothing changes |

### `test_body.py` (26)
Uses `TODAY = "2026-10-01"` and a profile of male, born 1996-10-02 (29 on that day), 180 cm, 80 kg.

| Test | Checks |
| --- | --- |
| `test_age_counts_the_birthday_only_once_it_has_happened` | 29 the day before, 30 on the day |
| `test_mifflin_st_jeor` | 1780 male, 1614 female for 80 kg / 180 cm / 30 |
| `test_calorie_targets_round_to_10` | 1780, 2760, 2260, 3060 at moderate |
| `test_body_fields_save_and_clear` | PATCH saves the fields; `weight_kg: null` clears only that one |
| `test_invalid_body_values_are_rejected` (×5) | Height 30, weight 500, a future birth date, sex "other", `activity_level: null` → 422 |
| `test_nothing_entered_yet` | All empty (incl. water and score), all four fields `missing` |
| `test_full_profile` | Calories 1780/2770/2270/3070, protein 128–176, water 2800/3300 |
| `test_relative_strength_uses_best_1rm_in_each_lifts_unit` | Best set per lift, kg vs lbs bodyweight, plates left out, no grades without sex or a Barbell machine |
| `test_automatic_uses_the_machine_trained_on_most_days` | Smith (3 days) beats a heavier Barbell (1 day); machines aren't graded |
| `test_picking_a_machine_on_the_lift` | PATCH `strength_machine_id` → Barbell, 1.26× Intermediate, score 63; `null` → back to automatic |
| `test_picking_an_unknown_machine_is_404` | Unknown machine id → 404 |
| `test_standard_for` (×8) | Name + machine matching, including exclusions (incline, Smith, leg curl, Romanian, no machine) |
| `test_grade_levels_and_scores` | Beginner 16.7, Intermediate 62.5, Elite 100, the women's table, `level_for_score` |
| `test_water_target` | 2800 ml, 3300 on training days |
| `test_standards_guide_lists_every_graded_lift` | `GET /body/standards` has one entry per standard; barbell bench in full |

### `test_today.py` (16)
Uses `TODAY = "2026-10-01"` (a Thursday), Chest (Bench, Fly, Dips) and Back (Row), and Cable/Barbell machines.

| Test | Checks |
| --- | --- |
| `test_best_is_the_highest_1rm_and_the_goal_adds_a_rep` | 185 × 7 beats 185 × 6 and 175 × 8 by 1RM; goal 185 × 8 |
| `test_best_ignores_sets_under_5_reps` | A 225 × 2 double doesn't count; best 185 × 6, goal 7 reps |
| `test_with_no_5_rep_sets_best_falls_back_to_any` | Only doubles/triples → the best of those |
| `test_past_the_top_of_the_range_move_up_one_increment` | 55 × 9 with a 50 → 55 history → 60 × 6, `move_up` |
| `test_moving_up_to_a_weight_already_tried_aims_to_beat_it` | Old 60 × 5 → 60 × 6; after 60 × 7 becomes the best → 60 × 8 |
| `test_increment_defaults_by_unit_and_range_comes_from_settings` | Range 8–12, one kg weight → 22.5 kg × 8 |
| `test_switching_machines_today_switches_the_whole_card` | The hammer curl bug: Barbell today → header, best and goal all on Barbell |
| `test_first_time_on_a_machine_has_no_best_yet` | A new machine today → no best, no goal |
| `test_uses_the_machine_used_most_recently` | Barbell (most recent) beats an older cable history |
| `test_usual_lifts_are_the_two_done_on_the_most_days` | Top 2 by days; a tie goes to creation order; the rest in `other_lifts` |
| `test_more_days_beats_more_recent` | Frequency first; lifts outside the 6 weeks aren't usual |
| `test_a_lift_done_today_joins_the_main_list` | Done-today lift added after the usual ones; totals and PR flag |
| `test_rest_day_points_to_the_next_training_day` | No groups → `next_training` = Saturday's Back |
| `test_archived_lifts_and_groups_are_left_out` | Archived group and lift are hidden |
| `test_machine_lifts_are_about_that_machine_most_recent_first` | `GET /machines/{id}/lifts`: only that machine's sets; order; archived and never-done lifts left out |
| `test_machine_lifts_of_another_user_or_unknown_machine_are_404` | Another user's machine and an unknown id → 404 |

### `test_calendar.py` (6)
| Test | Checks |
| --- | --- |
| `test_empty_calendar` | `[]` with no sets |
| `test_days_are_newest_first_with_counts` | Date order, `set_count`, lift grouping, machine names |
| `test_pr_rules` | First ✅, beat ✅, tie ❌, worse ❌, other unit ✅; `pr_count` per day |
| `test_prs_follow_date_order_not_entry_order` | Backdated entries replayed by date |
| `test_undated_sets_are_hidden_but_count_as_earlier_history` | An undated 16 makes a later dated 12 not a PR, and the undated day isn't shown |
| `test_lifts_grouped_in_order_first_trained` | Lift order within a day; no-machine sets have `machine_name: null` |

### `test_split.py` (5)
| Test | Checks |
| --- | --- |
| `test_default_split_is_seven_rest_days` | 7 empty days |
| `test_put_replaces_the_whole_split` | Days left out of a PUT become rest days; GET matches |
| `test_duplicate_ids_in_a_day_are_ignored` | `[chest, chest]` → `[chest]` |
| `test_unknown_muscle_group_is_404_and_changes_nothing` | 404 and the previous split is intact |
| `test_invalid_weekdays_are_rejected` | Weekday 7 → 422; a repeated weekday → 422 |

### `test_insights.py` (8)
Uses `TODAY = "2026-10-01"`, so the 3-week window is Sep 11 – Oct 1, the last 7 days are Sep 25 – Oct 1 and the 7 before are Sep 18 – 24. Bench and Fly are under Chest, Row under Back.

| Test | Checks |
| --- | --- |
| `test_lift_with_no_pr_in_last_3_weeks_is_plateaued` | Only non-PR sets in the window → plateaued |
| `test_a_pr_in_the_window_clears_the_plateau` | A PR in the window → not plateaued |
| `test_window_starts_20_days_before_today` | A set on Sep 11 counts (flagged); one on Sep 10 is just outside (not flagged) |
| `test_lifts_never_trained_are_not_plateaued` | No sets → empty list |
| `test_sets_are_counted_per_muscle_group_in_both_weeks` | Sets on both edges of each window count in the right one; two lifts in one group add up; a second group gets its own entry |
| `test_sets_outside_the_two_weeks_or_undated_are_not_counted` | 15 days back, after today, and undated → no entries |
| `test_sets_on_an_archived_lift_still_count` | Archiving the lift doesn't drop its recent sets |
| `test_groups_a_lift_also_works_get_half_a_set` | Bench also working Back: 3 sets give Chest 2 + 1 and Back 1 + 0.5 |

---

## Writing a new test

- Put it in the file for its area (or a new `test_<area>.py`).
- Use the **`client`** fixture and make real requests. Build data through the API (`client.post(...)`) or the `gym_id`, `muscle_group_id` and `lift_id` fixtures.
- Small helpers at the top of a test file keep tests readable (e.g. `log_set`, `get_records`, `rows` in `test_records.py`).
- **Never depend on today's date.** Pass explicit dates, and for insights and Today pass `?today=`.
- Name tests as sentences describing the behaviour: `test_tie_on_reps_prefers_most_recent_date`.
- Test the error paths: 404 for every id the endpoint accepts, 422 for invalid input.
- New endpoints that take an id: add a case to `test_other_users_items_are_404` in `test_auth.py` (use `mom_client` on the owner's id). New data endpoints: add the path to `test_data_endpoints_need_a_login`.
- If you add a table, add it to the `TRUNCATE` statement in `conftest.py`.

---

## Manual checks

There are no automated UI tests. After UI changes, run `npm run build && npm run lint`, then click through the affected screens. A full smoke test:

1. **Home:** full-width rows, each with the figure zoomed onto its muscle in the right half (male or female per Body stats; Legs shows the whole leg). Today's split groups are first with TODAY, and their figures are clearly visible on the tint. No OVERDUE labels.
2. **Muscle group:** lifts with last dates. "+ Add lift" with an existing name in another case doesn't duplicate. Edit → rename → archive (confirm) → back home.
3. **Lift:** machine cards, records `185 lbs × 5   Sep 25`, 1RM on the right (none for plates), approximate `7~`, chart with tappable points, History opens.
4. **Log set:**
   - the last machine and unit are preselected, and the date is today,
   - "Add “name”" creates a machine, and the exact name of an existing one in another case selects it,
   - saving a better set shows the green "New best at … !",
   - refreshing doesn't show the banner again.
5. **Edit set:** change reps → "Set updated". Delete → confirm → "Set deleted", with no "Not found" flash.
6. **Calendar:** grid, today outlined, tap a day → details with PR badges and lift links; tap again or ✕ to close.
7. **Settings:** order is muscle groups, split, theme, default unit; the default unit switches instantly; Weekly split → change a day → Save split → Home reflects it; add a muscle group.
8. **Tabs:** tap each tab (it slides in); swipe left/right across Insights/Today/Home/Calendar/Settings.
9. **Swipe back:** on a lift page swipe right → muscle group, again → Home (each slides in from the left); same on Weekly split → Settings. The log/edit set forms don't swipe.
10. **Themes:** in Settings → Theme, try each background and a few accents (buttons, Home tiles, calendar, chart); on System, toggle macOS/iOS dark mode; reload and check there's no flash of the old colours.
11. **Narrow screen:** 320px and 390px in DevTools' device mode.
12. **Today:** a tab per muscle group (name only), 2 lifts each with Best and Goal; switching tabs keeps your place after logging; Log set → save → back on Today with the banner and Done on the card; Cancel returns to Today; Show all; change Target reps in Settings and the targets update; on a rest day, the next training day shows.
13. **Body stats + Insights:** Insights first shows the setup prompt; enter sex, date of birth, height and weight in ft/lbs, Save, follow the link to Insights and check the strength score, Your numbers (water, no age/BMR) and graded relative strength; on a lift with two machines, change "Relative strength uses" and see Insights follow; open "Which lifts get a grade?"; switch to cm/kg and the values convert; the Settings row shows `5'10" • 165 lbs`.
14. **Logins:** opening the app logged out shows the login page with no tab bar; a wrong password shows "Wrong username or password"; blank fields show "Waiting for approval" and the uvicorn output prints the email; opening its link in another browser (or a private window) shows the request with Approve/Deny; Approve → the waiting page opens the app within 3 seconds; opening the link again shows "Approved" with no buttons; Settings → Account shows who is logged in; Log out (confirm) returns to the login page; logging in as `Mom` shows only her data (empty calendar), with nothing left from the previous user; deleting the session in the database (`DELETE FROM login_sessions`) and then tapping a tab returns to the login page.

---

## Headless Chrome screenshots

A way to "see" pages from the command line, used during development without adding dependencies (e.g. Playwright). It needs Google Chrome installed.

```bash
cd frontend
npm run build
# A test page with phone-width iframes, served from the same origin
cat > dist/_phone.html <<'EOF'
<!doctype html><html><body style="margin:0;background:#888;display:flex;gap:12px;padding:12px">
<iframe src="/" width="360" height="760" style="border:0"></iframe>
<iframe src="/lifts/1" width="360" height="760" style="border:0"></iframe>
</body></html>
EOF
npx vite preview --port 5179 --strictPort &      # needs the API on :8000 for data
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu \
  --hide-scrollbars --virtual-time-budget=8000 --force-device-scale-factor=2 \
  --window-size=770,790 --screenshot=/tmp/phones.png "http://localhost:5179/_phone.html"
rm dist/_phone.html; kill %1
```

Lessons learned:
- **Use `vite preview`, not the dev server.** The dev server's live-reload websocket keeps `--virtual-time-budget` waiting forever.
- **Use iframes for narrow widths.** Headless Chrome won't make a window narrower than about 500px.
- **Serve the test page from the same origin.** A `file://` page's iframes can't load data in time.
- **macOS has no `timeout` command.** If Chrome might hang, run it in the background and kill it after a delay.
- `--dump-dom` instead of `--screenshot` prints the rendered HTML, which is handy for checking text and input values.
- To screenshot a state that needs a tap (an open panel, a selected day), temporarily initialise that state from the URL in the component, build, screenshot, then revert the change.
