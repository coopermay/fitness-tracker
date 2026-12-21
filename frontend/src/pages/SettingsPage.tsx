import { useState } from 'react'
import { Link } from 'react-router'
import {
  useCreateMuscleGroup,
  useLogout,
  useMe,
  useMuscleGroups,
  useSettings,
  useSplit,
  useUpdateSettings,
} from '../api/queries'
import type { WeightUnit } from '../api/types'
import { AddByName } from '../components/AddByName'
import { ChevronRight } from '../components/ChevronRight'
import { QueryStatus } from '../components/QueryStatus'
import { formatBodyweight, formatHeight } from '../body'
import { trainingWeekdays } from '../calendar'
import { THEME_BASES } from '../theme'
import styles from './SettingsPage.module.css'

const UNITS: WeightUnit[] = ['lbs', 'kg', 'plates']
// Choices for the target rep range: 1 to 20.
const REP_CHOICES = Array.from({ length: 20 }, (_, i) => i + 1)

export function SettingsPage() {
  const settings = useSettings()
  const updateSettings = useUpdateSettings()
  const createMuscleGroup = useCreateMuscleGroup()
  // Only for the "5 days a week" note on the Weekly split row.
  const split = useSplit()
  const muscleGroups = useMuscleGroups()
  const me = useMe()
  const logout = useLogout()
  // Confirms the add, since the new group appears on Home, not on this page.
  const [addedMessage, setAddedMessage] = useState<string | null>(null)

  async function addMuscleGroup(name: string) {
    const muscleGroup = await createMuscleGroup.mutateAsync(name)
    setAddedMessage(`“${muscleGroup.name}” is on the Home screen.`)
  }

  if (settings.isPending || settings.isError) {
    return <QueryStatus isError={settings.isError} error={settings.error} />
  }

  // useUpdateSettings changes the cache before the server answers, so these
  // already show what was just picked.
  const { default_unit: selected, rep_range_min: repMin, rep_range_max: repMax } = settings.data
  const { height_cm: height, weight_kg: weight, body_units: bodyUnits } = settings.data
  // What each row of the list shows on its right: the current choice.
  const bodySummary = [
    height !== null ? formatHeight(height, bodyUnits) : null,
    weight !== null ? formatBodyweight(weight, bodyUnits) : null,
  ].filter(Boolean)
  const { theme_base: base, theme_accent: accent } = settings.data
  const baseLabel = THEME_BASES.find((choice) => choice.value === base)?.label
  const themeSummary = `${baseLabel}, ${accent[0].toUpperCase()}${accent.slice(1)}` // "Black, Blue"
  // Blank until the split has loaded.
  const trainingDays =
    split.data && muscleGroups.data ? trainingWeekdays(split.data, muscleGroups.data).size : null
  const splitSummary =
    trainingDays === null
      ? ''
      : trainingDays === 0
        ? 'Not set'
        : `${trainingDays} ${trainingDays === 1 ? 'day' : 'days'} a week`

  return (
    <>
      <h1 className={styles.title}>Settings</h1>

      <h2 className={styles.label}>Muscle groups</h2>
      <p className={styles.hint}>New muscle groups appear on the Home screen.</p>
      <AddByName
        buttonLabel="+ Add muscle group"
        placeholder="Muscle group name"
        onAdd={addMuscleGroup}
      />
      {addedMessage && <p className={styles.added}>{addedMessage}</p>}

      {/* The settings that have their own page: one list, a row each. */}
      <div className={styles.links}>
        <SettingsLink to="/settings/split" label="Weekly split" value={splitSummary} />
        <SettingsLink to="/settings/theme" label="Theme" value={themeSummary} />
        <SettingsLink
          to="/settings/body"
          label="Body stats"
          value={bodySummary.length > 0 ? bodySummary.join(', ') : 'Not set'}
        />
      </div>

      <h2 className={styles.sectionLabel}>Default unit</h2>
      <p className={styles.hint}>
        Used the first time you log a lift on a machine. After that, the form remembers the unit
        you last used there.
      </p>
      <div className={styles.segmented} role="group" aria-label="Default unit">
        {UNITS.map((unit) => (
          <button
            key={unit}
            type="button"
            className={unit === selected ? styles.segmentActive : styles.segment}
            aria-pressed={unit === selected}
            onClick={() => updateSettings.mutate({ default_unit: unit })}
          >
            {unit}
          </button>
        ))}
      </div>

      <h2 className={styles.sectionLabel}>Target reps</h2>
      <p className={styles.hint}>
        Today's goals aim for this range. Once you get {repMax + 1} reps, the goal moves up to the
        next weight.
      </p>
      <div className={styles.repRange}>
        <select
          className={styles.select}
          aria-label="Fewest reps"
          value={repMin}
          onChange={(event) => updateSettings.mutate({ rep_range_min: Number(event.target.value) })}
        >
          {REP_CHOICES.map((reps) => (
            <option key={reps} value={reps} disabled={reps > repMax}>
              {reps}
            </option>
          ))}
        </select>
        to
        <select
          className={styles.select}
          aria-label="Most reps"
          value={repMax}
          onChange={(event) => updateSettings.mutate({ rep_range_max: Number(event.target.value) })}
        >
          {REP_CHOICES.map((reps) => (
            <option key={reps} value={reps} disabled={reps < repMin}>
              {reps}
            </option>
          ))}
        </select>
        reps
      </div>
      {updateSettings.isError && (
        <p className={styles.error}>Couldn't save: {updateSettings.error.message}</p>
      )}

      <h2 className={styles.sectionLabel}>Account</h2>
      <p className={styles.hint}>
        {/* Settings only shows when logged in, so me.data is a User here. */}
        {typeof me.data === 'object' && me.data?.username
          ? `Logged in as ${me.data.username}.`
          : 'Logged in as the owner.'}
      </p>
      <button
        type="button"
        className={styles.logout}
        disabled={logout.isPending}
        onClick={() => window.confirm('Log out on this phone?') && logout.mutate()}
      >
        Log out
      </button>
      {logout.isError && <p className={styles.error}>Couldn't log out: {logout.error.message}</p>}
    </>
  )
}

// A row that opens a sub-page: its name, the current choice, and a chevron.
function SettingsLink({ to, label, value }: { to: string; label: string; value: string }) {
  return (
    <Link className={styles.linkRow} to={to}>
      {label}
      <span className={styles.linkValue}>{value}</span>
      <ChevronRight />
    </Link>
  )
}
