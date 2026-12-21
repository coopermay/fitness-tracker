// Turns calendar data into the rows of the grid: one row per week, newest first.

import type { CalendarDay, MuscleGroup, Split } from './api/types'
import { addDays, parseIsoDate, startOfWeek, toIsoDate, weekdayOf } from './dates'

export interface CalendarWeek {
  // Seven "YYYY-MM-DD" dates, Sunday to Saturday; null for days after today.
  days: (string | null)[]
  // Shown at the left of the row where a month first appears (reading down).
  monthLabel: string | null
}

// From the week of the 1st of the month of your first set (or this month, if
// you haven't logged anything yet) down to this week.
export function buildWeeks(todayIso: string, earliestIso: string | null): CalendarWeek[] {
  const today = parseIsoDate(todayIso)
  const thisWeek = startOfWeek(today)
  const first = parseIsoDate(earliestIso ?? todayIso)
  const firstWeek = startOfWeek(new Date(first.getFullYear(), first.getMonth(), 1))
  // Rounded, because a daylight-saving change makes one week an hour short or long.
  const weekCount = Math.round((thisWeek.getTime() - firstWeek.getTime()) / (7 * 86_400_000)) + 1

  const weeks: CalendarWeek[] = []
  let previousMonth: number | null = null
  for (let i = 0; i < weekCount; i++) {
    const sunday = addDays(thisWeek, -7 * i)
    const days = Array.from({ length: 7 }, (_, offset) => {
      const day = addDays(sunday, offset)
      return day > today ? null : toIsoDate(day)
    })

    // Label the row with the month of its latest visible day, the first time
    // that month appears going down the page.
    const latestDay = parseIsoDate(days.filter((d) => d !== null).at(-1)!)
    const month = latestDay.getMonth()
    const monthLabel =
      month === previousMonth ? null : latestDay.toLocaleDateString('en-US', { month: 'short' })
    previousMonth = month

    weeks.push({ days, monthLabel })
  }
  return weeks
}

// 0 for no sets; otherwise 1–4 by how the day compares to your busiest day.
export function heatLevel(setCount: number, maxSetCount: number): number {
  if (setCount === 0 || maxSetCount === 0) {
    return 0
  }
  return Math.ceil((setCount / maxSetCount) * 4)
}

// The day you set the most PRs (ties: more sets, then the most recent).
// Null until you've set a PR. `days` is newest first, as the API sends it.
export function bestDay(days: CalendarDay[]): CalendarDay | null {
  let best: CalendarDay | null = null
  for (const day of days) {
    const better =
      best === null ||
      day.pr_count > best.pr_count ||
      (day.pr_count === best.pr_count && day.set_count > best.set_count)
    if (day.pr_count > 0 && better) {
      best = day
    }
  }
  return best
}

export interface Streak {
  current: number
  best: number
}

// The weekdays (Monday = 0) you train on: those with at least one muscle group
// in the split that isn't archived.
export function trainingWeekdays(split: Split, muscleGroups: MuscleGroup[]): Set<number> {
  const visible = new Set(muscleGroups.map((group) => group.id))
  return new Set(
    split.days
      .filter((day) => day.muscle_group_ids.some((id) => visible.has(id)))
      .map((day) => day.weekday),
  )
}

// Planned training days hit in a row: walks every day from your first set to
// today. A weekday with nothing in the split is a rest day and is skipped
// (training on it doesn't count either). A planned day with no sets ends the
// streak, except today, which isn't over yet.
// shortcut: uses today's split for the whole history; store split changes if old weeks ever matter.
export function splitStreak(
  trainedDates: Set<string>,
  trainingDays: Set<number>, // Monday = 0
  todayIso: string,
  firstIso: string | null,
): Streak {
  let current = 0
  let best = 0
  if (firstIso === null || trainingDays.size === 0) {
    return { current, best }
  }
  const today = parseIsoDate(todayIso)
  for (let day = parseIsoDate(firstIso); day <= today; day = addDays(day, 1)) {
    if (!trainingDays.has(weekdayOf(day))) {
      continue
    }
    const iso = toIsoDate(day)
    if (trainedDates.has(iso)) {
      current += 1
      best = Math.max(best, current)
    } else if (iso !== todayIso) {
      current = 0
    }
  }
  return { current, best }
}
