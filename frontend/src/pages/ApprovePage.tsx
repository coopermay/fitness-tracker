import { Link, useParams } from 'react-router'
import { useApproval, useDecideApproval } from '../api/queries'
import { QueryStatus } from '../components/QueryStatus'
import styles from './AuthPage.module.css'

// /approve/:token, the link in the approval email. Outside AuthGate, so it
// works in any browser without logging in.
export function ApprovePage() {
  const { token = '' } = useParams()
  const approval = useApproval(token)
  const decide = useDecideApproval(token)

  if (approval.isPending || approval.isError) {
    return (
      <main className={styles.page}>
        <QueryStatus isError={approval.isError} error={approval.error} />
      </main>
    )
  }

  const { username, device, ip_address: ip, requested_at: requestedAt, status } = approval.data
  const who = username || 'You (blank username)'

  return (
    <main className={styles.page}>
      <h1 className={styles.title}>{status === 'pending' ? 'Approve this login?' : 'Login request'}</h1>
      <dl className={styles.details}>
        <dt>Account</dt>
        <dd>{who}</dd>
        <dt>Device</dt>
        <dd>{device}</dd>
        <dt>IP address</dt>
        <dd>{ip ?? 'unknown'}</dd>
        <dt>Requested</dt>
        <dd>
          {new Date(requestedAt).toLocaleString([], {
            dateStyle: 'medium',
            timeStyle: 'short',
          })}
        </dd>
      </dl>

      {status === 'pending' && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.submit}
            disabled={decide.isPending}
            onClick={() => decide.mutate(true)}
          >
            Approve
          </button>
          <button
            type="button"
            className={styles.deny}
            disabled={decide.isPending}
            onClick={() => decide.mutate(false)}
          >
            Deny
          </button>
        </div>
      )}
      {status === 'approved' && <p className={styles.success}>Approved. That device is logged in now.</p>}
      {status === 'denied' && <p className={styles.text}>Denied. That device wasn't logged in.</p>}
      {status === 'expired' && (
        <p className={styles.text}>This link has expired. Log in again on that device to get a new one.</p>
      )}
      {decide.isError && (
        <p className={styles.error} role="alert">
          {decide.error.message}
        </p>
      )}

      <Link className={styles.homeLink} to="/">
        Open Lift Tracker
      </Link>
    </main>
  )
}
