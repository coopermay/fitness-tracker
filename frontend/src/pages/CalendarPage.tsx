import { Fragment, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useCalendar, useMuscleGroups, useSplit } from '../api/queries'
import type { CalendarDay } from '../api/types'
import { buildWeeks, heatLevel, splitStreak } from '../calendar'
import { DayDetails } from '../components/DayDetails'
import { QueryStatus } from '../components/QueryStatus'
import { formatDate, todayIsoDate } from '../format'
import styles from './CalendarPage.module.css'

const WEEKDAY_LETTERS = ['S', 'M', 'T', 'W', 'T', 'F', 'S']

// Like GitHub's contribution graph, turned sideways for a phone: one row per
// week (newest at the top), Sunday to Saturday across. Brighter = more sets.
export function CalendarPage() {
  const calendar = useCalendar()
  // ?day=YYYY-MM-DD opens that day (Insights' "Best day" links here).
  const [searchParams] = useSearchParams()
  const [selectedDate, setSelectedDate] = useState<string | null>(searchParams.get('day'))

  if (calendar.isPending || calendar.isError) {
    return <QueryStatus isError={calendar.isError} error={calendar.error} />
  }

  // A Map is a dictionary with any kind of key, like Python's dict.
  const daysByDate = new Map<string, CalendarDay>(calendar.data.map((day) => [day.date, day]))
  const maxSetCount = Math.max(0, ...calendar.data.map((day) => day.set_count))
  const today = todayIsoDate()
  const earliest = calendar.data.at(-1)?.date ?? null // data is newest first
  const weeks = buildWeeks(today, earliest)

  function toggle(date: string) {
    setSelectedDate(date === selectedDate ? null : date)
  }

  return (
    <>
      <h1 className={styles.title}>Calendar</h1>
      <StreakStats days={calendar.data} today={today} first={earliest} />

      <div className={styles.grid}>
        {/* Header row: blank corner, then the weekday letters */}
        <span />
        {WEEKDAY_LETTERS.map((letter, i) => (
          <span key={i} className={styles.weekday}>
            {letter}
          </span>
        ))}

        {weeks.map((week) => (
          // A Fragment (<>...</>) groups elements without adding a wrapper
          // to the page; the long form is needed here to give it a key.
          <Fragment key={week.days[0]}>
            <span className={styles.month}>{week.monthLabel}</span>
            {week.days.map((date, i) =>
              date === null ? (
                <span key={i} />
              ) : (
                <DaySquare
                  key={date}
                  date={date}
                  day={daysByDate.get(date)}
                  level={heatLevel(daysByDate.get(date)?.set_count ?? 0, maxSetCount)}
                  isToday={date === today}
                  isSelected={date === selectedDate}
                  onClick={() => toggle(date)}
                />
              ),
            )}
          </Fragment>
        ))}
      </div>

      <div className={styles.legend} aria-hidden="true">
        Less
        {[0, 1, 2, 3, 4].map((level) => (
          <span key={level} className={`${styles.legendSquare} ${styles[`level${level}`]}`} />
        ))}
        More
      </div>

      {selectedDate && (
        <>
          {/* Extra space so every week can still be scrolled above the panel */}
          <div className={styles.sheetSpacer} />
          <DayDetails
            date={selectedDate}
            day={daysByDate.get(selectedDate)}
            onClose={() => setSelectedDate(null)}
          />
        </>
      )}
    </>
  )
}

interface DaySquareProps {
  date: string
  day: CalendarDay | undefined
  level: number
  isToday: boolean
  isSelected: boolean
  onClick: () => void
}

function DaySquare({ date, day, level, isToday, isSelected, onClick }: DaySquareProps) {
  const classes = [styles.square, styles[`level${level}`]]
  if (isToday) classes.push(styles.today)
  if (isSelected) classes.push(styles.selected)

  const description = day ? `${day.set_count} sets, ${day.pr_count} PRs` : 'no sets'
  return (
    <button
      type="button"
      className={classes.join(' ')}
      aria-label={`${formatDate(date)}: ${description}`}
      aria-pressed={isSelected}
      onClick={onClick}
    />
  )
}

// Planned training days hit in a row (see splitStreak in calendar.ts), and your best.
function StreakStats({ days, today, first }: { days: CalendarDay[]; today: string; first: string | null }) {
  const split = useSplit()
  const muscleGroups = useMuscleGroups()
  if (!split.data || !muscleGroups.data) {
    return <div className={styles.streakPlaceholder} />
  }

  // Weekdays with at least one (non-archived) muscle group are training days.
  const visible = new Set(muscleGroups.data.map((group) => group.id))
  const trainingWeekdays = new Set(
    split.data.days
      .filter((day) => day.muscle_group_ids.some((id) => visible.has(id)))
      .map((day) => day.weekday),
  )
  if (trainingWeekdays.size === 0) {
    return (
      <p className={styles.streakHint}>
        Set up your <Link to="/settings/split">weekly split</Link> to track a streak.
      </p>
    )
  }

  const trained = new Set(days.map((day) => day.date))
  const { current, best } = splitStreak(trained, trainingWeekdays, today, first)
  return (
    // In each pair the number (dd) is shown above its label (dt) with CSS;
    // a <dl> needs the dt first in the markup.
    <dl className={styles.streak}>
      <div>
        <dt>{current === 1 ? 'planned day in a row' : 'planned days in a row'}</dt>
        <dd>{current}</dd>
      </div>
      <div>
        <dt>best</dt>
        <dd>{best}</dd>
      </div>
    </dl>
  )
}
