import { useNavigate, useParams, useSearchParams } from 'react-router'
import { useCreateSet, useLiftRecords, useSettings } from '../api/queries'
import type { SetFields } from '../api/types'
import { QueryStatus } from '../components/QueryStatus'
import { SetForm, type SetFormValues } from '../components/SetForm'
import type { LiftPageState } from '../flash'
import { formatReps, formatWeight, todayIsoDate } from '../format'
import { lastUnitFor } from '../records'
import styles from './FormPage.module.css'

export function LogSetPage() {
  const liftId = Number(useParams().liftId)
  // useNavigate gives a function for changing pages from code (e.g. after saving).
  const navigate = useNavigate()
  // ?from=today (the Today page's "Log set") sends you back there afterwards,
  // to the same muscle group tab (&group=3). It also passes the goal
  // (&weight=240&reps=10), which the form starts from. useSearchParams reads
  // the part of the URL after "?".
  const [searchParams] = useSearchParams()
  const group = searchParams.get('group')
  // ?from=scan&machine=7 does the same for the machine scanner, and starts the
  // form on that machine.
  const from = searchParams.get('from')
  const machineId = Number(searchParams.get('machine'))
  const returnTo =
    from === 'today'
      ? `/today${group ? `?group=${group}` : ''}`
      : from === 'scan'
        ? `/scan?machine=${machineId}`
        : `/lifts/${liftId}`
  const records = useLiftRecords(liftId)
  const settings = useSettings()
  const createSet = useCreateSet(liftId)

  if (records.isPending || records.isError) {
    return <QueryStatus isError={records.isError} error={records.error} />
  }
  if (settings.isPending || settings.isError) {
    return <QueryStatus isError={settings.isError} error={settings.error} />
  }

  const defaultUnit = settings.data.default_unit
  // Start with the scanned machine, or else the one used most recently for this lift.
  const groups = records.data.machine_groups
  const machine = (groups.find((g) => g.machine?.id === machineId) ?? groups[0])?.machine ?? null
  const initialValues: SetFormValues = {
    machine,
    weight: searchParams.get('weight') ?? '',
    unit: lastUnitFor(records.data, machine?.id ?? null) ?? defaultUnit,
    reps: searchParams.get('reps') ?? '',
    approximate: false,
    performedOn: todayIsoDate(),
    notes: '',
  }

  async function handleSubmit(fields: SetFields) {
    const created = await createSet.mutateAsync({ lift_id: liftId, ...fields })
    const weight = formatWeight(created.weight_value, created.weight_unit)
    const state: LiftPageState = {
      flash: created.is_new_record
        ? { text: `New best at ${weight}!`, isRecord: true }
        : { text: `Logged ${weight} × ${formatReps(created.reps, created.approximate)}`, isRecord: false },
    }
    // replace: true swaps out the form in the browser history, so the phone's
    // back button goes to the muscle group instead of back into the form.
    navigate(returnTo, { replace: true, state })
  }

  return (
    <>
      <p className={styles.eyebrow}>{records.data.lift.name}</p>
      <h1 className={styles.title}>
        Log set
      </h1>
      <SetForm
        records={records.data}
        initialValues={initialValues}
        unitFollowsMachine
        defaultUnit={defaultUnit}
        submitLabel="Save set"
        onSubmit={handleSubmit}
        cancelTo={returnTo}
      />
    </>
  )
}
