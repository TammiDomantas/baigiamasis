import { useEffect, useState } from 'react'
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'
import {
  apiRequest,
  getToken,
  saveToken,
  removeToken,
} from './api'
import AppLayout from './components/AppLayout'
import LoginPage from './pages/LoginPage'
import TicketListPage from './pages/TicketListPage'
import NewTicketPage from './pages/NewTicketPage'
import TicketDetailsPage from './pages/TicketDetailsPage'
import AdminUsersPage from './pages/AdminUsersPage'
import AdminGroupsPage from './pages/AdminGroupsPage'
import AdminCategoriesPage from './pages/AdminCategoriesPage'

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(getToken()))
  const [notice, setNotice] = useState('')

  // restore an existing session
  useEffect(() => {
    const controller = new AbortController()

    function handleExpired() {
      setUser(null)
      setNotice('Sesija baigėsi. Prisijunkite iš naujo.')
    }

    window.addEventListener('auth:expired', handleExpired)

    if (getToken()) {
      apiRequest('/me', {
        signal: controller.signal,
      })
        .then((data) => {
          if (!controller.signal.aborted) {
            setUser(data)
          }
        })
        .catch((error) => {
          if (controller.signal.aborted) return

          removeToken()
          setNotice(
            error.status === 401
              ? 'Sesija baigėsi. Prisijunkite iš naujo.'
              : 'Nepavyko atkurti sesijos.'
          )
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setLoading(false)
          }
        })
    }

    return () => {
      controller.abort()
      window.removeEventListener('auth:expired', handleExpired)
    }
  }, [])

  async function handleLogin(email, password) {
    const data = await apiRequest('/login', {
      method: 'POST',
      body: { email, password },
      token: null,
    })

    const currentUser = await apiRequest('/me', {
      token: data.access_token,
    })

    saveToken(data.access_token)
    setUser(currentUser)
    setNotice('')
  }

  function handleLogout() {
    removeToken()
    setUser(null)
    setNotice('')
  }

  if (loading) {
    return <p>Kraunama...</p>
  }

  if (!user) {
    return (
      <LoginPage
        onLogin={handleLogin}
        notice={notice}
      />
    )
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route
          element={
            <AppLayout
              user={user}
              onLogout={handleLogout}
            />
          }
        >
          <Route
            path="/tickets"
            element={
              <TicketListPage key="tickets" user={user} />
            }
          />

          <Route
            path="/tickets/:ticketId"
            element={<TicketDetailsPage user={user} />}
          />

          {user.role === 'user' && (
            <Route
              path="/tickets/new"
              element={<NewTicketPage />}
            />
          )}

          {user.role === 'admin' && (
            <>
              <Route
                path="/manual-review"
                element={
                  <TicketListPage
                    key="manual-review"
                    user={user}
                    manualReview
                  />
                }
              />

              <Route
                path="/admin/users"
                element={
                  <AdminUsersPage
                    user={user}
                    onProfileChange={(account) => {
                      setUser((previous) => ({
                        ...previous,
                        full_name: account.full_name,
                      }))
                    }}
                  />
                }
              />
                <Route
                  path="/admin/groups"
                  element={<AdminGroupsPage />}
                />
                <Route
                  path="/admin/categories"
                  element={<AdminCategoriesPage />}
                />


            </>
          )}

          <Route
            path="*"
            element={<Navigate to="/tickets" replace />}
          />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}