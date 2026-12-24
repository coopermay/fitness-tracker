# Design decisions

A log of the significant choices made while building Lift Tracker: what was decided, why, and what it costs. When you make a new choice between real alternatives, add an entry at the end using the same format.

**Format:** each entry has a **Decision**, the **Why**, and the **Consequences** (including trade-offs you should know about).

---

## 1. One repository, Docker Compose for everything
**Decision:** Backend, frontend, database config, scripts and docs live in one repo. Docker Compose runs Postgres in development, and runs the whole stack in production.
**Why:** One place to change a feature end to end. The same Compose file runs on a Mac and on a home server.
**Consequences:** You need Docker Desktop even for development. The dev servers and the Docker stack share one database.

## 2. PostgreSQL even in development
**Decision:** Use Postgres 16 everywhere. No SQLite for dev or tests.
**Why:** Features used here behave differently or don't exist in SQLite: expression indexes (`lower(trim(name))`), the enum type, `IS NOT DISTINCT FROM`, `NULLS LAST`, check constraints.
**Consequences:** Tests need the `db` container running.

## 3. SQLModel tables, separate Pydantic API schemas
**Decision:** `app/models.py` defines tables. `app/schemas.py` defines request/response bodies separately, rather than reusing table classes as API models.
**Why:** The API shape differs from storage. Weights are `Decimal` in the database but plain numbers in JSON, responses add computed fields like `last_performed_on` and `is_new_record`, and create/update bodies need different validation.
**Consequences:** Two places to update when a field changes (three, counting the frontend's `types.ts`).

## 4. Case-insensitive unique names, enforced by the database
**Decision:** Metadata names are unique on `lower(trim(name))` within their scope, via unique **expression indexes**. Stored names keep their casing but are trimmed.
**Why:** It prevents near-duplicates like "Chest" / "chest " that would split your history. Enforcing it in the database means no code path can bypass it.
**Consequences:** `app/names.py` must mirror the index expression exactly. `alembic check` can't compare expression indexes and always reports them as changed (a known false positive).

## 5. Idempotent create
**Decision:** POSTing a name that already exists in scope returns the existing item with **200** (and unarchives it if needed). A genuinely new item gets **201**.
**Why:** The UI's "type a name and tap Add" flows (lifts, muscle groups, machines in the combobox) can't create duplicates, and there's no error to handle when a name already exists.
**Consequences:** Clients must accept both 200 and 201. You can't create two items with the same normalised name in one scope, ever.

## 6. Archive metadata, never delete it
**Decision:** Gyms, muscle groups, lifts and machines have an `archived` flag. They're hidden from lists by default but never deleted. Sets can be hard-deleted.
**Why:** Deleting a lift or machine would orphan or destroy history. Archiving keeps old sets meaningful.
**Consequences:** Lists take `?include_archived=true`. Foreign keys have no `ON DELETE CASCADE`, since nothing is deleted. Archived machines still appear on lift pages (labelled), and archived items can still be referenced by the split.

## 7. Exact decimal weights
**Decision:** `weight_value` is `NUMERIC(7,2)` in Postgres and `Decimal` in Python. API input is validated as a decimal with at most 2 decimal places. Output is a JSON number.
**Why:** `72.5` must stay `72.5`. Comparing weights for records and PRs must be exact, which floats can't guarantee.
**Consequences:** Weights max out at 99999.99. The frontend validates the same shape (`^\d{1,5}(\.\d{1,2})?$`).

## 8. Never convert units
**Decision:** Record exactly what the machine shows (`lbs`, `kg`, or `plates` per side). Compare only within lift + machine + unit.
**Why:** Machine stacks are often mislabelled or non-linear, and plates per side isn't a weight at all. Converting would invent precision that isn't there.
**Consequences:** One machine can have several unit sections on a lift page. Est. 1RM is null for plates. Charts are per unit.

## 9. Machines are independent of lifts, and optional on a set
**Decision:** `machines` relate to `gyms`, not lifts. A set's `machine_id` is nullable.
**Why:** In a real gym one cable station serves a dozen exercises. Some sets (bodyweight, or old notes) have no machine.
**Consequences:** "No machine" is its own group everywhere. The machine picker lists every machine, ordered by recent use for the current lift.

## 10. Undated sets are allowed
**Decision:** `performed_on` is nullable.
**Why:** Imported history from a notes app had sets with unknown dates, and losing them would lose real records.
**Consequences:** A single ordering rule (`recency_key`) is used everywhere. Undated sets are treated as oldest, never appear on the calendar or charts, and still count as history for PRs.

## 11. Records are computed on read
**Decision:** There's no stored "records" table. `GET /lifts/{id}/records` computes everything from the sets each time.
**Why:** It's always consistent. Editing or deleting a set can't leave a stale record behind, and single-user data volumes make it cheap.
**Consequences:** The calendar and insights endpoints load **all** sets on every request. That's fine for years of one person's training, but would need SQL aggregation at a much larger scale.

## 12. PR rule: the first set at a weight counts
**Decision:** A set is a PR (and a "new best") if it's the first at its lift + machine + unit + weight, or beats the previous most reps there. Ties don't count. (This was the user's choice over "must beat a previous set" and "only new heavier weights".)
**Why:** It matches the "New best at 185 lbs!" banner, so the calendar and the banner agree.
**Consequences:** Imported history shows nearly every set as a PR. Plateau detection only fires when you repeat weights without beating them.

## 13. Seed idempotency: match metadata by name, skip sets if any exist
**Decision:** The seed script creates metadata only when the name is missing, and imports sets only if the owner has no sets yet.
**Why:** Sets have no natural key, since two identical sets on one day are legitimate. Matching them would either drop real data or duplicate it.
**Consequences:** If you log a set before seeding, the seed imports **no** sets. The seed never unarchives anything.

## 14. Settings is one row per user
**Decision:** The `settings` table has one row per user, keyed by `user_id` and created with the user. Until migration `0007_users` it was a single row, `id = 1`.
**Why:** It's simple, typed and transactional, with no key/value parsing.
**Consequences:** Adding a setting means adding a column (and a migration).

## 15. Weekly split stored as rows, replaced as a whole
**Decision:** `split_days(weekday, muscle_group_id)` has one row per pairing. `PUT /split` replaces the whole week.
**Why:** The UI edits the week as a draft and saves it all at once. Replacing everything is simpler and has no partial-update edge cases.
**Consequences:** A PUT that leaves out a weekday turns it into a rest day.

## 16. "Today" comes from the client
**Decision:** `GET /insights?today=YYYY-MM-DD` takes the date from the phone, and only falls back to the server's date if it's missing.
**Why:** The server runs on UTC, which is already tomorrow on a US evening. The 3-week plateau window depends on the exact date.
**Consequences:** The insights cache key includes the date, so it naturally refreshes the next day.

## 17. Same origin, no CORS
**Decision:** The browser only talks to one origin: Vite's dev server in development, nginx in production. Both proxy `/api` to the backend.
**Why:** It avoids CORS configuration entirely, and the backend can stay unpublished in Docker.
**Consequences:** A future native app would call the API directly and would need CORS or a different setup at that point. The API itself is already a clean standalone REST service.

## 18. TanStack Query with long-lived metadata caches
**Decision:** Metadata, split and settings queries use `staleTime: Infinity`. Mutations explicitly invalidate (or overwrite) what they change. Records, calendar and insights use the default stale time.
**Why:** Metadata rarely changes and is only ever changed through this app, so refetching it is wasted work.
**Consequences:** Every mutation must invalidate the right keys. The [invalidation matrix](../06-frontend/data-layer.md#invalidation-matrix) is the source of truth. A change made outside the app (e.g. through `/docs`) needs a page reload to show up.

## 19. React Router in declarative mode
**Decision:** Use `BrowserRouter` / `Routes` / `Route` / `Link`, not the data-router or framework modes.
**Why:** It's the simplest mental model, and data loading is already handled by TanStack Query.
**Consequences:** No route loaders or actions. Pages fetch with hooks and show their own loading states.

## 20. Full-page forms, not bottom sheets
**Decision:** Logging and editing a set happen on their own routes (`/lifts/:id/log`, `/lifts/:id/sets/:setId`).
**Why:** It's simpler, the phone's back button behaves naturally, and it's comfortable one-handed.
**Consequences:** After saving, the form navigates back with `replace: true` and passes a flash message through router state.

## 21. Hand-drawn SVG (charts, icons, body figure)
**Decision:** The progress chart, tab-bar icons, back chevron and body figure are inline SVG written by hand. There's no chart or icon library. (The user chose this over Recharts.)
**Why:** No dependencies, full control over styling and dark mode, and it was a learning goal.
**Consequences:** Features like axis ticks or zoom have to be built by hand if wanted.

## 22. Plain CSS modules with design tokens
**Decision:** Each component has a `*.module.css`. Shared colours and sizes are CSS variables in `index.css`, with dark-mode overrides. There's no Tailwind or UI kit.
**Why:** It's conventional and easy to learn, and switching every colour at once (dark mode, then themes) is just a different set of variable values.
**Consequences:** New colours should become tokens, not hard-coded hex values (the few exceptions are documented in [Styling](../06-frontend/styling.md)).

## 23. Installable PWA without offline support
**Decision:** There's a web app manifest and icons, but no service worker.
**Why:** Installing to the home screen was wanted. Offline support was explicitly out of scope.
**Consequences:** The app needs a network connection to the server. Android's full "Install app" prompt needs HTTPS (e.g. via `tailscale serve`).

## 24. Calendar: sets per day, newest week at the top
**Decision:** It's a GitHub-style heatmap turned vertical: one row per week, Sunday to Saturday across, newest at the top. Colour = sets logged that day. PRs are shown only in the tap details. The weekly split in Settings is also listed Sunday first, but the API keeps numbering weekdays Monday = 0 (Python's `date.weekday()`), so only the display changed.
**Why:** It's readable on a phone and opens on the current week. "Sets logged" mirrors GitHub's contribution count.
**Consequences:** The scale is relative to your busiest day. The range starts at the month of your first set (the week of its 1st), or this month for a new user, with no minimum: a 12-week minimum used to fill new users' calendars with empty weeks.

## 25. Tests run against real Postgres through real migrations
**Decision:** pytest creates a `lifts_test` database, runs Alembic **down then up** once per run, and truncates tables before each test.
**Why:** It tests the migrations themselves, and the database constraints, which are part of the business rules.
**Consequences:** Tests need the db container. Each run is a few seconds, not milliseconds.

## 26. uv for Python, installed with the official installer
**Decision:** Python dependencies are managed by `uv` (`pyproject.toml` + `uv.lock`). Never use `pip` directly.
**Why:** It's fast and reproducible, and installs the right Python (3.12) itself.
**Consequences:** On the Intel Mac this was built on, `brew install uv` failed, so the official installer (`curl … | sh`) is the documented route.

## 27. Swipe between tabs, with a slide-in animation
**Decision:** Left/right swipes change tabs on the tab pages. The new page slides 48px in from the side and fades in. Tapping a tab slides the same way. (The user chose "swipe then slide" over following the finger.)
**Why:** It feels native without the complexity, and conflicts with vertical scrolling, of a drag-to-follow carousel.
**Consequences:** The page wrapper is keyed by path, so every navigation remounts the page. Nested pages swipe differently; see 30.

## 28. Hidden scrollbars
**Decision:** Scrollbars are hidden globally with CSS. Scrolling still works.
**Why:** It feels more like a native app.
**Consequences:** On desktop there's no visual scroll cue. iOS may still flash its own thin indicator on the main page.

## 29. Home tiles keep their height (superseded by 44)
**Decision:** The TODAY label is a small corner label beside the figure's head. Tiles keep `12px` padding and a `132px` minimum height.
**Why:** All eight muscle group tiles should fit on one phone screen (the user asked for this when extra padding made the tiles taller).
**Consequences:** Don't add vertical padding to tiles for new labels; find room in the corners instead.

## 30. Swipe right to go back, wherever there's a back link
**Decision:** On a nested page, swiping right goes to the same place as the page's `BackLink` (lift → muscle group → Home, weekly split → Settings), sliding in from the left. Each `BackLink` registers its target with App through a small context. Pages without a back link (the set forms) don't swipe.
**Why:** The user asked to swipe out of pages like a native app. Going to the back link's target rather than `history.back()` means a deep link or a fresh app launch still goes to the logical parent. Tying it to `BackLink` keeps one source of truth for "where back goes". Leaving the forms out means a half-filled set can't be lost by an accidental swipe.
**Consequences:** Every new nested page gets swipe-back for free by using `BackLink`. In mobile Safari (not the installed app), the browser's own edge-swipe can also go back through history; started away from the screen edge, the app's swipe is used.

## 31. The weekly split and theme have their own pages
**Decision:** Settings shows rows for the weekly split and the theme that open `/settings/split` and `/settings/theme`, instead of the editors inline. Settings is ordered muscle groups, weekly split, theme, default unit (the user's order). (Since [decision 46](#46-second-polish-pass-quieter-controls-one-list-style) the rows sit together in one card and show the current choice.)
**Why:** The user asked for it. It keeps Settings short as it grows.
**Consequences:** The routes are nested under `/settings`, so the Settings tab stays highlighted there. Both pages have a `BackLink`, so swiping right returns to Settings.

## 32. One alert: lifts with no PR in 3 weeks
**Decision:** The only alert is the **Plateau** pill on a lift's row: the lift was trained in the last 21 days and none of those sets was a PR. The OVERDUE label on Home tiles (muscle groups behind on the weekly split) was removed.
**Why:** The user wanted alerts per lift, not per muscle group, and chose "no new PR in 3 weeks" over "not logged in 3 weeks".
**Consequences:** The split no longer affects insights, so saving it doesn't refresh them. A lift you've stopped doing is never flagged. `GET /insights` returns only `plateaued_lift_ids`.

## 33. Themes: a background base plus an accent, saved on the server
**Decision:** Settings offers a base (System, Light, Dark, Black, Navy) and one of 8 accents, stored as `settings.theme_base` / `theme_accent`. CSS token blocks keyed by `data-base`/`data-accent` on `<html>` do the colouring; the calendar scale and tile tint are derived from the accent with `color-mix()`. The last theme is cached in `localStorage` only so `index.html` can apply it before the first paint.
**Why:** The user chose presets + accent over free colour pickers (every combination stays readable) and kept "System" as the default. Saving on the server means the theme follows you across devices now, and can become per-user when logins are added.
**Consequences:** On today's Home tiles the figure's grey is overridden with a stronger mix of `--text-muted`, because the plain `--figure` blended into the accent tint. New bases/accents need an enum migration plus CSS (see [Styling](../06-frontend/styling.md#accents)). `color-mix()` needs a 2023-or-newer browser (Safari 16.2+, Chrome 111+). The web manifest and icon keep the default blue.

## 34. A Today tab built from one endpoint, with the user's progression rule
**Decision:** The Today tab (next to Home) shows today's split groups, each group's 2 usual lifts (most days trained in 6 weeks), the last session on the most recent machine, and a target. `GET /today` returns all of it in one request. The target follows the user's double progression: beat your best by a rep until you pass the top of a configurable range (default 6–8), then move up by the increment learned from your own history (smallest gap between weights used). Logging from Today returns to Today (`?from=today`).
**Why:** It's the screen used mid-workout on gym Wi-Fi, so one request beats one per lift. The rule and the "2 per group" choice are how the user actually trains; "same 2 lifts most sessions" made frequency the right ranking. The rep range is a setting because it differs between people and programs.
**Consequences:** Progressive-overload suggestions, once out of scope, now exist for Today only. The target ignores today's sets so it doesn't shift while you log. A lift trained on several machines is targeted on the most recent one only. `USUAL_LIFTS_PER_GROUP` (2) is a constant, not a setting.

## 35. Body stats in Settings, with calculations on the server
**Decision:** Settings → Body stats stores sex, date of birth, height, weight (a single current value) and activity level in the settings row, in metric, with an imperial/metric display switch. `GET /body` returns age, Mifflin-St Jeor calorie targets, a protein range and relative strength per lift.
**Why:** The user asked for it as a Settings page, picked those three calculations and a single weight (not a log), and wanted a units switch. **Date of birth instead of age**, so the age stays right after a birthday. Calculations live in Python so they're unit-tested like the rest of the domain logic.
**Consequences:** The body fields will move to a per-user row with the rest of the settings. Relative strength converts **bodyweight** into each lift's unit, so records stay unconverted. There's no weight history yet; a log with a trend could be added later (roadmap).

## 36. The far-left tab is Insights
**Decision:** The last free tab slot became **Insights** (`/insights`), showing the numbers from body stats (Your numbers, Relative strength). Settings → Body stats keeps only the inputs and links to Insights after saving.
**Why:** The user wanted the calculations on their own tab, separate from the form. Insights is also where future analysis (the Progress ideas, maybe the AI coach) can live, instead of reserving an empty slot.
**Consequences:** All five tab slots are used; a new tab means replacing one or widening the grid. The page route `/insights` and the API's `/api/insights` (plateau flags) share a name but are unrelated.

## 37. Today: tabs per muscle group, Best and Goal
**Decision:** The Today page shows one muscle group at a time, with pill tabs (kept in the URL as `?group=`). Each lift card shows **Best** (highest est. 1RM among 5+ rep sets) and a **Goal** from it, replacing "Last" and "Beat". The date and summary lines were removed. The whole card follows the machine you used most recently, counting today.
**Why:** The user found arm and shoulder days too long to scroll, preferred the best set over the last session as the reference, and found the extra text unnecessary. Following today's machine fixed a bug where Today showed one machine and Last/Beat another (seen on hammer curls).
**Consequences:** The goal no longer depends on what you did most recently, only on your best. Sets under 5 reps don't count as "best" unless there's nothing else. The muscle tab row needs `data-no-swipe` so scrolling it doesn't change pages.

## 38. Relative strength on one chosen machine, graded against standards
**Decision:** Each lift's relative strength uses **one machine**: the one picked on the lift page, or automatically the one trained on the most days. Barbell and dumbbell versions of common lifts get a level (Beginner → Elite) from approximate published standards by sex, and graded lifts average into a 0–100 strength score. Insights dropped age and resting calories, and added water and the score.
**Why:** The user tracks machines precisely because numbers differ between them, so mixing machines (taking any machine's best) was misleading. They asked for grades "based on what they should be", and picked standards over ranking lifts against each other.
**Consequences:** Machine lifts are never graded (no fair standard exists), so the score covers free weights only. The standards are approximate and not age-adjusted. Dumbbell standards assume weights are logged **per dumbbell**. Migration 0006 adds `lifts.strength_machine_id`.

## 39. Logins so a second person can use the app
**Decision:** Accounts with a username and password, so the owner's mom can use the app with her own data. The owner's username and password are both **blank**, and Mom's are `mom`/`mom`. Users are created with a script (`scripts/create_user.py`); there's no sign-up page. A new user starts with a copy of the owner's muscle group names and nothing else. A device stays logged in for a year, with Log out in Settings.
**Why:** The owner didn't want to remember a password, and a sign-up page would only invite strangers. The app is going on the public internet so Mom can reach it without installing Tailscale.
**Consequences:** On their own, blank and guessable passwords would let anyone in, so every new device needs the owner's **approval by email** before its login works ([decision 42](#42-new-devices-need-the-owners-approval-by-email)).

## 40. `user_id` on every data table
**Decision:** `gyms`, `muscle_groups`, `lifts`, `machines`, `sets`, `split_days` and `settings` all carry `user_id`, even where it could be found through a parent (a set's lift's muscle group).
**Why:** Every query filters with one `WHERE user_id = …`, with no joins to forget. `get_or_404` requires the user and treats another user's item as missing, so ids reveal nothing. The routers also require a login at the router level, so a forgotten check fails closed.
**Consequences:** Inserts must set `user_id` (the routers always do, from `CurrentUser`). Names are unique per user, so two users can both have "Chest". The migration was checked against a copy of the real data: every endpoint returned exactly what it did before.

## 41. Sessions in the database, token in a cookie
**Decision:** Logging in stores a session row and sets a random token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Only the token's SHA-256 hash is stored. Passwords use scrypt with a random salt. Everything uses Python's standard library.
**Why:** A database row can be revoked (Log out deletes it), unlike a signed token such as a JWT, and it needs no secret key to manage. `HttpOnly` keeps page scripts away from the token, `SameSite=Lax` plus the JSON-only API blocks other sites from making logged-in changes, and hashing means a leaked backup can't be used to log in. No new dependencies.
**Consequences:** Every request does one indexed lookup. Expired sessions stay in the table, ignored, until someone cleans them up. The cookie needs HTTPS, so plain `http://homelab:8080` can't keep a login; use the HTTPS address. `http://localhost` works in development.

## 42. New devices need the owner's approval by email
**Decision:** A correct username and password only start a **pending** login. The server emails the owner the account, a rough device name, the IP address and a link. The link opens an Approve/Deny page that needs no login, works once, and expires after 15 minutes. The waiting device checks every 3 seconds and opens the app once approved. At most 5 approval emails go out per hour for each account (per account, so a bot using the blank owner login can't lock Mom out). The email is sent through the owner's Gmail with an App Password, using Python's `smtplib`. Without the password the email is printed to the server log.
**Why:** It was the owner's idea. It makes blank and simple passwords safe enough to put the app on the public internet (so Mom needs no Tailscale), because the password only picks the account. The link's random token is the proof, so the owner can approve from any browser, including their own phone's very first login. The link's address comes from the `APP_URL` setting rather than the request, so a forged `Host` header can't send it to another site. The hourly cap stops bots from flooding the inbox. Gmail needs no new service or dependency. Approving inside the app (no email) was considered and set aside.
**Consequences:** Anyone who can read the owner's email can approve logins. If Gmail sending fails, the login fails (503) and isn't kept, but devices already logged in carry on. Google can refuse to create an App Password for up to a week on an account it doesn't trust yet; until then the printed link in `docker compose logs backend` works. The device name and IP are only hints: both can be faked. Migration 0008 adds the approval columns to `login_sessions`.

## 43. No dot separators in the interface
**Decision:** Text in the app doesn't join pieces with "·" or "•". It uses words ("175 lbs × 8 on Oct 2", "up from 175 lbs"), commas ("4 sets, 4 PRs"), spacing (a muted date 10px after a record), or layout: two lines instead of one (Insights rows), one set per line (Today), the machine once above its sets (calendar day), a small table (grading guide), a small label above a title (log and edit set).
**Why:** The owner found the dots everywhere looked machine-made, and long dot-joined lines wrapped badly on a phone.
**Consequences:** Short notes that must stay whole ("up from 155 lbs") are `nowrap`, with the space before them outside the `nowrap` part so the line can still break there. The wiki's own page headers still use "·"; that's documentation, not the app.

## 44. Home rows with anatomical figures
**Decision:** Home lists muscle groups as full-width rows, 100px tall, with the name on the left and an anatomical figure on the right half, zoomed onto that group's muscles, which are lit in the accent colour. Every row uses the same zoom, centred on its main muscle; Legs zooms out further to show the whole leg. The figure is male or female from the user's own Body stats (male when unset), seen from behind for back, triceps, glutes, hamstrings and calves. The drawings are adapted from react-native-body-highlighter by Hicham Elabbassi (MIT), kept in `frontend/src/bodyArt/` with their license; only the drawings were taken.
**Why:** The owner found the old block figure stick-like, and eight full figures in a grid repetitive. Rows that each show a different, zoomed part of the body read at a glance. Taller rows were the owner's choice, so the figure takes about half the row; zoom was tuned so back and legs stay recognisable. Ready-made anatomy beat drawing new figures, and copying the drawings in beat adding a library: no dependency, and colours and zooming stay the app's own. Legs stays one group (the owner decided against splitting quads, hamstrings and calves, since lifts like squats and leg press work all of them).
**Consequences:** Home scrolls a little once there are more than about six groups, replacing decision 29's one-screen rule. The app's download grows by about 45 KB compressed. Each part's bounding box is stored with the drawing, so the zoom is computed without measuring the page. Names recognised for figures now include hamstrings and belly/stomach (abs); any group with glute, butt or hip gets the glutes.

## 45. Streak counts planned training days; no chart for plates
**Decision:** The calendar's streak is the number of training days from the weekly split hit in a row (any set that day counts); rest days are skipped, and today doesn't break it until it's over. It shows the current run and the best, in place of the old totals line. Insights shows a Best day: the day with the most PRs (ties to more sets), linking to that day on the calendar. Plates lifts get no progress chart. On Today, the "n/m" counts and ✓ on the group pills are gone, and a group with nothing trained in 6 weeks shows its lifts directly.
**Why:** The owner's choices. A weekly streak was offered but a split-based one matches how they train; plain days-in-a-row would reset on every rest day. The plates chart plotted the heaviest plate count, which rarely changes, so it drew a flat line while the reps went up; hiding it was preferred over plotting a plate-count 1RM or reps. Best day and the streak are worked out in the browser from data the app already loads (`GET /calendar`, the split), so there's no new endpoint.
**Consequences:** The streak uses today's split for all past days, so changing the split rewrites the history it judges; people without a split see a link to set one up. `GET /lifts/{id}/records` still returns `progress` for plates; the app just doesn't draw it.

## 46. Second polish pass: quieter controls, one list style
**Decision:** A second review of the whole interface, aimed at consistency rather than new features:
- **Settings:** Weekly split, Theme and Body stats are one card of three rows, each showing its current choice ("6 days a week", "Black, Blue", `5'10", 165 lbs`). Before, each was its own section with a heading, a hint and a row that repeated the heading ("Edit weekly split").
- **Edit is a pencil icon**, not the word. In a machine card's header the word followed the date ("Dec 15 Edit") and read as one phrase.
- **Lists look the same everywhere:** the lifts in a muscle group are one card, like the lists on Insights and in the split. The machine card's History button is the card's footer, edge to edge.
- **Dates carry the year only when needed:** another calendar year *and* more than six months away. The old rule (any other calendar year) would have added ", 2026" to every date on January 1.
- **No symbol shorthand in text:** the chart caption reads "Est. 1RM 222" and "155 lbs × 13 on Dec 15" (was "155 lbs × 13 → 222"); Insights says "divided by" and links to "Body stats" (was "÷" and "Settings → Body stats"). Chevrons, the close X and the Done check are drawn SVGs, not font characters ("›", "✕", "✓"), which every phone draws differently.
- **Small things:** page titles sit at the same height on every tab; buttons dim when pressed; the focused field is outlined in the accent; PR badges are one pill in one green (`--pr`); a split day shows all its muscle groups instead of "Biceps, Triceps, Forear…"; on a 320px phone a record's date no longer breaks in the middle.

**Why:** The user asked for another full pass to make the app look more professional and clean. Each item was something that differed between pages for no reason, repeated itself, or would have got worse by itself (the dates).
**Consequences:** New rows that open a page use `ChevronRight`; new lists use the bordered-card look; new text avoids "→", "÷" and "+" as shorthand, as well as the dots from [decision 43](#43-no-dot-separators-in-the-interface). There are no automated frontend tests, so the date rule was checked by hand with the browser clock set to January and August 2027.

## 47. A muscle map of the last 7 days; Log set starts at the goal
**Decision:** Insights shows the whole body, front and back, with each muscle shaded by the sets it got in the last 7 days, and a row per muscle group comparing that with the 7 days before. `GET /insights` gained `muscle_group_sets` for it. Separately, "Log set" on a Today card opens the form with the goal's weight and reps already typed in.
**Why:** Both were suggested and the user asked for both. The map answers "what have I neglected this week?" at a glance and reuses the anatomical drawings and the calendar's shading. Rolling 7-day windows were chosen over calendar weeks so the map isn't empty every Sunday. The counting lives in the backend (`insights.py`, with tests) rather than in the page, like the app's other rules. Starting the form at the goal saves typing on every set: hitting the goal is one tap, anything else a small correction. The rows first said "up from 2" in words; the user asked for a green or red arrow with the number instead, so the change is the difference next to a drawn arrow.
**Consequences:** A lift belongs to one muscle group, so Bench shades the chest and not the triceps; secondary muscles would need a new field on lifts. A one-group "Legs" lights the whole lower body, and when "Legs" and "Glutes" both exist their sets add up on the glutes. The goal travels in the URL (`&weight=…&reps=…`), so the form doesn't depend on Today's data being loaded. A prefilled form can be saved without a look, so the numbers are shown as large as before.

## 48. One muscle per group, from a starter list; lifts can move
**Decision:** Muscle groups are single muscles, matching the body drawings: Chest, Back, Shoulders, Biceps, Triceps, Forearms, Abs, Glutes, Quads, Hamstrings, Adductors, Calves. New accounts start with all twelve, instead of a copy of the owner's. A lift can move to another muscle group (from a select on the lift page) and keeps its sets. "Arms" and "Legs" still work as names for anyone who wants one group per limb.
**Why:** Testers saw the body map light the whole leg (one "Legs" group) but only parts of the arm. The owner decided the app is for people who know which muscle a lift trains, so legs split like arms rather than arms merging like legs. Sub-groups were considered and rejected: they'd add a tap to every lift and touch Home, the split, Today and the map, and flat groups already let a split train biceps and triceps on different days. "Hips" isn't a group, because a hip machine works different muscles by direction: abduction and kickbacks are glutes, adduction is the new Adductors group, and hip flexion (knee raises) is filed under Quads, the closest muscle the drawings show.
**Consequences:** A lift has one home group; lifts that work several muscles get an **also works** list (`lifts.also_works_ids`, picked with pills on the lift page), which the body map counts at half a set, the usual way to count secondary muscles. It only feeds the map: the lift still appears in one group's list and once on Today. Moving a lift into a group that already has a lift with the same name is refused (409), since names are unique per group. Existing accounts are given the missing starter groups separately; their own groups and lifts aren't touched except the owner's, which are moved in a one-off migration.

## 49. Home is a queue of what's due
**Decision:** Home lists today's split groups first, then the other muscle groups with the one trained longest ago at the top, so the group you just trained moves to the bottom. A group with no set in 30 days drops below the queue; a group never trained gets 30 days from when it was added before it drops. `GET /muscle-groups` gained `last_performed_on` for this.
**Why:** The user's idea, replacing the fixed creation order now that a full starter list makes Home longer. The 30-day rule was the user's fix for groups someone never trains (a new account starts with twelve), which would otherwise sit at the top forever. Today's split stays pinned because that's what the gym visit is for.
**Consequences:** Logging a set refreshes the muscle groups list, so Home reorders without a reload. Groups trained on the same day keep creation order. Only sets on a group's own lifts count, not "also works", so a group trained only as a secondary muscle still rises up the queue.

## 50. The machine scanner opens from Home and covers the screen
**Decision:** A banner above Home's muscle groups opens the camera. After the photo, a panel over it shows every lift done on that machine with its best set, goal and Log set. There's no separate machine page to browse to. Until the photo can be recognised, you pick the machine from a list.
**Why:** The user's idea: point the phone at a machine and see what to beat. A machine page reachable from other screens was suggested and turned down, because the scanner is how the user wants to get there. The list isn't a stand-in to throw away: recognition will sometimes be wrong or unsure, and "Not this one?" needs it.
**Consequences:** The camera only works over `https`, so not on `http://homelab:8080`. A machine name must stand for one real machine, which is why some were [split](../07-operations/docker-and-deployment.md#splitting-machines). Photos stay in the browser until recognition is built, which will send them to a hosted model.

---

### Template for new entries

```markdown
## N. Short title
**Decision:** What was chosen.
**Why:** The reasons, including alternatives that were rejected.
**Consequences:** Trade-offs, follow-up work, things future changes must respect.
```
