import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router'
import { useMachineLifts, useMachines } from '../api/queries'
import { CameraView } from '../components/CameraView'
import { PrPopup } from '../components/PrPopup'
import { QueryStatus } from '../components/QueryStatus'
import { TodayLiftCard } from '../components/TodayLiftCard'
import type { LiftPageState } from '../flash'
import { todayIsoDate } from '../format'
import styles from './ScanPage.module.css'

// The machine scanner, opened from Home's banner. It covers the whole screen:
// the camera first, then a panel over the photo with your lifts on that machine.
// For now you say which machine it is; recognising the photo comes later.
export function ScanPage() {
  const location = useLocation()
  const navigate = useNavigate()
  // The machine is in the URL (?machine=7), so logging a set can come back to it.
  const [searchParams, setSearchParams] = useSearchParams()
  const machineId = Number(searchParams.get('machine')) || null
  const [photo, setPhoto] = useState<string | null>(null)
  const [choosing, setChoosing] = useState(false)

  // The message after logging a set, shown once (same as on the Today page).
  const [flash, setFlash] = useState(() => (location.state as LiftPageState | null)?.flash)
  useEffect(() => {
    if ((location.state as LiftPageState | null)?.flash) {
      navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: null })
    }
  }, [location.state, location.pathname, location.search, navigate])

  function choose(id: number) {
    setChoosing(false)
    setSearchParams({ machine: String(id) }, { replace: true })
  }

  function scanAgain() {
    setPhoto(null)
    setChoosing(false)
    setFlash(undefined)
    setSearchParams({}, { replace: true })
  }

  const showCamera = machineId === null && !choosing

  return (
    <div className={styles.screen} data-no-swipe>
      <h1 className={styles.hiddenTitle}>Scan a machine</h1>
      {showCamera ? (
        <CameraView
          onCapture={(taken) => {
            setPhoto(taken)
            setChoosing(true)
          }}
          onChoose={() => setChoosing(true)}
        />
      ) : (
        <>
          {photo && <img className={styles.photo} src={photo} alt="" />}
          <section className={styles.panel}>
            {flash && (
              <p className={flash.isRecord ? styles.flashRecord : styles.flash} role="status">
                {flash.text}
              </p>
            )}
            {choosing || machineId === null ? (
              <MachineList onChoose={choose} />
            ) : (
              <MachineLifts machineId={machineId} onWrongMachine={() => setChoosing(true)} />
            )}
            <button type="button" className={styles.again} onClick={scanAgain}>
              Scan another machine
            </button>
          </section>
        </>
      )}
      <Link className={styles.close} to="/" aria-label="Close the scanner">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor"
          strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      </Link>
      {flash?.isRecord && <PrPopup />}
    </div>
  )
}

function MachineList({ onChoose }: { onChoose: (id: number) => void }) {
  const machines = useMachines()
  if (machines.isPending || machines.isError) {
    return <QueryStatus isError={machines.isError} error={machines.error} />
  }
  const byName = [...machines.data].sort((a, b) => a.name.localeCompare(b.name))
  return (
    <>
      <h2 className={styles.title}>Which machine is this?</h2>
      {byName.length === 0 && (
        <p className={styles.muted}>No machines yet. You add them when you log a set.</p>
      )}
      <ul className={styles.machines}>
        {byName.map((machine) => (
          <li key={machine.id}>
            <button type="button" className={styles.machine} onClick={() => onChoose(machine.id)}>
              {machine.name}
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

interface MachineLiftsProps {
  machineId: number
  onWrongMachine: () => void
}

function MachineLifts({ machineId, onWrongMachine }: MachineLiftsProps) {
  const machines = useMachines()
  const lifts = useMachineLifts(machineId, todayIsoDate())
  const name = machines.data?.find((machine) => machine.id === machineId)?.name
  return (
    <>
      <div className={styles.header}>
        <h2 className={styles.title}>{name ?? 'Machine'}</h2>
        <button type="button" className={styles.wrong} onClick={onWrongMachine}>
          Not this one?
        </button>
      </div>
      {lifts.isPending || lifts.isError ? (
        <QueryStatus isError={lifts.isError} error={lifts.error} />
      ) : lifts.data.length === 0 ? (
        <p className={styles.muted}>Nothing logged on this machine yet.</p>
      ) : (
        <div className={styles.lifts}>
          {lifts.data.map((lift) => (
            <TodayLiftCard
              key={lift.id}
              lift={lift}
              returnParams={`from=scan&machine=${machineId}`}
              hideMachine
            />
          ))}
        </div>
      )}
    </>
  )
}
