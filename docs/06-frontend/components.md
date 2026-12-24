# Components

Every reusable component in [`frontend/src/components/`](../../frontend/src/components/). Each has a `.tsx` file and, except `QueryStatus`, `AuthGate` and `ChevronRight`, a matching `.module.css` (class names are listed in [Styling](styling.md#component-and-page-modules)).

| Component | Purpose | Used by |
| --- | --- | --- |
| [AddByName](#addbyname) | Button that becomes a one-field "add by name" form | MuscleGroupPage, SettingsPage |
| [AuthGate](#authgate) | Login page, then "Waiting for approval", until this device is logged in | main.tsx |
| [BackLink](#backlink) | "‹ Previous page" pill; also sets the swipe-back target | MuscleGroupPage, LiftPage, SplitPage, ThemePage |
| [BodyFigure](#bodyfigure) | Anatomical figure zoomed onto a muscle group, lit in the accent | HomePage |
| [CameraView](#cameraview) | Live camera with a scanning frame and a shutter button | ScanPage |
| [ChevronRight](#chevronright) | The small arrow on rows that open another page | SettingsPage, HistoryList, DayDetails |
| [DayDetails](#daydetails) | Calendar day panel above the tab bar | CalendarPage |
| [EditItem](#edititem) | Pencil button → rename / archive / unarchive panel | MuscleGroupPage, LiftPage, MachineCard |
| [HistoryList](#historylist) | Every set on a machine, each linking to edit | MachineCard |
| [MachineCard](#machinecard) | One machine's records, chart and history | LiftPage |
| [MachineCombobox](#machinecombobox) | Type-to-filter machine picker with "Add “name”" | SetForm |
| [MuscleMap](#musclemap) | The whole body, each muscle shaded by its sets in the last 7 days, plus a row per muscle group | InsightsPage |
| [PrPopup](#prpopup) | Sadie's easter egg: a dancing-animal GIF and "New PR!" when she logs a PR | LiftPage, TodayPage, ScanPage |
| [ProgressChart](#progresschart) | Hand-drawn SVG line chart of est. 1RM per session | MachineCard |
| [QueryStatus](#querystatus) | "Loading…" / "Couldn't load: …" | Most pages |
| [SetForm](#setform) | The set form (log and edit) | LogSetPage, EditSetPage |
| [SplitEditor](#spliteditor) | Weekly split editor with a draft + Save | SplitPage |
| [TabBar](#tabbar) | Fixed bottom navigation | App |
| [TodayLiftCard](#todayliftcard) | One lift on Today or in the scanner: best, goal, today's sets, Log set | TodayPage, ScanPage |

---

## AddByName

**File:** [`components/AddByName.tsx`](../../frontend/src/components/AddByName.tsx)

A dashed "+ Add …" button. Tapping it turns into a text input with **Add** and **Cancel**.

| Prop | Type | Meaning |
| --- | --- | --- |
| `buttonLabel` | `string` | e.g. "+ Add lift" |
| `placeholder` | `string` | The input's placeholder |
| `onAdd` | `(name: string) => Promise<unknown>` | Saves the name. The component waits for it, closing on success and showing the error on failure. |

**State:** `isOpen`, `name` (a controlled input), `isSaving`, `error`.

**Behaviour:**
- Submit is disabled while the trimmed name is empty or a save is in progress.
- `event.preventDefault()` stops the browser's full-page form submission.
- On success it closes and clears the input. On failure it shows the error message (e.g. the API's `detail`).
- The input has `autoFocus` and `maxLength={100}` (matching the API's name limit).

---

## AuthGate

**File:** [`components/AuthGate.tsx`](../../frontend/src/components/AuthGate.tsx) (no CSS module)

| Prop | Type | Meaning |
| --- | --- | --- |
| `children` | `ReactNode` | What's written between `<AuthGate>` and `</AuthGate>`: the whole `<App />` |

Wraps the app in [`main.tsx`](routing-and-pages.md#maintsx). It calls `useMe()` and renders:

| `useMe()` state | Renders |
| --- | --- |
| pending (the first `GET /auth/me`) | nothing (it's quick; "Loading…" would only flash) |
| error (network down, 5xx) | `QueryStatus` "Couldn't load: …" |
| `data === null` (401: nobody logged in) | [`LoginPage`](routing-and-pages.md#loginpage) |
| `data === 'pending'` (403: waiting for approval) | [`WaitingPage`](routing-and-pages.md#waitingpage) |
| a `User` | `children` |

Because `App` isn't rendered until then, none of its queries run (and fail with 401) before login. When the login ends while the app is open, the global 401 handler sets `['me']` to `null` and this swaps back to the login page.

---

## BackLink

**File:** [`components/BackLink.tsx`](../../frontend/src/components/BackLink.tsx)

| Prop | Type | Meaning |
| --- | --- | --- |
| `to` | `string` | Destination path |
| `label` | `string` | Where it goes, e.g. "Muscle groups", "Chest" |

Renders a React Router `Link`: an inline SVG chevron (`M15 5l-7 7 7 7`) followed by the label, styled as an accent-coloured pill (40px tall). It always links to the **logical parent**, not browser history, so it works the same whether you arrived by tapping through or by a deep link. The link passes router state `{slideFrom: 'left'}`, so the parent page slides in from the left.

**Swipe back:** while it's on screen, an effect registers `to` with App through `SwipeBackContext` (`useContext`), and the cleanup clears it when the page goes away. App's swipe-right handler then navigates there. That's why any page with a `BackLink` can be swiped out of. See [App.tsx → Swiping](routing-and-pages.md#swiping).

---

## BodyFigure

**File:** [`components/BodyFigure.tsx`](../../frontend/src/components/BodyFigure.tsx) · **Drawings:** [`bodyArt/figures.ts`](../../frontend/src/bodyArt/figures.ts)

| Prop | Type | Meaning |
| --- | --- | --- |
| `region` | `BodyRegion \| null` | The muscles to light up (from [`regionForMuscleGroup`](utilities.md#bodyregionsts)); `null` lights nothing |
| `sex` | `Sex \| null` | Which body to draw, from the user's Settings → Body stats; `null` draws the male one |

An anatomical figure, zoomed onto one muscle group, which is drawn in `--accent` while the rest of the body is `--figure` grey (hair a little fainter). The drawings are male and female, front and back, with every muscle a separate set of paths (`bodyArt/figures.ts`, adapted from react-native-body-highlighter, MIT; see [Design decisions → 44](../01-overview/design-decisions.md#44-home-rows-with-anatomical-figures)).

**What each region shows** (the view and zoom are `LOOKS` in this file; the lit parts are `REGION_PARTS` in [`bodyRegions.ts`](utilities.md#bodyregionsts), shared with [MuscleMap](#musclemap)):

| Region | View | Lit | Zoom centred on |
| --- | --- | --- | --- |
| `chest` | front | chest | chest |
| `back` | back | trapezius, upper back, lower back | upper back |
| `shoulders` | front | deltoids | deltoids |
| `biceps` | front | biceps | biceps |
| `triceps` | back | triceps | triceps |
| `forearms` | front | forearms | forearms |
| `abs` | front | abs, obliques | abs |
| `adductors` | front | inner thighs | inner thighs |
| `glutes` | back | glutes | glutes |
| `hamstrings` | back | hamstrings | hamstrings |
| `calves` | back | calves | calves |
| `quads` | front | quads | quads |
| `arms` | front | biceps, triceps, forearms | biceps and forearms, **zoomed out** (`height: 600`) so the whole arm shows |
| `legs` | front | quads, inner thighs, shins, calves (and, on a back view, hamstrings and glutes) | quads and calves, **zoomed out** (`height: 600`) so the whole leg shows |
| `null` | front | nothing | chest and abs (the torso) |

**The zoom.** Each part in the data carries its bounding box, so no measuring happens on screen. The component unions the boxes of the `focus` parts and centres a window on them that's `ZOOM_HEIGHT` (400 of the body's 1448 units) tall, the same for every row so they look like a set. The `viewBox` is four times wider than tall, with `preserveAspectRatio="xMidYMid slice"`: the height fits the box the CSS gives the SVG exactly, and the extra width is cut off evenly on both sides of the muscle. So the figure fills its box at any row width without knowing it.

The SVG is `aria-hidden` because the row's text names the muscle group.

## CameraView

**File:** [`components/CameraView.tsx`](../../frontend/src/components/CameraView.tsx)

| Prop | Type | Meaning |
| --- | --- | --- |
| `onCapture` | `(photo: string) => void` | Called with the photo: a JPEG `data:` URL, at most 1024px on its long side |
| `onChoose` | `() => void` | "Choose from the list" was tapped |

Opens the back camera with `navigator.mediaDevices.getUserMedia` in an effect, and shows it in a `<video>`. The effect's cleanup stops the camera, so its light goes off when you leave. If the camera can't open, it says why: permission was refused, or the page isn't on `https` (browsers don't offer the camera on plain `http`). Choosing from the list always works.

---

## ChevronRight

**File:** [`components/ChevronRight.tsx`](../../frontend/src/components/ChevronRight.tsx) (no CSS module, no props)

An inline SVG arrow (`M9 5l7 7-7 7`, 20px, `aria-hidden`) for rows that open another page. It draws in `currentColor`, and each place that uses it sets the colour and size from its own CSS (`.linkRow svg`, `.row svg`, `.liftName svg`). It replaced the "›" character, which every font draws at a different size and height.

---

## DayDetails

**File:** [`components/DayDetails.tsx`](../../frontend/src/components/DayDetails.tsx)

The panel that appears when you tap a calendar square.

| Prop | Type | Meaning |
| --- | --- | --- |
| `date` | `string` (`YYYY-MM-DD`) | The selected day |
| `day` | `CalendarDay \| undefined` | Its data; `undefined` = nothing logged |
| `onClose` | `() => void` | Called by the close button |

**Renders:**
- A header with the long date (`formatLongDate`, e.g. "Friday, Sep 25"), a summary ("4 sets, 4 PRs", "1 set", or "Nothing logged"), and a close button (an SVG X, `aria-label="Close"`).
- Per lift: a link, the name followed by a [`ChevronRight`](#chevronright), → `/lifts/:id`, then its sets ("185 lbs × 5") with a green **PR** badge when `is_pr`. The machine is a small muted line above the first set on it, and again only if the next set is on a different machine (a `Fragment` per set).

**Layout:** `position: fixed`, just above the tab bar (`bottom: calc(var(--tab-bar-height) + env(safe-area-inset-bottom))`), max 50vh tall and scrollable, with rounded top corners and a shadow. The PR badge is a pill in `--pr` / `--on-pr`, the same as on the Today cards and the "New best" banner.

---

## EditItem

**File:** [`components/EditItem.tsx`](../../frontend/src/components/EditItem.tsx)

A small muted **pencil** button (`aria-label="Edit <name>"`, a 48px tap target) that opens a panel to rename, archive or unarchive a muscle group, lift or machine. It's an icon rather than the word "Edit" because, in a machine card's header, the word sat right after the date and read as part of it.

| Prop | Type | Meaning |
| --- | --- | --- |
| `name` | `string` | The current name (the input starts from it each time the panel opens) |
| `archived` | `boolean` | Shows **Unarchive** instead of **Archive** |
| `archiveNote` | `string` | Appended to the archive confirmation, e.g. "It disappears from the home screen; its sets stay in history." |
| `onRename` | `(name) => Promise<unknown>` | Saves a new name |
| `onSetArchived` | `(archived: boolean) => Promise<unknown>` | Archives (`true`) or unarchives (`false`) |

**State:** `isOpen`, `draft`, `isSaving`, `error`, plus `inputId = useId()`. A page can show several `EditItem`s (one per machine card), and each label needs a unique id.

**Behaviour:**
- **Save:** if the trimmed draft is empty or unchanged it just closes. Otherwise it calls `run(() => onRename(draft))`.
- **Archive:** `window.confirm("Archive “<name>”? <archiveNote>")`, then `run(() => onSetArchived(true))`.
- **Unarchive:** no confirmation.
- `run(action)` shows "Saving…", closes on success, and shows the error (e.g. a 409 "already used by…") on failure.

**Layout:** the parent puts it in a flex row next to a title. CSS (`.titleRow > form`, `.header > form`) makes the open panel wrap onto its own full-width line.

---

## HistoryList

**File:** [`components/HistoryList.tsx`](../../frontend/src/components/HistoryList.tsx)

| Prop | Type | Meaning |
| --- | --- | --- |
| `sets` | `WorkoutSet[]` | A machine group's history, newest first |

Each set is a full-width `Link` to `/lifts/:liftId/sets/:setId` (the edit page). It's a three-column grid: the date (or "No date"), "185 lbs × 5" (with `~` if approximate), and a [`ChevronRight`](#chevronright). The date column is 6.5em and never wraps, so it still fits once old dates carry their year. Notes, if any, go on a second line.

---

## MachineCard

**File:** [`components/MachineCard.tsx`](../../frontend/src/components/MachineCard.tsx)

One card per machine on the lift page.

| Prop | Type | Meaning |
| --- | --- | --- |
| `group` | `MachineRecords` | One entry of `machine_groups` from the [records API](../05-api/records.md) |

**State:** `showHistory` (each card is independent), plus `useUpdateMachine()`.

**Renders:**
1. **Header:**
   - the machine name (or "No machine"), with "(archived)" if archived,
   - `last_performed_on` (`formatDate`),
   - an `EditItem` for real machines only (renaming a machine affects every lift that uses it).
2. **Per unit:** a unit heading (only if the card has more than one unit), then:
   - `RecordLine` rows: **`185 lbs × 5`** in large text, the date muted and spaced 10px after it (`Sep 25`), and `1RM 216` on the right (hidden for plates). On a narrow phone the date drops under the set as a whole; it never breaks in the middle,
   - a `ProgressChart` if `progress.length >= 2` and the unit isn't plates, keyed by `progress.length` so it resets to the newest point when a session is added.
3. A **"History (n)" / "Hide history"** toggle as the card's footer (it runs edge to edge, so the whole bottom strip is the button), and the `HistoryList` under it when open.

**`RecordLine`** is a tiny component in the same file (only used here).

---

## MuscleMap

**File:** [`components/MuscleMap.tsx`](../../frontend/src/components/MuscleMap.tsx)

The "Last 7 days" card on Insights: the body from the front and from the back, each muscle shaded by how many sets it got, then a row per muscle group.

| Prop | Type | Meaning |
| --- | --- | --- |
| `muscleGroups` | `MuscleGroup[]` | The groups on Home (not archived), in Home order |
| `sets` | `MuscleGroupSets[]` | `muscle_group_sets` from [`GET /insights`](../05-api/calendar-split-insights.md#insights); a group missing from it has 0 sets |
| `sex` | `Sex \| null` | Which body to draw; `null` draws the male one |

**From groups to muscles:**
1. Each group's name becomes a region ([`regionForMuscleGroup`](utilities.md#bodyregionsts)), and the region's parts of the drawing come from `REGION_PARTS`.
2. Every part gets the group's `last_7_days`. Two groups can share a part ("Legs" and "Glutes" both cover the glutes): their sets **add up**.
3. A part's shade is [`heatLevel`](utilities.md#heatlevelsetcount-maxsetcount--04)`(sets, busiest part)`, 0 to 4, as on the calendar. Level 0 and every part no group covers (head, hands, knees…) stay `--figure` grey.

**Drawing:** both figures are drawn whole. The `viewBox` is the box around all of a figure's parts ([`boundingBox`](../../frontend/src/bodyArt/figures.ts)), and the CSS sets only the width (38% of the card, at most 132px), so two fit side by side on a 320px phone and the height follows the drawing's shape.

**Tapping a muscle** opens its muscle group (`useNavigate`). When two groups share the part, it opens the more specific one, the one whose region covers fewer parts: "Glutes" rather than "Legs". The figures are `aria-hidden`, because the rows say the same in words and are ordinary links.

**Rows:** the group's name, then on the right the change on the 7 days before, as a drawn arrow and the difference (a green up arrow and "1", or a red down arrow and "4"; left out when the two counts are equal), and the count ("3 sets", "1 set"; muted when 0). The arrow is an SVG with `role="img"` and an `aria-label` of "up" or "down", so it isn't colour alone that carries the meaning. The count comes first in the page's text, and CSS grid placement puts it in the right-hand column so the numbers line up. Each row links to `/muscle-groups/:id`.

**Counts can be halves:** sets on a lift count half for each group it also works, so a row can read "4.5 sets" and a change "1.5". The API does the counting; this component only shows it.

---

## MachineCombobox

**File:** [`components/MachineCombobox.tsx`](../../frontend/src/components/MachineCombobox.tsx)

A text input with a dropdown: type to filter machines, tap one to pick it, tap **Add “name”** to create one, or pick **No machine**.

| Prop | Type | Meaning |
| --- | --- | --- |
| `machines` | `Machine[]` | Options, already ordered (used-for-this-lift first) |
| `value` | `Machine \| null` | The current choice (`null` = no machine) |
| `onChange` | `(machine \| null) => void` | Reports a choice to the parent (`SetForm` owns the value) |
| `onCreate` | `(name) => Promise<Machine>` | Creates (or, idempotently, finds) a machine |

**State:** `text`, `isOpen`, `isCreating`, `error`, and `containerRef = useRef<HTMLDivElement>()`.

**Filtering logic:**
| Value | Meaning |
| --- | --- |
| `isFiltering` | `text !== (value?.name ?? '')`. While the input still shows the selected machine, **all** options are listed. |
| `query` | Trimmed, lower-cased `text` when filtering, else `''` |
| `options` | Machines whose name contains `query` |
| `exactMatch` | A machine whose lower-cased name equals `query` |
| `canCreate` | `query !== ''` and no exact match → show **Add “text”** |

**Interactions:**
| Action | Result |
| --- | --- |
| Focus | Selects the text (so typing replaces it) and opens the list |
| Type | Updates `text`, opens the list |
| Tap an option | `select(machine)`: calls `onChange`, sets the text, closes |
| Tap **Add “…”** | `onCreate(text)` → `select(result)`; errors show under the input |
| Tap **No machine** (only when not filtering) | `select(null)` |
| **Enter** | Picks the exact match, or creates if nothing matches, or picks the first option. `preventDefault` stops the form submitting. |
| **Escape** | Closes the list |
| Tap **outside** | Closes and **resolves the text**: empty → no machine; an exact name → that machine; anything else → reverts to the previous choice |

The outside-tap handling is a `useEffect` (no dependency list, so it re-subscribes after every render and always sees the latest `text`/`value`). It adds a `pointerdown` listener on `document` and removes it in the cleanup function. `containerRef.current.contains(event.target)` tells taps inside from taps outside.

**Accessibility:** the input has `role="combobox"`, `aria-expanded` and `aria-controls="machine-options"`. The list is `role="listbox"` with `role="option"` items and `aria-selected`.

---

## ProgressChart

**File:** [`components/ProgressChart.tsx`](../../frontend/src/components/ProgressChart.tsx)

A hand-drawn SVG line chart of one unit's sessions on one machine.

| Prop | Type | Meaning |
| --- | --- | --- |
| `points` | `ProgressPoint[]` | At least 2, oldest first |
| `unit` | `WeightUnit` | For formatting the set in the caption. Never `plates`: `MachineCard` doesn't chart plates (a plate count rarely changes, so it drew a flat line) |

**State:** `selected` (index), starting at the newest point.

**Geometry** (in SVG units; the viewBox `320 × 140` scales to the card's width):
```text
PAD = { top: 12, right: 14, bottom: 22, left: 36 }
x(time)  = PAD.left + (time - firstTime) / timeSpan × (WIDTH - PAD.left - PAD.right)
y(value) = PAD.top + (1 - (value - low) / (high - low)) × (HEIGHT - PAD.top - PAD.bottom)
low/high = data min/max ∓ 15% of the range   (∓ 5 when every value is equal, so a flat line sits mid-chart)
```
- **x is spaced by real time**: dates become `getTime()` values, so gaps between sessions show as gaps.
- The line is an SVG `path`: `M x0,y0 L x1,y1 L …`.
- Dashed guide lines and labels at the data **max** and **min**. A `Set` removes the duplicate when they're equal.
- The first and last dates are labelled along the bottom.
- Each point is a visible circle (radius 3.5, or 5.5 when selected) plus an invisible radius-14 **hit circle**, so small points are easy to tap.

**Caption:** the selected session. On the left "EST. 1RM **216**"; on the right the set it came from, "185 lbs × 5 on Sep 25" (the date muted, `captionDate`). On a narrow phone the right part wraps under the left.

---

## PrPopup

**File:** [`components/PrPopup.tsx`](../../frontend/src/components/PrPopup.tsx) (no props)

An easter egg for one user, Sadie: when she logs a PR, a popup covers the screen with a random GIF from [`assets/sadie-gifs/`](../../frontend/src/assets/sadie-gifs/) and **New PR!** under it. Everyone else just gets the usual "New best" banner.

- **When:** the lift page, Today and the scanner render `{flash?.isRecord && <PrPopup />}`, so it appears with the green "New best at X!" banner after saving a set that's a PR. The component itself checks that the logged-in username (`useMe()`) is `sadie`, case ignored, and that the folder has at least one GIF; otherwise it renders nothing.
- **The GIFs:** `import.meta.glob('../assets/sadie-gifs/*.gif', { eager: true, query: '?url', import: 'default' })` is Vite's way to list files when the app is built. It gives each GIF's URL (the files themselves are only downloaded when shown), so adding or removing a GIF needs no code change, only a deploy. One is picked at random once, in a `useState` initializer, so it doesn't change on a re-render. Keep each GIF under about 5 MB.
- **Closing:** a round X button on the card's corner (`aria-label="Close"`, focused when the popup opens), the hint "Tap anywhere to close", and a tap anywhere on the dark background or the card. It's a `role="dialog"` overlay above the tab bar (`z-index: 50`), fading in, with the card popping in slightly past full size (no animation with "reduce motion").

---

## QueryStatus

**File:** [`components/QueryStatus.tsx`](../../frontend/src/components/QueryStatus.tsx) (no CSS module; it uses inline `style` with tokens)

| Prop | Type | Meaning |
| --- | --- | --- |
| `isError` | `boolean` | Error or loading? |
| `error` | `Error \| null` | Its `message` is shown on error |

Renders "Couldn't load: <message>" in `--error`, or a muted "Loading…". Pages return it while a query is pending or failed:
```tsx
if (query.isPending || query.isError) return <QueryStatus isError={query.isError} error={query.error} />
```

---

## SetForm

**File:** [`components/SetForm.tsx`](../../frontend/src/components/SetForm.tsx)

The set form, shared by the log and edit pages. The pages decide the initial values and what happens on save; the form handles input, validation and the machine picker.

| Prop | Type | Meaning |
| --- | --- | --- |
| `records` | `LiftRecords` | Used to order machines and to look up the last unit per machine |
| `initialValues` | `SetFormValues` | Starting values (read once, into state) |
| `unitFollowsMachine` | `boolean` | When true (log page), picking a machine switches the unit to the one last used there (or `defaultUnit`) |
| `defaultUnit` | `WeightUnit` | Fallback unit |
| `submitLabel` | `string` | "Save set" / "Save changes" |
| `onSubmit` | `(fields: SetFields) => Promise<void>` | Saves. The form shows errors and stays open on failure. |
| `onDelete?` | `() => Promise<void>` | If given, shows **Delete set** (with a confirmation) |
| `cancelTo?` | `string` | Where **Cancel** goes; defaults to the lift page. The log page passes `/today` when opened from Today. |

**`SetFormValues`** (exported) is the form's own state. Numbers stay as **strings** so half-typed input like `"72."` isn't mangled:
```ts
{ machine: Machine | null, weight: string, unit: WeightUnit, reps: string,
  approximate: boolean, performedOn: string /* '' = unknown */, notes: string }
```

**State and helpers:**
- `values`: one object for the whole form. `update(changes: Partial<SetFormValues>)` uses the **updater form** `setValues(prev => ({...prev, ...changes}))`, so updates made after an `await` (creating a machine) never use stale state.
- `isSaving`, `error`.
- Queries: `useMachines()`, `useGyms()`, `useCreateMachine()`.
- `orderByRecentUse(machines, records)`: machines used for this lift come first, in recency order, then the rest in their usual order.
- `handleCreateMachine(name)`: creates the machine in the **first gym** (single-gym UI); throws "No gym exists yet" if there isn't one.

**Validation** (the submit button is disabled until both pass):
| Field | Rule | Function |
| --- | --- | --- |
| Weight | `^\d{1,5}(\.\d{1,2})?$` → number | `parseWeight` |
| Reps | whole number > 0 | `parseReps` |

**Fields rendered:**
1. **Machine:** `MachineCombobox` (input id `machine`).
2. **Weight:** a numeric input (`inputMode="decimal"`) and a segmented **lbs / kg / plates** control.
3. **Reps:** a numeric input (`inputMode="numeric"`) and an **Approximate (~)** checkbox.
4. **Date:** `<input type="date">`; the label says "(clear if unknown)".
5. **Notes:** a two-row textarea.
6. The error message, if any.
7. **Submit** button, a **Cancel** link back to `/lifts/:id`, and, when `onDelete` is given, **Delete set**.

**On submit** it builds `SetFields`:
- `machine_id` = the selected machine's id or `null`,
- parsed weight and reps,
- `performed_on` = the date, or `null` if empty,
- `notes` trimmed, or `null` if blank.

---

## SplitEditor

**File:** [`components/SplitEditor.tsx`](../../frontend/src/components/SplitEditor.tsx)

The weekly split editor on the Settings page.

| Prop | Type | Meaning |
| --- | --- | --- |
| `split` | `Split` | What's saved on the server |
| `muscleGroups` | `MuscleGroup[]` | Choosable groups (non-archived), in Home order |

**State:**
- `draft: number[][]`: muscle group ids per weekday (index 0 = Monday), each list **sorted** so drafts can be compared.
- `openDay: number | null`: which day's chips are showing.
- `message`: "Split saved." or an error.

**Behaviour:**
- `toDraft(split)` converts the server shape into the draft shape.
- `hasChanges = JSON.stringify(draft) !== JSON.stringify(toDraft(split))`. **Save split** is enabled only when there are changes.
- **Day rows:** the day name, a summary ("Chest, Triceps" or "Rest"; it wraps onto a second line rather than being cut off) and an SVG chevron that turns to point up while the day is open (`chevronOpen`, 150ms), listed **Sunday first** (`DISPLAY_ORDER = [6, 0, 1, …, 5]`) to match the calendar. Only the display order changes: the draft and the API still use Monday = 0. Tapping a row opens/closes that day's chips.
- **Chips:** one per muscle group, `aria-pressed` when selected (filled accent). Tapping toggles it in the draft.
- **Save:** `useUpdateSplit().mutateAsync({days: draft.map((ids, weekday) => ({weekday, muscle_group_ids: ids}))})` (always all 7 days), then closes the open day and shows "Split saved.".
- The summary only names **visible** groups, so ids of archived groups in the saved split are silently ignored.

---

## TabBar

**File:** [`components/TabBar.tsx`](../../frontend/src/components/TabBar.tsx)

The bottom navigation bar, fixed to the screen's bottom on every page.

**Five equal tabs:**
| Slot | Content |
| --- | --- |
| 1 | **Insights** → `/insights` (bar chart + trend line icon) |
| 2 | **Today** → `/today` (clipboard-with-tick icon) |
| 3 (middle) | **Home** → `/` (house icon) |
| 4 | **Calendar** → `/calendar` (calendar icon) |
| 5 | **Settings** → `/settings` (gear icon) |

**Active tab:** Insights on `/insights…`, Today on `/today…`, Calendar on `/calendar…`, Settings on `/settings…`, and **Home everywhere else** (muscle group, lift and form pages belong to Home). The active tab is accent-coloured and has `aria-current="page"`.

**`Tab`** (in-file):
- Props: `to`, `label`, `active`, `icon: ReactNode`.
- Each `Link` passes router state `slideStateFor(tabIndex(currentPath), TAB_PATHS.indexOf(to))`, so tapping a tab slides the page in from the same side a swipe would.

**Icons:** `InsightsIcon`, `TodayIcon`, `HomeIcon`, `CalendarIcon` and `SettingsIcon` are inline 24×24 SVGs drawn with `stroke="currentColor"`, so they take the tab's text colour.

**Adding a tab:** all five slots are taken, so first decide what moves (the grid in `TabBar.module.css` is 5 columns; a sixth tab would need it changed). Then add a `<Tab to="/x" label="X" icon={<XIcon/>} />`, add `/x` to `TAB_PATHS` in [`tabs.ts`](utilities.md#tabsts) at the matching position, and add the route in `App.tsx`.

---

## TodayLiftCard

**File:** [`components/TodayLiftCard.tsx`](../../frontend/src/components/TodayLiftCard.tsx)

| Prop | Type | Meaning |
| --- | --- | --- |
| `lift` | `TodayLift` | One lift from `GET /today` or `GET /machines/{id}/lifts` |
| `returnParams` | `string` | Start of the Log set link's query, so logging returns to the right place, e.g. `from=today&group=3` or `from=scan&machine=7` |
| `hideMachine` | `boolean` (default false) | Leaves out the machine name; the scanner's panel already shows it |

Renders an `<article>` card:
- **Header:** the lift name (a link to the lift page), an amber **Plateau** pill if flagged, and a drawn check mark with **Done** on the right once you've logged a set today (the card also gets an accent border).
- The machine name, muted. Every row below is for this machine.
- A `<dl>` (description list) of rows, each a label and a value:
  - **Today:** today's sets, if any, with PR badges.
  - **Best:** your best set and its date: "175 lbs × 8 on Oct 2" (no PR badge).
  - **Goal:** in accent colour, "175 lbs × 9", or "180 lbs × 6 up from 175 lbs" when moving up (the best set's weight).
- With no best: "Not logged yet.", or "First time on this machine." if you've logged on a new machine today.
- A full-width **Log set** button → `/lifts/:id/log?<returnParams>&weight=…&reps=…`. The last two are the goal (left out when there's none), so the form opens with the goal typed in; see [LogSetPage](routing-and-pages.md#logsetpage).

Today's sets are listed by the in-file `SetList`, one per line ("185 lbs × 6" with a **PR** badge). PR badges use the same fixed green as the calendar. The goal and the muted notes ("on Oct 2", "up from 175 lbs") are `nowrap`, with the space between them outside, so on a narrow phone a note moves to the next line whole instead of splitting.

