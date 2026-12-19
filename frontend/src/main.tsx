import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router'
import { ApiError } from './api/client'
import { queryKeys } from './api/queries'
import App from './App.tsx'
import { AuthGate } from './components/AuthGate'
import { ApprovePage } from './pages/ApprovePage'
import './index.css'

// One cache for all server data, shared by every component.
const queryClient = new QueryClient({
  // Called for every failed query and mutation, wherever it happens.
  queryCache: new QueryCache({ onError: showLoginIfLoggedOut }),
  mutationCache: new MutationCache({ onError: showLoginIfLoggedOut }),
  defaultOptions: {
    queries: {
      // Retry network/server errors up to 3 times, but not 4xx errors like
      // 404: asking again won't change the answer.
      retry: (failureCount, error) => {
        const isClientError = error instanceof ApiError && error.status < 500
        return !isClientError && failureCount < 3
      },
    },
  },
})

// A 401 means this device's login ended (logged out, or expired after a year).
// Saying "nobody is logged in" makes AuthGate swap the app for the login page.
function showLoginIfLoggedOut(error: Error) {
  if (error instanceof ApiError && error.status === 401) {
    queryClient.setQueryData(queryKeys.me, null)
  }
}

// The app's entry point. Wrapping <App /> in "providers" makes the query cache
// and the router available to every component inside, without passing them
// down by hand. StrictMode adds extra development-only checks.
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          {/* The emailed approval link works without logging in: its token is the proof. */}
          <Route path="/approve/:token" element={<ApprovePage />} />
          {/* Everything else needs a login. App has its own <Routes> inside. */}
          <Route
            path="*"
            element={
              <AuthGate>
                <App />
              </AuthGate>
            }
          />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
