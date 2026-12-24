import { Link } from 'react-router'
import { useMuscleGroups, useSettings, useSplit } from '../api/queries'
import { ChevronRight } from '../components/ChevronRight'
import { BodyFigure } from '../components/BodyFigure'
import { QueryStatus } from '../components/QueryStatus'
import { regionForMuscleGroup } from '../bodyRegions'
import { currentWeekday } from '../dates'
import { todayIsoDate } from '../format'
import { homeOrder } from '../homeOrder'
import styles from './HomePage.module.css'

export function HomePage() {
  // useMuscleGroups() returns the query's current state. On the first render
  // `data` is undefined and isPending is true; when the fetch finishes,
  // TanStack Query re-renders this component with the data filled in.
  const muscleGroups = useMuscleGroups()
  const split = useSplit()
  const settings = useSettings() // for the body figures: male or female

  // Wait for the split and settings too, so rows don't jump when today's
  // groups move up, and the figures don't switch body after appearing.
  if (muscleGroups.isPending || muscleGroups.isError) {
    return <QueryStatus isError={muscleGroups.isError} error={muscleGroups.error} />
  }
  if (split.isPending || split.isError) {
    return <QueryStatus isError={split.isError} error={split.error} />
  }
  if (settings.isPending || settings.isError) {
    return <QueryStatus isError={settings.isError} error={settings.error} />
  }

  // Today's muscle groups from the weekly split.
  const todayWeekday = currentWeekday()
  const todaysIds = new Set(split.data.days.find((day) => day.weekday === todayWeekday)?.muscle_group_ids)
  // Today's groups first, then what's due: least recently trained at the top.
  const ordered = homeOrder(muscleGroups.data, todaysIds, todayIsoDate())

  return (
    <>
      <h1 className={styles.title}>Lift Tracker</h1>

      <Link className={styles.scan} to="/scan">
        <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor"
          strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3" />
          <path d="M7 9v6M17 9v6M7 12h10" />
        </svg>
        <span className={styles.scanText}>
          Scan a machine
          <span className={styles.scanHint}>See your lifts on it and what to beat</span>
        </span>
        <ChevronRight />
      </Link>

      {ordered.length === 0 && (
        <p className={styles.empty}>
          No muscle groups yet. Add one in <Link to="/settings">Settings</Link>.
        </p>
      )}

      {/* .map() turns each item into a piece of UI. React needs a unique
          `key` on each one to track which item is which between renders. */}
      <ul className={styles.list}>
        {ordered.map((muscleGroup) => (
          <li key={muscleGroup.id}>
            {/* One row: the name on the left, the figure zoomed onto that
                muscle group filling the right half. */}
            <Link
              className={todaysIds.has(muscleGroup.id) ? `${styles.row} ${styles.today}` : styles.row}
              to={`/muscle-groups/${muscleGroup.id}`}
            >
              <span className={styles.name}>
                {todaysIds.has(muscleGroup.id) && <span className={styles.todayLabel}>Today</span>}
                {muscleGroup.name}
              </span>
              <span className={styles.figure}>
                <BodyFigure region={regionForMuscleGroup(muscleGroup.name)} sex={settings.data.sex} />
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
