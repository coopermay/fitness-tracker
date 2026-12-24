import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { TodayLift, TodaySet } from '../api/types'
import { formatDate, formatReps, formatWeight } from '../format'
import styles from './TodayLiftCard.module.css'

interface TodayLiftCardProps {
  lift: TodayLift
  returnParams: string // for the Log set link: where to come back to, e.g. "from=today&group=3"
  hideMachine?: boolean // when the page already names the machine
}

// One lift on the Today page or in the scanner's answer: your best set, the goal, and anything you've
// already logged today. All of it is for the machine shown under the name.
export function TodayLiftCard({ lift, returnParams, hideMachine = false }: TodayLiftCardProps) {
  const done = lift.sets_today.length > 0
  const { best, target } = lift
  // "Log set" opens the form with the goal already typed in, ready to correct.
  const goalParams = target ? `&weight=${target.weight_value}&reps=${target.reps}` : ''

  return (
    <article className={done ? `${styles.card} ${styles.done}` : styles.card}>
      <div className={styles.header}>
        <Link className={styles.name} to={`/lifts/${lift.id}`}>
          {lift.name}
        </Link>
        {lift.plateaued && (
          <span className={styles.plateau} title="No PR in the last 3 weeks">
            Plateau
          </span>
        )}
        {done && (
          <span className={styles.doneMark}>
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
              strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M5 13l4 4L19 7" />
            </svg>
            Done
          </span>
        )}
      </div>
      {lift.machine_name && !hideMachine && <p className={styles.machine}>{lift.machine_name}</p>}

      <dl className={styles.rows}>
        {done && (
          <Row label="Today">
            <SetList sets={lift.sets_today} />
          </Row>
        )}
        {best && (
          <Row label="Best">
            {formatWeight(best.weight_value, best.weight_unit)} ×{' '}
            {formatReps(best.reps, best.approximate)}
            {lift.best_date && (
              <>
                {' '}
                <span className={styles.aside}>on {formatDate(lift.best_date)}</span>
              </>
            )}
          </Row>
        )}
        {target && (
          <Row label="Goal">
            <strong className={styles.target}>
              {formatWeight(target.weight_value, target.weight_unit)} × {target.reps}
            </strong>
            {target.move_up && best && (
              <>
                {/* The space sits outside the no-wrap note, so the line can break there. */}
                {' '}
                <span className={styles.aside}>
                  up from {formatWeight(best.weight_value, best.weight_unit)}
                </span>
              </>
            )}
          </Row>
        )}
      </dl>
      {!best && (
        <p className={styles.muted}>{done ? 'First time on this machine.' : 'Not logged yet.'}</p>
      )}

      <Link
        className={styles.logButton}
        to={`/lifts/${lift.id}/log?${returnParams}${goalParams}`}
      >
        Log set
      </Link>
    </article>
  )
}

// <dl> is a "description list": pairs of a term (<dt>) and its details (<dd>).
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className={styles.row}>
      <dt className={styles.label}>{label}</dt>
      <dd className={styles.value}>{children}</dd>
    </div>
  )
}

// Today's sets, one per line: "190 lbs × 10  PR".
function SetList({ sets }: { sets: TodaySet[] }) {
  return (
    <ul className={styles.sets}>
      {sets.map((set) => (
        <li key={set.id}>
          {formatWeight(set.weight_value, set.weight_unit)} × {formatReps(set.reps, set.approximate)}
          {set.is_pr && <span className={styles.pr}>PR</span>}
        </li>
      ))}
    </ul>
  )
}
