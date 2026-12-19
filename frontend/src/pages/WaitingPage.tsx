import { useLogout } from '../api/queries'
import styles from './AuthPage.module.css'

// Not a route: AuthGate shows this after a correct login, until the owner
// approves it from the email. useMe() checks every 3 seconds, so the app opens
// by itself. If the link expires first, useMe() gets a 401 and AuthGate goes
// back to the login page.
export function WaitingPage() {
  const logout = useLogout()

  return (
    <main className={styles.page}>
      <h1 className={styles.title}>Waiting for approval</h1>
      <p className={styles.text}>
        This phone needs to be approved first. An email with a link was just sent to the app's
        owner. This page continues by itself once they approve it.
      </p>
      <p className={styles.muted}>The link works for 15 minutes.</p>
      <button
        type="button"
        className={styles.secondary}
        disabled={logout.isPending}
        onClick={() => logout.mutate()} // deletes the pending login
      >
        Cancel
      </button>
    </main>
  )
}
