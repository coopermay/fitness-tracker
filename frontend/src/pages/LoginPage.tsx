import { useState, type FormEvent } from 'react'
import { useLogin } from '../api/queries'
import styles from './AuthPage.module.css'

// Not a route: AuthGate shows this instead of the app while nobody is logged in.
// The fields may be left blank (that's the owner's login), so there's no
// "required" check, and no hint either: strangers shouldn't learn that.
export function LoginPage() {
  const login = useLogin()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    login.mutate({ username, password })
  }

  return (
    <main className={styles.page}>
      {/* alt="": the icon is decoration; the heading already says the name. */}
      <img className={styles.logo} src="/icon.svg" alt="" width="72" height="72" />
      <h1 className={styles.title}>Lift Tracker</h1>
      <form className={styles.form} onSubmit={handleSubmit}>
        {/* autoComplete lets the phone's password manager fill these in;
            autoCapitalize="none" stops iOS typing "Mom" for "mom". */}
        <label className={styles.field}>
          Username
          <input
            className={styles.input}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
          />
        </label>
        <label className={styles.field}>
          Password
          <input
            className={styles.input}
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
          />
        </label>
        {login.isError && (
          <p className={styles.error} role="alert">
            {login.error.message}
          </p>
        )}
        <button className={styles.submit} type="submit" disabled={login.isPending}>
          {login.isPending ? 'Logging in…' : 'Log in'}
        </button>
      </form>
    </main>
  )
}
