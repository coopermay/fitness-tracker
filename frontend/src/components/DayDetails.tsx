import { Fragment } from 'react'
import { Link } from 'react-router'
import type { CalendarDay } from '../api/types'
import { formatLongDate, formatReps, formatWeight } from '../format'
import { ChevronRight } from './ChevronRight'
import styles from './DayDetails.module.css'

interface DayDetailsProps {
  date: string
  day: CalendarDay | undefined // undefined = nothing logged that day
  onClose: () => void
}

// The panel that slides up above the tab bar when you tap a calendar square.
export function DayDetails({ date, day, onClose }: DayDetailsProps) {
  return (
    <section className={styles.sheet} aria-label={`Details for ${formatLongDate(date)}`}>
      <header className={styles.header}>
        <div>
          <h2 className={styles.date}>{formatLongDate(date)}</h2>
          <p className={styles.summary}>
            {day ? summary(day) : 'Nothing logged'}
          </p>
        </div>
        <button type="button" className={styles.close} onClick={onClose} aria-label="Close">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor"
            strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>

      {day && (
        <ul className={styles.lifts}>
          {day.lifts.map((lift) => (
            <li key={lift.lift_id}>
              <Link className={styles.liftName} to={`/lifts/${lift.lift_id}`}>
                {lift.lift_name}
                <ChevronRight />
              </Link>
              <ul className={styles.sets}>
                {lift.sets.map((set, i) => (
                  <Fragment key={set.id}>
                    {/* The machine once above its sets, again only if it changes. */}
                    {set.machine_name && set.machine_name !== lift.sets[i - 1]?.machine_name && (
                      <li className={styles.machine}>{set.machine_name}</li>
                    )}
                    <li className={styles.set}>
                      <span>
                        {formatWeight(set.weight_value, set.weight_unit)} ×{' '}
                        {formatReps(set.reps, set.approximate)}
                      </span>
                      {set.is_pr && <span className={styles.prBadge}>PR</span>}
                    </li>
                  </Fragment>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function summary(day: CalendarDay): string {
  const sets = `${day.set_count} ${day.set_count === 1 ? 'set' : 'sets'}`
  if (day.pr_count === 0) {
    return sets
  }
  return `${sets}, ${day.pr_count} ${day.pr_count === 1 ? 'PR' : 'PRs'}`
}
