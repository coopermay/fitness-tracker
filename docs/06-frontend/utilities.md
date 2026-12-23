# Utilities

Small, mostly pure helper modules at the top of [`frontend/src/`](../../frontend/src/). None of them render anything. Only `useSwipe` and `useTheme` (custom hooks) and `swipeBack.ts` (a context) use React.

| File | Exports |
| --- | --- |
| [`format.ts`](#formatts) | `formatDate`, `formatLongDate`, `formatWeight`, `formatReps`, `todayIsoDate` |
| [`dates.ts`](#datests) | `parseIsoDate`, `toIsoDate`, `addDays`, `startOfWeek`, `currentWeekday` |
| [`calendar.ts`](#calendarts) | `CalendarWeek`, `buildWeeks`, `bestDay`, `trainingWeekdays`, `splitStreak`, `heatLevel` |
| [`homeOrder.ts`](#homeorderts) | `DROP_AFTER_DAYS`, `homeOrder` |
| [`records.ts`](#recordsts) | `lastUnitFor` |
| [`flash.ts`](#flashts) | `FlashMessage`, `LiftPageState` (types only) |
| [`tabs.ts`](#tabsts) | `TAB_PATHS`, `tabIndex`, `SlideState`, `slideStateFor` |
| [`useSwipe.ts`](#useswipets) | `useSwipe` |
| [`swipeBack.ts`](#swipebackts) | `SwipeBackContext` |
| [`theme.ts`](#themets) | `THEME_BASES`, `THEME_ACCENTS`, `useTheme` |
| [`body.ts`](#bodyts) | `cmToFeetInches`, `feetInchesToCm`, `kgToLbs`, `lbsToKg`, `formatHeight`, `formatBodyweight` |
| [`bodyRegions.ts`](#bodyregionsts) | `BodyRegion`, `regionForMuscleGroup`, `REGION_PARTS` |

> **Why build dates from parts?** `new Date("2026-09-25")` treats the string as **UTC** midnight, which in US timezones is the evening of Sep 24. Every helper here splits `"YYYY-MM-DD"` into numbers and calls `new Date(year, month - 1, day)`, which is local midnight.

---

## format.ts

**File:** [`frontend/src/format.ts`](../../frontend/src/format.ts) — display helpers.

| Function | Example | Notes |
| --- | --- | --- |
| `formatDate(iso)` | `"2026-09-25"` → `"Sep 25"`; `"2025-12-01"` → `"Dec 1, 2025"` | Adds the year only when it's needed (see below). `en-US` locale. |
| `formatLongDate(iso)` | `"2026-09-25"` → `"Friday, Sep 25"` | Used by the calendar's day panel. Same rule for the year. |
| `formatWeight(value, unit)` | `185, 'lbs'` → `"185 lbs"`; `72.5` → `"72.5 lbs"`; `8, 'plates'` → `"8 plates"`; `1, 'plates'` → `"1 plate"` | JSON numbers print without a trailing `.0` |
| `formatReps(reps, approximate)` | `7, true` → `"7~"`; `7, false` → `"7"` | |
| `todayIsoDate()` | → `"2026-10-02"` | Today in the **browser's** timezone. Used as the date input's default, for insights' `today`, and as the calendar's "today". |

`todayIsoDate()` reads the clock. Calling it during render is fine in practice; a page left open past midnight picks up the new day on its next re-render.

**When a date gets its year** (`needsYear`, private to the file): only when it's in another calendar year **and** more than six months (183 days) from now. So on January 5, 2027 a set from December still reads "Dec 16", and by August 2027 it reads "Dec 16, 2026". Going by the calendar year alone would add ", 2026" to every date in the app on New Year's Day. Checked with the browser clock set to both dates.

---

## dates.ts

**File:** [`frontend/src/dates.ts`](../../frontend/src/dates.ts) — date arithmetic in local time.

| Function | Does | Example |
| --- | --- | --- |
| `parseIsoDate(iso)` | `"YYYY-MM-DD"` → local-midnight `Date` | `"2026-09-25"` → Sep 25 00:00 local |
| `toIsoDate(date)` | `Date` → `"YYYY-MM-DD"` (local) | |
| `addDays(date, n)` | New `Date` n days later (negative = earlier). Uses `setDate`, so daylight-saving changes are handled. | `addDays(sep25, 7)` → Oct 2 |
| `startOfWeek(date)` | The Sunday on or before `date` (calendar weeks start on Sunday) | Thu Oct 1 → Sun Sep 27 |
| `weekdayOf(date)` | A date's weekday as **Monday = 0 … Sunday = 6**, matching the split | Thu Oct 1 → `3` |
| `currentWeekday()` | `weekdayOf(new Date())` | Thursday → `3` |

JavaScript's `getDay()` counts from **Sunday = 0**, so `startOfWeek` just goes back `getDay()` days. The split numbers days differently (Monday = 0, as the API stores them), so `weekdayOf()` converts with `(getDay() + 6) % 7`. `currentWeekday()` lives here (rather than being written as `new Date()` inside `HomePage`) because the linter's `react(purity)` rule flags clock reads written directly in render.

---

## calendar.ts

**File:** [`frontend/src/calendar.ts`](../../frontend/src/calendar.ts) — turns calendar data into grid rows.

### `interface CalendarWeek`
| Field | Type | Meaning |
| --- | --- | --- |
| `days` | `(string \| null)[]` | 7 ISO dates, Sunday to Saturday; `null` for days after today |
| `monthLabel` | `string \| null` | e.g. `"Sep"` on the first row (reading down) where that month appears, else `null` |

### `buildWeeks(todayIso, earliestIso) → CalendarWeek[]`
1. `thisWeek = startOfWeek(today)`, `firstWeek = startOfWeek(1st of the month of earliest)`, or of this month if there's no data yet. So the calendar starts at the month of your first set, and a new user sees just this month instead of weeks of empty squares.
2. `weekCount = weeks between them + 1`, computed with `Math.round(ms / (7 days))`, so DST shifts don't produce off-by-one counts. (Checked: no sets on Dec 20, 2026 gives 4 rows from Nov 29; a first set on Aug 21 gives rows from Jul 26, the week of Aug 1.)
3. For `i = 0 … weekCount - 1`, the week starting `thisWeek - 7i` days (**newest first**). Each day is its ISO string, or `null` if after today.
4. **Month label:** the month of the row's **latest visible day**, shown only when it differs from the row above. The top row is labelled with the current month, and each month's label sits at its newest week.

### `bestDay(days) → CalendarDay | null`
The day with the most PRs; ties go to more sets, then to the most recent (the API sends days newest first, and only a strictly better day replaces the current pick). `null` until there's a PR. Used by Insights' Best day card.

### `trainingWeekdays(split, muscleGroups) → Set<number>`
The weekdays you train on (Monday = 0): the split's days with at least one muscle group that isn't archived. Used by the calendar's streak and by the "6 days a week" note on Settings' Weekly split row.

### `splitStreak(trainedDates, trainingDays, todayIso, firstIso) → Streak`
Planned training days hit in a row, and the best run (`{current, best}`). Walks every day from the first set to today:
- a weekday not in `trainingDays` (a rest day) is skipped, so training on it neither counts nor breaks anything,
- a planned day with a set adds one,
- a planned day without one resets the run to 0, **except today**, which isn't over yet.

No split or no sets gives `{0, 0}`. It uses today's split for the whole history (marked as a `shortcut:` in the code; the app doesn't keep old splits). Checked cases: all hit → 3/3; an extra Tuesday session → still counts only planned days; a missed Wednesday → resets; today not yet trained → unchanged; 3 in a row then a miss then 1 → current 1, best 3.

### `heatLevel(setCount, maxSetCount) → 0..4`
```ts
if (setCount === 0 || maxSetCount === 0) return 0
return Math.ceil((setCount / maxSetCount) * 4)
```
Level 4 is reached by days with more than 75% of your busiest day's sets. Colours are the `--heat-0…4` tokens.

---

## homeOrder.ts

**File:** [`frontend/src/homeOrder.ts`](../../frontend/src/homeOrder.ts) — the order of the muscle groups on Home, as a queue of what's due.

### `homeOrder(groups, todaysIds, todayIso) → MuscleGroup[]`
`groups` come from `GET /muscle-groups` (creation order, each with `last_performed_on`). The result is three blocks:
1. **Today's split groups**, in creation order.
2. **The queue:** groups never trained (newest first in the list, because an empty date sorts first), then the rest by `last_performed_on`, **oldest first**. A group is in the queue if its last set is at most `DROP_AFTER_DAYS` (30) days ago, or, if it's never been trained, if it was **added** at most 30 days ago.
3. **Dropped:** everything else (nothing in the last 30 days), in creation order.

The sorts are stable, so groups with the same date keep creation order; two groups trained on the same day can't be told apart by date. Checked cases (today = Dec 22): today's group first; then a group never trained, added Dec 1; then Dec 10, Dec 20; then trained Nov 1, and never trained but added Oct 1. A set exactly 30 days ago (Nov 22) stays, 31 days (Nov 21) drops.

---

## records.ts

**File:** [`frontend/src/records.ts`](../../frontend/src/records.ts) — helpers over the records response.

### `lastUnitFor(records, machineId) → WeightUnit | undefined`
Finds the machine group for `machineId` (`null` = "No machine") and returns its **first** unit. The API orders units most-recently-used first, so that's the unit you last used on that machine for this lift. It returns `undefined` if you've never used that machine for this lift, and callers then fall back to `settings.default_unit`.

Used by `LogSetPage` (initial unit) and `SetForm` (when the machine changes and `unitFollowsMachine` is true).

---

## flash.ts

**File:** [`frontend/src/flash.ts`](../../frontend/src/flash.ts) — types for the one-off lift-page banner.

```ts
interface FlashMessage { text: string; isRecord: boolean }   // isRecord → green "New best" style
interface LiftPageState { flash?: FlashMessage }              // shape of location.state on /lifts/:id
```

The form pages pass it as router state, `navigate('/lifts/3', { replace: true, state: { flash } })`, and `LiftPage` reads it once, then clears it from history (see [LiftPage](routing-and-pages.md#liftpage)).

---

## tabs.ts

**File:** [`frontend/src/tabs.ts`](../../frontend/src/tabs.ts) — tab order and slide direction.

| Export | Value / behaviour |
| --- | --- |
| `TAB_PATHS` | `['/insights', '/today', '/', '/calendar', '/settings']`, the swipeable pages in tab-bar order |
| `tabIndex(pathname)` | Index in `TAB_PATHS` for an **exact** match, else `null` (e.g. `/lifts/3` → `null`, where swiping right goes back instead) |
| `interface SlideState` | `{ slideFrom: 'left' \| 'right' }`, carried in router state |
| `slideStateFor(from, to)` | `undefined` if `from` is null or the same tab; else `{slideFrom: to > from ? 'right' : 'left'}` |

Used by `App.tsx` (swipes) and `TabBar` (tab taps), so both animate the same way. **When you add a tab**, insert its path here at the position matching the tab bar.

---

## useSwipe.ts

**File:** [`frontend/src/useSwipe.ts`](../../frontend/src/useSwipe.ts) — a **custom hook**: a function whose name starts with `use` and that calls other hooks.

```ts
const handlers = useSwipe({ onSwipeLeft, onSwipeRight })
<div {...handlers}>…</div>        // spreads onTouchStart and onTouchEnd
```

| Option | Called when |
| --- | --- |
| `onSwipeLeft` | The finger moved right-to-left (go to the **next** tab) |
| `onSwipeRight` | The finger moved left-to-right (go to the **previous** tab, or **back** on a nested page) |

**How it decides:**
- `onTouchStart` records the start position in a **ref** (`useRef`): it needs remembering, but changing it shouldn't re-render anything. It **ignores** multi-finger touches and touches that start inside an `input`, a `textarea`, or anything marked **`data-no-swipe`** (like the Today page's sideways-scrolling muscle tabs), so dragging there moves the cursor or scrolls the row instead of changing pages.
- `onTouchEnd` computes `dx` and `dy`. It's a swipe only if `|dx| ≥ 60px` (`MIN_DISTANCE`) **and** `|dx| ≥ 2 × |dy|` (mostly sideways), so vertical scrolling never triggers it.

Touch events only fire on touch screens. To try it on a Mac, use Chrome DevTools' device mode, which emulates touch.

---

## swipeBack.ts

**File:** [`frontend/src/swipeBack.ts`](../../frontend/src/swipeBack.ts) — where swiping right should go on the current page.

```ts
export const SwipeBackContext = createContext<(to: string | null) => void>(() => {})
```

A **context** passes a value to every component inside its provider without threading it through props. Here the value is a function:
- **`App.tsx`** provides `setSwipeBackTarget`, which writes App's `swipeBackTarget` ref. It's wrapped in `useCallback` so it's the same function on every render.
- **`BackLink`** reads it with `useContext` and, in an effect, calls it with its `to`. The effect's cleanup calls it with `null`.
- On a swipe right on a non-tab page, App navigates to the ref's current value, if there is one.

The default value (outside any provider) does nothing. That keeps `BackLink` usable on its own, e.g. in isolation or in a future test.

---

## theme.ts

**File:** [`frontend/src/theme.ts`](../../frontend/src/theme.ts) — applies the theme chosen in Settings.

| Export | What it is |
| --- | --- |
| `THEME_BASES` | `{value, label}[]`: System, Light, Dark, Black, Navy (display order) |
| `THEME_ACCENTS` | The 8 accent names, in display order |
| `useTheme(base, accent)` | Custom hook, called once in `App.tsx` with `settings.data?.theme_base/theme_accent`. Does nothing until settings load. |

**`useTheme`** runs an effect whenever `base` or `accent` changes. The effect:
1. calls `applyTheme` (not exported), which
   - sets `data-base` on `<html>` (resolving `system` with `matchMedia('(prefers-color-scheme: dark)')`) and `data-accent`,
   - copies the resulting `--bg` into both `<meta name="theme-color">` tags, so the browser's toolbar/status bar matches,
   - saves `{base, accent}` to `localStorage` under `theme` (in a `try`, since storage can be unavailable);
2. on **System** only, listens for the phone switching light/dark and re-applies. The cleanup removes the listener.

The `localStorage` copy is only a cache for the first paint; the server's settings are the source of truth. The inline script in `index.html` reads the same key and does the same `system` resolution, so **keep the two in sync**.

---

## body.ts

**File:** [`frontend/src/body.ts`](../../frontend/src/body.ts) — height and bodyweight conversions. The API stores metric; these convert for the imperial display.

| Function | Does | Example |
| --- | --- | --- |
| `cmToFeetInches(cm)` | Rounds to the nearest whole inch | `177.8` → `{feet: 5, inches: 10}` |
| `feetInchesToCm(feet, inches)` | Rounded to 0.1 cm (what the API stores) | `5, 10` → `177.8` |
| `kgToLbs(kg)` | Rounded to 0.1 lb | `81.65` → `180` |
| `lbsToKg(lbs)` | Rounded to 0.01 kg | `180` → `81.65` |
| `formatHeight(cm, units)` | `5'10"` or `"178 cm"` | |
| `formatBodyweight(kg, units)` | `"180 lbs"` or `"81.7 kg"` | |

The rounding steps are chosen so imperial values round-trip: 180 lbs saves as 81.65 kg and shows as 180 lbs again.

---

## bodyRegions.ts

**File:** [`frontend/src/bodyRegions.ts`](../../frontend/src/bodyRegions.ts) — maps a muscle group's name to a body part for the [`BodyFigure`](components.md#bodyfigure) and the [`MuscleMap`](components.md#musclemap).

### `type BodyRegion`
`'chest' | 'back' | 'shoulders' | 'biceps' | 'triceps' | 'forearms' | 'abs' | 'adductors' | 'glutes' | 'hamstrings' | 'calves' | 'quads' | 'arms' | 'legs'`

### `regionForMuscleGroup(name) → BodyRegion | null`
Lower-cases the name, then returns the **first** region (in this order) whose keyword list has a word **contained** in it:

| Order | Region | Keywords |
| --- | --- | --- |
| 1 | chest | `chest`, `pec` |
| 2 | back | `back`, `lat`, `trap` |
| 3 | shoulders | `shoulder`, `delt` |
| 4 | biceps | `bicep` |
| 5 | triceps | `tricep` |
| 6 | forearms | `forearm`, `grip`, `wrist` |
| 7 | abs | `abs`, `abdom`, `core`, `oblique`, `belly`, `stomach` |
| 8 | adductors | `adductor`, `inner thigh`, `groin` |
| 9 | glutes | `glute`, `butt`, `hip`, `abductor` |
| 10 | hamstrings | `hamstring` |
| 11 | calves | `calf`, `calves` |
| 12 | quads | `quad` |
| 13 | arms | `arms` |
| 14 | legs | `leg`, `thigh` |

Adductors comes before glutes so "Hip adductors" is the inner thigh; `quad` used to sit under legs, which lit the whole lower body for a "Quads" group. Arms and Legs are last: they're for people who keep one group for the whole limb, and a more specific word in the name wins.

Examples: "Quads" → quads, "Hip adductors" → adductors, "Arms" → arms (but "Forearms" → forearms), "Chest" → chest, "Lats" → back, "Rear delts" → shoulders, "Glutes" and "Butt" → glutes, "Hamstrings" → hamstrings, "Belly" → abs, "Cardio" → `null` (the torso with nothing lit). What each region lights up and how it's zoomed is in [BodyFigure](components.md#bodyfigure).

Because matching is substring-based and ordered, some names match earlier than you might expect (e.g. "Lower back & hips" → back). To change a mapping, edit the keyword lists or their order.

### `REGION_PARTS: Record<BodyRegion, string[]>`
The parts of the drawings (their `slug` in `bodyArt/figures.ts`) that belong to each region, e.g. `back` → `trapezius`, `upper-back`, `lower-back`. Some parts only exist on the front or the back drawing, and each drawing lights the ones it has. `legs` covers the whole lower body, front and back (quads, inner thighs, shins, calves, hamstrings, glutes), and `arms` the biceps, triceps and forearms, for people who keep one group for the whole limb. `BodyFigure` lights these parts in the accent colour; `MuscleMap` shades them by sets.
