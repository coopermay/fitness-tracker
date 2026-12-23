import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useLiftRecords, useMuscleGroups, useUpdateLift } from '../api/queries'
import { BackLink } from '../components/BackLink'
import { EditItem } from '../components/EditItem'
import { MachineCard } from '../components/MachineCard'
import { PrPopup } from '../components/PrPopup'
import { QueryStatus } from '../components/QueryStatus'
import type { LiftPageState } from '../flash'
import { NotFoundPage } from './NotFoundPage'
import styles from './LiftPage.module.css'

export function LiftPage() {
  const liftId = Number(useParams().liftId)
  const records = useLiftRecords(liftId)
  const muscleGroups = useMuscleGroups() // cached; used for the back link's label
  const updateLift = useUpdateLift()
  const location = useLocation()
  const navigate = useNavigate()

  // The log/edit pages pass a message in router state when they send us back
  // here. Copy it into component state once (the function passed to useState
  // runs only on the first render)...
  const [flash] = useState(() => (location.state as LiftPageState | null)?.flash)

  // ...then clear it from the browser history, so refreshing the page
  // doesn't show "New best!" again.
  useEffect(() => {
    if (location.state) {
      navigate(location.pathname, { replace: true, state: null })
    }
  }, [location.state, location.pathname, navigate])

  if (records.error instanceof ApiError && records.error.status === 404) {
    return <NotFoundPage />
  }
  if (records.isPending || records.isError) {
    return <QueryStatus isError={records.isError} error={records.error} />
  }

  const { lift, machine_groups: machineGroups } = records.data
  const muscleGroup = muscleGroups.data?.find((group) => group.id === lift.muscle_group_id)
  // Machines with lbs/kg sets can count for relative strength on Insights.
  const weightedMachines = machineGroups
    .filter((group) => group.units.some((unit) => unit.weight_unit !== 'plates'))
    .flatMap((group) => (group.machine ? [group.machine] : []))
  // While saving, show the choice being saved (like the default unit in Settings).
  const pending = updateLift.isPending ? updateLift.variables.changes : {}
  const strengthMachineId =
    pending.strength_machine_id !== undefined ? pending.strength_machine_id : lift.strength_machine_id
  const muscleGroupId = pending.muscle_group_id ?? lift.muscle_group_id
  const alsoWorksIds = pending.also_works_ids ?? lift.also_works_ids
  // Tapping a muscle group adds it to "also works", or takes it off.
  function toggleAlsoWorks(groupId: number) {
    const next = alsoWorksIds.includes(groupId)
      ? alsoWorksIds.filter((id) => id !== groupId)
      : [...alsoWorksIds, groupId]
    updateLift.mutate({ id: lift.id, changes: { also_works_ids: next } })
  }
  // The groups you can move it to. Its own group is listed even if archived.
  const groupChoices = muscleGroups.data?.some((group) => group.id === lift.muscle_group_id)
    ? muscleGroups.data
    : [...(muscleGroups.data ?? []), { id: lift.muscle_group_id, name: 'Archived group' }]

  return (
    <>
      <BackLink to={`/muscle-groups/${lift.muscle_group_id}`} label={muscleGroup?.name ?? 'Back'} />
      <div className={styles.titleRow}>
        <h1 className={styles.title}>
          {lift.name}
          {lift.archived && <span className={styles.archived}> (archived)</span>}
        </h1>
        <EditItem
          name={lift.name}
          archived={lift.archived}
          archiveNote="It disappears from the muscle group; its sets stay in history."
          onRename={(name) => updateLift.mutateAsync({ id: lift.id, changes: { name } })}
          onSetArchived={async (archived) => {
            await updateLift.mutateAsync({ id: lift.id, changes: { archived } })
            if (archived) {
              navigate(`/muscle-groups/${lift.muscle_group_id}`)
            }
          }}
        />
      </div>

      {flash && (
        <p className={flash.isRecord ? styles.flashRecord : styles.flash} role="status">
          {flash.text}
        </p>
      )}
      {flash?.isRecord && <PrPopup />}

      <Link className={styles.logButton} to={`/lifts/${lift.id}/log`}>
        Log set
      </Link>

      {machineGroups.length === 0 ? (
        <p className={styles.empty}>No sets logged yet.</p>
      ) : (
        <div className={styles.cards}>
          {machineGroups.map((group) => (
            <MachineCard key={group.machine?.id ?? 'no-machine'} group={group} />
          ))}
        </div>
      )}

      {/* Moving a lift takes all its sets along. */}
      {muscleGroups.data && (
        <label className={styles.pick}>
          Muscle group
          <select
            className={styles.select}
            value={muscleGroupId}
            onChange={(event) =>
              updateLift.mutate({ id: lift.id, changes: { muscle_group_id: Number(event.target.value) } })
            }
          >
            {groupChoices.map((group) => (
              <option key={group.id} value={group.id}>
                {group.name}
              </option>
            ))}
          </select>
        </label>
      )}

      {/* Other muscles it trains, for the body map on Insights. */}
      {muscleGroups.data && (
        <div className={styles.pick}>
          <span id="also-works-label">
            Also works
            <span className={styles.pickHint}>
              Other muscles this lift trains. They count as half a set on Insights.
            </span>
          </span>
          <div className={styles.chips} role="group" aria-labelledby="also-works-label">
            {muscleGroups.data
              .filter((group) => group.id !== muscleGroupId)
              .map((group) => {
                const selected = alsoWorksIds.includes(group.id)
                return (
                  <button
                    key={group.id}
                    type="button"
                    className={selected ? styles.chipSelected : styles.chip}
                    aria-pressed={selected}
                    disabled={updateLift.isPending}
                    onClick={() => toggleAlsoWorks(group.id)}
                  >
                    {group.name}
                  </button>
                )
              })}
          </div>
        </div>
      )}

      {weightedMachines.length >= 2 && (
        <label className={styles.pick}>
          <span>
            Relative strength uses
            <span className={styles.pickHint}>
              Machines differ, so Insights compares you on one of them.
            </span>
          </span>
          <select
            className={styles.select}
            value={strengthMachineId ?? ''}
            onChange={(event) =>
              updateLift.mutate({
                id: lift.id,
                changes: { strength_machine_id: event.target.value === '' ? null : Number(event.target.value) },
              })
            }
          >
            <option value="">Automatic (most used)</option>
            {weightedMachines.map((machine) => (
              <option key={machine.id} value={machine.id}>
                {machine.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {updateLift.isError && <p className={styles.error}>Couldn't save: {updateLift.error.message}</p>}
    </>
  )
}
