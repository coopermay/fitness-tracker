# Routing and pages

How URLs map to screens (`App.tsx`), and a detailed reference for every page component in [`frontend/src/pages/`](../../frontend/src/pages/). Pages fetch data with hooks from the [data layer](data-layer.md) and assemble [components](components.md).

- [`main.tsx`](#maintsx) · [`App.tsx`](#apptsx)
- Login screens: [Login](#loginpage) and [Waiting for approval](#waitingpage) (shown by `AuthGate`, not routes) · [Approve](#approvepage) (`/approve/:token`)
- Pages: [Insights](#insightspage) · [Today](#todaypage) · [Home](#homepage) · [Muscle group](#musclegrouppage) · [Lift](#liftpage) · [Log set](#logsetpage) · [Edit set](#editsetpage) · [Calendar](#calendarpage) · [Settings](#settingspage) · [Weekly split](#splitpage) · [Theme](#themepage) · [Body stats](#bodypage) · [Not found](#notfoundpage)
- [`FormPage.module.css`](#formpagemodulecss)

---

## main.tsx

**File:** [`frontend/src/main.tsx`](../../frontend/src/main.tsx)
The entry point loaded by `index.html`.

- Creates the single **`QueryClient`** with one default:
  ```ts
  retry: (failureCount, error) => {
    const isClientError = error instanceof ApiError && error.status < 500
    return !isClientError && failureCount < 3
  }
  ```
  Network errors and 5xx responses are retried up to 3 times. 4xx responses (404, 422…) fail immediately, because asking again won't change the answer. That's why an unknown lift shows "Not found" instantly.
- Gives the `QueryClient` a `QueryCache` and a `MutationCache` whose `onError` is `showLoginIfLoggedOut`: any **401** from any query or mutation sets the `['me']` cache to `null`, which makes `AuthGate` swap the app for the login page. That covers a login that expired or was ended on the server while the app was open.
- Renders `<StrictMode><QueryClientProvider><BrowserRouter>` with two top-level routes into `#root`:
  - `/approve/:token` → [`ApprovePage`](#approvepage), **outside** `AuthGate`, so the emailed link works in any browser without logging in.
  - `*` → `<AuthGate><App /></AuthGate>`. [`AuthGate`](components.md#authgate) renders `App` only once this device's login is approved. `App`'s own `<Routes>` sit inside this catch-all route and keep their absolute paths. `StrictMode` runs extra development-only checks (it renders twice in dev to surface impure code).
- Imports `index.css` (global styles and tokens).

---

## LoginPage

**File:** [`pages/LoginPage.tsx`](../../frontend/src/pages/LoginPage.tsx) · **Route:** none ([`AuthGate`](components.md#authgate) shows it whenever nobody is logged in, at whatever URL you opened) · **Styles:** `AuthPage.module.css` (shared with the waiting and approve pages)

**Data:** `useLogin()`.

- The app icon (`/icon.svg`, 72px with rounded corners; decorative, so `alt=""`) above a "Lift Tracker" heading, then a form with **Username** and **Password** and a full-width **Log in** button ("Logging in…" while pending). No tab bar.
- Both fields may be left blank (that's the owner's login), so there's no "required" check. There's deliberately no hint about it either, because strangers can see this page.
- Inputs use `autoComplete="username"` / `"current-password"` so password managers can fill them, and the username has `autoCapitalize="none"` and `autoCorrect="off"` so iOS doesn't turn `mom` into `Mom` (usernames ignore case anyway; passwords don't).
- A wrong login shows the API's message, "Wrong username or password", as an `role="alert"` line above the button.
- On success (202), `useLogin` sets `['me']` to `'pending'` and `AuthGate` shows the [waiting page](#waitingpage).

---

## WaitingPage

**File:** [`pages/WaitingPage.tsx`](../../frontend/src/pages/WaitingPage.tsx) · **Route:** none (`AuthGate` shows it while `useMe()` is `'pending'`) · **Styles:** `AuthPage.module.css`

**Data:** `useLogout()`.

- "Waiting for approval", then "This phone needs to be approved first. An email with a link was just sent to the app's owner. This page continues by itself once they approve it." and a muted "The link works for 15 minutes."
- `useMe()` refetches every 3 seconds while pending (`refetchInterval`). TanStack Query pauses that while the page is hidden and resumes when it's visible again. Once approved, `/auth/me` returns the user and `AuthGate` opens the app at the URL you were on. If the link expires, it returns 401 and `AuthGate` goes back to the login page.
- **Cancel** calls `logout.mutate()`, which deletes the pending login on the server.

---

## ApprovePage

**File:** [`pages/ApprovePage.tsx`](../../frontend/src/pages/ApprovePage.tsx) · **Route:** `/approve/:token` (outside `AuthGate`; no tab bar) · **Styles:** `AuthPage.module.css`

**Data:** `useApproval(token)` (blocks), `useDecideApproval(token)`.

- Title "Approve this login?" (or "Login request" once decided), then a `<dl>` card: **Account** (`You (blank username)` for the owner), **Device** (`iPhone, Safari`), **IP address**, **Requested** (local date and time).
- While `pending`: **Approve** (accent) and **Deny** (outlined, error colour), disabled while the request runs. The response is written into the cache with `setQueryData`, so the page switches to the result without refetching.
- `approved`: green "Approved. That device is logged in now." · `denied`: "Denied. That device wasn't logged in." · `expired`: "This link has expired. Log in again on that device to get a new one."
- An unknown or denied link shows "Couldn't load: This link doesn't work. The login may have been denied." (the API's 404 message). A second decision shows the API's 409 message.
- "Open Lift Tracker" links to `/` (which shows the login page in a browser that isn't logged in).

---

## App.tsx

**File:** [`frontend/src/App.tsx`](../../frontend/src/App.tsx) · **Styles:** [`App.module.css`](styling.md#appmodulecss)

The route table, the theme, swiping (between tabs, and back out of nested pages) and the bottom tab bar.

### Routes

```tsx
<Route path="/" element={<HomePage />} />
<Route path="/today" element={<TodayPage />} />
<Route path="/insights" element={<InsightsPage />} />
<Route path="/muscle-groups/:muscleGroupId" element={<MuscleGroupPage />} />
<Route path="/lifts/:liftId" element={<LiftPage />} />
<Route path="/lifts/:liftId/log" element={<LogSetPage />} />
<Route path="/lifts/:liftId/sets/:setId" element={<EditSetPage />} />
<Route path="/scan" element={<ScanPage />} />
<Route path="/calendar" element={<CalendarPage />} />
<Route path="/settings" element={<SettingsPage />} />
<Route path="/settings/split" element={<SplitPage />} />
<Route path="/settings/theme" element={<ThemePage />} />
<Route path="/settings/body" element={<BodyPage />} />
<Route path="*" element={<NotFoundPage />} />
```

`<Routes>` renders the first matching route. `:name` segments are URL parameters read with `useParams()` (always strings, so pages convert them with `Number(...)`). `*` catches everything else.

### Swiping
```ts
const currentTab = tabIndex(location.pathname)       // 0, 1, 2 or null (not a tab page)
const swipeHandlers = useSwipe({
  onSwipeLeft:  () => currentTab !== null && goToTab(currentTab + 1),
  onSwipeRight: () => (currentTab !== null ? goToTab(currentTab - 1) : goBack()),
})
```
- **On a tab page**, `goToTab(index)` navigates to `TAB_PATHS[index]` (if it exists) with router state `slideStateFor(currentTab, index)`, i.e. `{slideFrom: 'right' | 'left'}`.
- **On any other page**, swiping right calls `goBack()`, which navigates to the page's **back-link target** with `{slideFrom: 'left'}`. Swiping left does nothing. So lift → muscle group → Home is right-swipe, right-swipe.
- How App knows the target: App keeps it in a ref, `swipeBackTarget`, and provides a stable setter (`useCallback`) through `SwipeBackContext` ([`swipeBack.ts`](utilities.md#swipebackts)). Each [`BackLink`](components.md#backlink) registers its `to` in an effect and clears it on unmount. Pages without a `BackLink` (the set forms, Not found) therefore don't swipe back, and a form can't be thrown away by an accidental swipe.

The handlers are spread onto the page wrapper on every page.

### Theme
`useTheme(settings.data?.theme_base, settings.data?.theme_accent)` keeps `<html>`'s `data-base`/`data-accent` in line with Settings on every page. See [`theme.ts`](utilities.md#themets).

### Slide-in animation
```tsx
<div key={location.pathname} className={`${styles.page} ${slideClass}`} …>
```
- `slideClass` is `styles.slideFromRight` / `styles.slideFromLeft` when `location.state.slideFrom` is set (by a swipe, a tab tap, or a back-link tap), otherwise empty.
- `key={location.pathname}` makes React **replace** the wrapper on every navigation, so the CSS animation replays. A side effect is that every page remounts on navigation, which is fine because data comes from the query cache.

### Layout
`<main>` contains the page wrapper and then `<TabBar />`, which is fixed to the bottom and shown on every page.

---

## InsightsPage

**File:** [`pages/InsightsPage.tsx`](../../frontend/src/pages/InsightsPage.tsx) · **Route:** `/insights` (tab 0, far left) · **Styles:** `InsightsPage.module.css`

Numbers worked out from your body stats and your lifts. (Despite the name, most of it comes from [`GET /body`](../05-api/body.md); the backend's [`GET /api/insights`](../05-api/calendar-split-insights.md#insights) supplies only the sets per muscle group for the muscle map, and the plateau flags used on the muscle group page.)

**Data:** `useBody(todayIsoDate())` (blocks), `useSettings()` (units and sex), `useStrengthStandards()` (the guide), `useCalendar()` (Best day), `useInsights(today)` and `useMuscleGroups()` (the muscle map).

1. "Insights".
2. **Setup prompt** (dashed card) while body stats are missing: "Add your sex, height… in Body stats to see everything here" (or "…your calories" when only the calorie inputs are missing), linking to `/settings/body`. The prompt, the score card and the Best day card sit in one `.cards` column with 12px between them, so the spacing is the same whichever of them show.
3. **Strength score card** (accent border and tint): the 0–100 score in large type, the level ("Intermediate"), and "Strength score out of 100, from 3 graded lifts". Shown once a lift is graded.
   - **Best day** card right after it (shown once you've set a PR, whether or not body stats are filled in): "Best day / Sunday, Oct 11" on the left, "**7 PRs** / 7 sets" on the right, from [`bestDay`](utilities.md#bestdaydays--calendarday--null) over the calendar data. It links to `/calendar?day=…`, which opens that day.
   - **Last 7 days** comes next: a heading, a one-line hint, and the [`MuscleMap`](components.md#musclemap) card (the body front and back with each muscle shaded by its sets, then a row per muscle group: the name, a green up or red down arrow with the change, and "3 sets"). It shows once the insights and muscle groups have loaded and there's at least one muscle group.
4. **Your numbers:** a `<dl>` card with **Maintenance**, Cut (−500), Lean bulk (+300), **Protein**, and **Water** ("90 fl oz a day", with "105 fl oz on training days" as a smaller second line; litres on metric). `Stat` takes an optional `note` for that second line. (Age and resting calories were removed at the user's request.)
5. **Relative strength:** lifts strongest first. Each row has two lines a side: on the left the name (with a level pill such as "Intermediate" for graded lifts) over the machine, which shortens with "…" if long; on the right the ratio ("1.26×") over the set it came from ("185 lbs × 6"). Rows link to the lift page, where the machine can be changed. The hint explains this, and asks for sex when grades need it.
6. **Which lifts get a grade?**: an in-file `StandardsGuide`, built on a native `<details>`/`<summary>` (it opens and closes on tap without any React state). The summary row has a chevron that turns over while it's open (CSS only: `.guide[open] .guideSummary svg`); the browser's own triangle is hidden. It explains the matching rule, then lists the barbell and dumbbell standards from `useStrengthStandards()`: each lift's name, the words its name needs (and the excluded variations), and the ratios for each level for your sex (both sexes if it isn't set). Each "Level N×" stays on one line.
7. A footnote naming the formulas and saying the standards are approximate and not age-adjusted.

---

## TodayPage

**File:** [`pages/TodayPage.tsx`](../../frontend/src/pages/TodayPage.tsx) · **Route:** `/today?group=:id` (tab 1) · **Styles:** `TodayPage.module.css`

The gym screen, one muscle group at a time: your usual lifts with your best set and the goal. All data comes from one request, [`GET /today`](../05-api/today.md).

**Data:** `useToday(todayIsoDate())`.

**Layout:**
1. "Today". (No date or summary line: the user found them cluttering.)
2. A flash banner when you come back from logging (the same `LiftPageState` mechanism as the lift page: copied into state once, then cleared from history, keeping `location.search` so the selected tab survives). A PR also shows [`PrPopup`](components.md#prpopup) for Sadie.
3. **Muscle group tabs:** a pill per group in today's split, just the name (the "*n*/*m*" counts and ✓ were removed at the user's request). The row scrolls sideways if needed and is marked `data-no-swipe`, so scrolling it doesn't change pages ([`useSwipe`](utilities.md#useswipets)).
4. The selected group's `GroupSection`: a [`TodayLiftCard`](components.md#todayliftcard) per usual lift, and a dashed **Show all (*k* more)** toggle for `other_lifts`. If nothing in the group was trained in the last 6 weeks (no usual lifts), the other lifts show straight away, with no toggle; a group with no lifts at all says "No lifts in Chest yet." with an "Add one" link to the muscle group page. `key={group.id}` resets Show all when switching tabs.
5. **Rest day** (no groups): "Rest day", "Next up: Back, Biceps on Saturday, Oct 17" (or a link to set up the split), and a "Browse muscle groups" link to Home.

**Which tab is selected:** kept in the URL as `?group=<id>` (`useSearchParams`; tapping a pill uses `replace`, so tabs don't pile up history). The page remounts when you come back from logging a set, and local state would reset, but the URL survives the round trip: each card's Log set link carries `&group=<id>`, and the log page returns to `/today?group=<id>`. Without a valid `group` (e.g. from the tab bar), `selectedGroup` picks the first group you haven't finished, else the first.

---

## HomePage

**File:** [`pages/HomePage.tsx`](../../frontend/src/pages/HomePage.tsx) · **Route:** `/` · **Styles:** `HomePage.module.css`

The list of muscle groups. It's the app's landing page.

**Data:**
| Hook | Use | Blocks rendering? |
| --- | --- | --- |
| `useMuscleGroups()` | the rows | yes |
| `useSplit()` | which groups are today's | yes (so rows don't jump when today's groups move up) |
| `useSettings()` | `sex`, for male or female figures | yes (so the figures don't switch body after appearing) |

**Behaviour:**
1. Works out today's group ids: `split.data.days.find(d => d.weekday === currentWeekday())?.muscle_group_ids`.
2. Orders rows with [`homeOrder`](utilities.md#homeorderts): **today's groups first**, then a queue with the least recently trained at the top (and groups never trained, if added in the last 30 days, above them), then anything with no set in 30 days at the bottom. Logging a set refreshes the muscle groups, so the group you just trained moves down straight away.
3. Above the rows, a **Scan a machine** banner opens the [scanner](#scanpage). Then it renders a `<ul>` of full-width rows, 100px tall. Each row is a `<Link to="/muscle-groups/:id">` containing:
   - on the left, the name, with a small **TODAY** label above it if it's in today's split (the row gets `.today`: accent tint + border),
   - on the right half, `<BodyFigure region={regionForMuscleGroup(name)} sex={settings.sex} />`, fading in from the left (`mask-image`) so it blends into the row. The name is limited to the left half so it never runs into the figure.
4. The heading reads **Lift Tracker** in the accent colour.
5. With no muscle groups at all, it says "No muscle groups yet. Add one in Settings." with a link.

**Layout:** rows are 100px tall so the figure is big enough to read at a glance. That means Home scrolls a little once there are more than about six groups, which the owner chose over smaller figures (see [Design decisions → 44](../01-overview/design-decisions.md#44-home-rows-with-anatomical-figures)).

---

## MuscleGroupPage

**File:** [`pages/MuscleGroupPage.tsx`](../../frontend/src/pages/MuscleGroupPage.tsx) · **Route:** `/muscle-groups/:muscleGroupId` · **Styles:** `MuscleGroupPage.module.css`

A muscle group's lifts, with last-performed dates, plateau badges, rename/archive, and "add lift".

**Data:**
| Hook | Use |
| --- | --- |
| `useMuscleGroups()` | Finds this group's name. It's usually already cached from Home; there's no single-group endpoint. |
| `useLifts(muscleGroupId)` | The lift list (with `last_performed_on`) |
| `useCreateLift(muscleGroupId)` | "+ Add lift" |
| `useUpdateMuscleGroup()` | Rename/archive |
| `useInsights(todayIsoDate())` | Plateau badges (non-blocking) |

**Behaviour:**
- If the group isn't in the (non-archived) list, it renders `NotFoundPage`, e.g. for an archived group or a bad id.
- **Header:** `BackLink` "‹ Muscle groups" → `/`, then a title row with the name and an `EditItem`.
  - Rename calls `PATCH /muscle-groups/:id`.
  - Archive confirms, PATCHes `{archived: true}`, then navigates home.
- **Lift list:** one bordered card with a row per lift, like the lists on Insights. Each row links to `/lifts/:id` and shows the name, an amber **Plateau** pill if flagged, and the last date (`formatDate`) or "—". If there are none, the card isn't drawn: just "No lifts yet."
- **Add lift:** `AddByName` ("+ Add lift", placeholder "Lift name, e.g. Hammer curl"). The API is idempotent, so typing an existing lift's name (any case) just returns it.

---

## LiftPage

**File:** [`pages/LiftPage.tsx`](../../frontend/src/pages/LiftPage.tsx) · **Route:** `/lifts/:liftId` · **Styles:** `LiftPage.module.css`

The main view: records per machine, progress charts, history, and the **Log set** button.

**Data:**
| Hook | Use |
| --- | --- |
| `useLiftRecords(liftId)` | Everything on the page (see [records API](../05-api/records.md)) |
| `useMuscleGroups()` | The back link's label (the muscle group's name, or "Back" while loading) |
| `useUpdateLift()` | Rename/archive, the muscle group, and the relative-strength machine |

**Flash message handling:** the log and edit pages navigate here with `location.state = {flash: {text, isRecord}}`.
```ts
const [flash] = useState(() => (location.state as LiftPageState | null)?.flash)  // read once
useEffect(() => {
  if (location.state) navigate(location.pathname, { replace: true, state: null })  // then clear it
}, [location.state, location.pathname, navigate])
```
The lazy `useState` initialiser captures the message on the first render only. The effect then removes it from the browser history, so **refreshing doesn't show "New best!" again**. A green `.flashRecord` banner is used for new bests, a neutral `.flash` banner otherwise.

**Rendering:**
1. An `ApiError` with status 404 → `NotFoundPage`. Pending or other errors → `QueryStatus`.
2. `BackLink` to `/muscle-groups/:muscle_group_id`.
3. Title row: the lift name, "(archived)" if archived, and an `EditItem`. Archiving navigates back to the muscle group. Unarchive is offered for archived lifts.
4. The flash banner, if any, and [`PrPopup`](components.md#prpopup) when it's a PR (it shows only for Sadie).
5. A big **Log set** link → `/lifts/:id/log`.
6. "No sets logged yet." or one `MachineCard` per `machine_groups` entry (key = machine id or `'no-machine'`).
7. **Muscle group**: a `<select>` of the visible muscle groups (plus "Archived group" if the lift's own group is archived), bound to `lift.muscle_group_id`. Changing it sends `PATCH /lifts/{id}` with `muscle_group_id`, moving the lift with all its sets; the back link then points at the new group. Errors (e.g. a 409 when the target group already has a lift with that name) show "Couldn't save: …" under the selects.
8. **Also works**: one pill per visible muscle group except the lift's own, filled when chosen (like the split editor). Tapping one sends `PATCH /lifts/{id}` with the whole new `also_works_ids` list; the pills show the list being saved while it's pending, and are disabled until it finishes so two quick taps can't overwrite each other. A hint says they count as half a set on Insights.
9. **Relative strength uses [machine]**, only when two or more machines have lbs/kg sets: a `<select>` of "Automatic (most used)" plus those machines, bound to `lift.strength_machine_id` (empty = automatic). Changing it sends `PATCH /lifts/{id}` with `strength_machine_id`; while that's pending the select shows the value being saved (`updateLift.variables`). It decides which machine's numbers [Insights](#insightspage) uses for this lift.

---

## LogSetPage

**File:** [`pages/LogSetPage.tsx`](../../frontend/src/pages/LogSetPage.tsx) · **Route:** `/lifts/:liftId/log` · **Styles:** [`FormPage.module.css`](#formpagemodulecss)

The form for logging a new set. It's a thin wrapper around [`SetForm`](components.md#setform).

**Data:** `useLiftRecords(liftId)`, `useSettings()`, `useCreateSet(liftId)`. Waits for records and settings.

**Initial values:**
| Field | Default |
| --- | --- |
| Machine | The machine of the **most recently used** group for this lift (`machine_groups[0].machine`), or none |
| Unit | `lastUnitFor(records, machineId)` (the last unit used on that machine for this lift), else `settings.default_unit` |
| Weight, reps | empty, or the goal when coming from Today (below) |
| Approximate | off |
| Date | today (`todayIsoDate()`) |
| Notes | empty |

`unitFollowsMachine` is **true**: picking another machine re-derives the unit.

**Coming from Today:** the Today page links here with `?from=today&group=<id>`. `useSearchParams()` reads it, and `returnTo` becomes `/today?group=<id>` (back to the same muscle group tab) instead of `/lifts/:liftId`. It's used for both the redirect after saving and the form's Cancel (`cancelTo`). A URL parameter (rather than router state) survives a refresh.

**Coming from the scanner:** `?from=scan&machine=<id>` works the same way: it returns to `/scan?machine=<id>`, and the form starts on that machine instead of the most recent one.

**Starting at the goal:** Today's link also carries the card's goal, `&weight=240&reps=10`, and the form's weight and reps start from them, so hitting the goal exactly takes one tap on Save and anything else is a small correction. The machine and unit need no parameters: Today's card and this form both use the machine and unit of the most recent set. A lift with no goal yet, and "Log set" on the lift page, still open blank.

**On submit:** `createSet.mutateAsync({lift_id, ...fields})`. This waits for the cache refresh, so the page you return to is current when it appears. Then:
```ts
navigate(returnTo, { replace: true, state: { flash } })
```
where `flash` is `{text: "New best at 185 lbs!", isRecord: true}` if `is_new_record`, else `{text: "Logged 185 lbs × 4", isRecord: false}`. `replace: true` swaps the form out of the browser history.

**Heading:** the lift's name small and muted (`.eyebrow`), then "Log set". The edit page does the same with "Edit set".

---

## EditSetPage

**File:** [`pages/EditSetPage.tsx`](../../frontend/src/pages/EditSetPage.tsx) · **Route:** `/lifts/:liftId/sets/:setId` · **Styles:** `FormPage.module.css`

Edit or delete an existing set. It's reached by tapping a row in a machine card's history.

**Data:** `useLiftRecords(liftId)`, `useSettings()`, `useUpdateSet(liftId)`, `useDeleteSet(liftId)`.

**Finding the set:** there's no `GET /sets/{id}`, so it searches the cached records: `machine_groups.find(g => g.history.some(s => s.id === setId))`. If it isn't found it renders `NotFoundPage`, **except** right after a delete (`deleteSet.isPending || deleteSet.isSuccess`), where it renders nothing. Otherwise the refreshed records would briefly flash "Not found" before navigation.

**Initial values** come from the set:
- the machine is the group's machine,
- weight and reps are converted to strings for the inputs,
- `performedOn` is `''` when the date is null,
- notes are `''` when null.

`unitFollowsMachine` is **false**: changing the machine doesn't touch the unit.

**On save:** `updateSet.mutateAsync({setId, fields})`, then navigates back (`replace`) with the flash "Set updated".
**On delete:** `SetForm` shows `window.confirm("Delete this set? This can't be undone.")`, then `deleteSet.mutateAsync(setId)` and navigates back with "Set deleted".

---

## ScanPage

**File:** [`pages/ScanPage.tsx`](../../frontend/src/pages/ScanPage.tsx) · **Route:** `/scan?machine=:id` · **Styles:** `ScanPage.module.css`

The machine scanner, opened from Home's banner. It covers the whole screen, tab bar included, and has three steps:
1. **Camera:** [`CameraView`](components.md#cameraview). The shutter takes a photo and turns the camera off. The photo becomes the backdrop and stays in the browser; it isn't sent anywhere.
2. **Which machine is this?** Your machines by name. Recognising the machine from the photo isn't built yet (see the [roadmap](../09-reference/roadmap.md#feature-ideas)), so for now you pick it.
3. **Your lifts on it:** a panel with a [`TodayLiftCard`](components.md#todayliftcard) per lift, from `useMachineLifts`. "Not this one?" goes back to the list, "Scan another machine" to the camera, and the X to Home.

The machine is in the URL, so logging a set comes back to the same panel, with the usual flash banner. The page has no `BackLink`, so swiping doesn't leave it.

---

## CalendarPage

**File:** [`pages/CalendarPage.tsx`](../../frontend/src/pages/CalendarPage.tsx) · **Route:** `/calendar` (tab 3) · **Styles:** `CalendarPage.module.css`

A GitHub-style activity heatmap turned vertical: one row per week (Sunday to Saturday), newest week at the top.

**Data:** `useCalendar()`; `useSplit()` and `useMuscleGroups()` for the streak (it renders a same-height placeholder until they load, so the grid doesn't jump). **Local state:** `selectedDate: string | null`, starting from `?day=YYYY-MM-DD` when present (Insights' Best day links there and the day opens).

**Derived values:**
| Name | Computation |
| --- | --- |
| `daysByDate` | `new Map(date → CalendarDay)` |
| `maxSetCount` | the busiest day's `set_count` (0 if none) |
| `earliest` | the last (oldest) day's date, since data is newest first |
| `weeks` | `buildWeeks(todayIsoDate(), earliest)` (see [utilities](utilities.md#calendarts)) |

**Rendering:**
1. Heading "Calendar", then `StreakStats` (in the same file): one banner card (as wide as the grid), "**6** day streak" on the left with the number in the accent colour and "Best 12" muted on the right, from [`splitStreak`](utilities.md#splitstreaktraineddates-trainingdays-todayiso-firstiso--streak). Training weekdays come from [`trainingWeekdays`](utilities.md#trainingweekdayssplit-musclegroups--setnumber): the split's days with at least one non-archived muscle group. With no split it shows "Set up your weekly split to track a streak." linking to `/settings/split`. (The old "156 sets and 152 PRs over 64 days" line was removed at the user's request.)
2. A CSS grid with 8 columns: month label + Sun…Sat.
   - A header row: an empty corner, then the letters `S M T W T F S`.
   - Per week, a `<Fragment key={week.days[0]}>` with the month label cell and 7 cells. Days after today are empty `<span>`s. Other days are a `DaySquare` button.
3. A "Less ▢▢▢▢▢ More" legend.
4. When a day is selected: a 50vh spacer (so every week can still scroll above the panel) and `<DayDetails>` for that date.

**`DaySquare`** (defined in the same file):
- Props: `date`, `day`, `level`, `isToday`, `isSelected`, `onClick`.
- It's a `<button>` with classes `square`, `level0…4` (via `heatLevel(day.set_count, maxSetCount)`), `today` (grey outline) and `selected` (outline in the text colour).
- `aria-label` reads e.g. "Sep 25: 4 sets, 4 PRs", and `aria-pressed` reflects the selection.
- Tapping toggles the selection: tap again to close.

---

## SettingsPage

**File:** [`pages/SettingsPage.tsx`](../../frontend/src/pages/SettingsPage.tsx) · **Route:** `/settings` (tab 4) · **Styles:** `SettingsPage.module.css`

**Data:** `useSettings()` (blocks), `useUpdateSettings()`, `useCreateMuscleGroup()`, `useMe()`, `useLogout()`, plus `useSplit()` and `useMuscleGroups()` for the Weekly split row's note (they don't block; the note is blank until they load).

**Sections**, in this order:
1. **Muscle groups.** A hint ("New muscle groups appear on the Home screen."), then `AddByName` ("+ Add muscle group"). After adding, it shows "“Name” is on the Home screen." because the new tile isn't visible from here.
2. **One card with three rows**, each opening its own page and showing the current choice, muted, on the right:
   - **Weekly split** → [SplitPage](#splitpage): "6 days a week" (from [`trainingWeekdays`](utilities.md#trainingweekdayssplit-musclegroups--setnumber)), or "Not set".
   - **Theme** → [ThemePage](#themepage): "Black, Blue" (the base's label from `THEME_BASES`, then the accent).
   - **Body stats** → [BodyPage](#bodypage): `5'10", 165 lbs` (via `formatHeight`/`formatBodyweight` from [`body.ts`](utilities.md#bodyts)), or "Not set".
3. **Default unit.** A segmented control (lbs / kg / plates). Tapping calls `updateSettings.mutate({default_unit})`. The update is optimistic (the cache changes before the server answers), so the selection moves instantly.
4. **Target reps.** Two `<select>`s (1–20), "6 to 8 reps", saving `{rep_range_min}` / `{rep_range_max}` on change. Options that would cross the other end are disabled. The hint names the move-up point: "Once you get 9 reps, the goal moves up to the next weight" (max + 1). Errors from either control show "Couldn't save: …".
5. **Account.** "Logged in as mom." (or "Logged in as the owner." for the blank username), then a full-width **Log out** button (`.logout`, error-coloured text). It asks `window.confirm('Log out on this phone?')`, then `logout.mutate()`. Other devices stay logged in.

The three rows use `SettingsLink` (in the same file; props `to`, `label`, `value`): a `Link` styled `.linkRow` with the value (`.linkValue`, which shortens with "…" if it's long) and a [`ChevronRight`](components.md#chevronright). They used to be three separate sections, each with a heading, a hint and an "Edit …" row; see [Design decisions → 46](../01-overview/design-decisions.md#46-second-polish-pass-quieter-controls-one-list-style).

There's no back link: Settings is a tab, reached from the tab bar.

---

## SplitPage

**File:** [`pages/SplitPage.tsx`](../../frontend/src/pages/SplitPage.tsx) · **Route:** `/settings/split` · **Styles:** reuses `SettingsPage.module.css` (`title`, `hint`)

**Data:** `useSplit()`, `useMuscleGroups()`.

A `BackLink` "‹ Settings" → `/settings` (so swiping right also goes back), the heading "Weekly split", a hint, then `<SplitEditor split={…} muscleGroups={…} />` once both queries have loaded (`QueryStatus` until then). The Settings tab stays highlighted, because the path starts with `/settings`.

Leaving the page throws away unsaved changes in the editor's draft, just like any other page's local state.

---

## ThemePage

**File:** [`pages/ThemePage.tsx`](../../frontend/src/pages/ThemePage.tsx) · **Route:** `/settings/theme` · **Styles:** reuses `SettingsPage.module.css`

**Data:** `useSettings()` (blocks), `useUpdateSettings()`.

A `BackLink` "‹ Settings" → `/settings` (swipe right works too) and the heading "Theme", then:
1. **Background.** 5 buttons from `THEME_BASES`, each with a preview whose spans carry `data-base` (System shows a light and a dark half) and a dot in the current accent.
2. **Accent.** 8 buttons from `THEME_ACCENTS`, each with a swatch carrying `data-accent`.

Tapping saves `{theme_base}` or `{theme_accent}` immediately (optimistic), and `App.tsx`'s `useTheme` re-colours the whole app straight away. Errors show "Couldn't save: …". The Settings tab stays highlighted.

---

## BodyPage

**File:** [`pages/BodyPage.tsx`](../../frontend/src/pages/BodyPage.tsx) · **Route:** `/settings/body` · **Styles:** `BodyPage.module.css`

**Data:** `useSettings()` (blocks), `useUpdateSettings()`.

Only the **inputs** live here; the numbers worked out from them are on the [Insights](#insightspage) tab.

1. `BackLink` "‹ Settings" and the heading "Body stats".
2. **Units:** a segmented control, "ft / lbs" or "cm / kg". It saves `{body_units}` immediately.
3. **`BodyForm`** (in the same file), rendered with `key={units}` so switching units remounts it with the saved values converted to the new units:
   - **Sex:** Male / Female segmented.
   - **Date of birth:** `<input type="date">`, max today.
   - **Height:** ft + in, or cm.
   - **Bodyweight:** lbs or kg.
   - **Activity level:** a `<select>` of the five levels, with descriptions.

   Values are strings while typing (like `SetForm`). **Save** converts to cm/kg with [`body.ts`](utilities.md#bodyts), sends empty fields as `null`, and checks the ranges (height 50–275 cm, weight 20–400 kg) first. A validation or save error shows in `message`; success sets `saved`, which shows "Saved. See your numbers in Insights" with a link. Editing any field clears both.

---

## NotFoundPage

**File:** [`pages/NotFoundPage.tsx`](../../frontend/src/pages/NotFoundPage.tsx)

A heading "Page not found", a muted line ("This link doesn't lead anywhere. The lift or muscle group may have been archived."), and a full-width outlined "Go to Home" button → `/` (`NotFoundPage.module.css`). It's rendered by the `*` route, and directly by pages when their item doesn't exist (bad id, archived muscle group, a set that isn't in the lift's history).

---

## FormPage.module.css

**File:** [`pages/FormPage.module.css`](../../frontend/src/pages/FormPage.module.css)

Shared by `LogSetPage` and `EditSetPage`, which have identical headings:

| Class | Style |
| --- | --- |
| `.title` | `1.5rem` heading with spacing above the form |
| `.eyebrow` | The lift's name, small and muted, above the title |
