import type { ReactNode } from 'react'
import { useMe } from '../api/queries'
import { LoginPage } from '../pages/LoginPage'
import { WaitingPage } from '../pages/WaitingPage'
import { QueryStatus } from './QueryStatus'

// Wraps the whole app (see main.tsx). `children` is whatever is written between
// <AuthGate> and </AuthGate>: here, <App />. It's only rendered once someone is
// logged in, so none of the app's queries run (and fail with 401) before that.
export function AuthGate({ children }: { children: ReactNode }) {
  const me = useMe()

  if (me.isPending) {
    return null // one quick request; showing "Loading…" would just flash
  }
  if (me.isError) {
    return <QueryStatus isError error={me.error} /> // e.g. the server is down
  }
  if (me.data === null) {
    return <LoginPage />
  }
  if (me.data === 'pending') {
    return <WaitingPage />
  }
  return children
}
