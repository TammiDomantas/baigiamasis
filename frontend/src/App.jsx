import { useEffect, useState } from 'react'
import LoginPage from './pages/LoginPage'
import {
  apiRequest,
  getToken,
  saveToken,
  removeToken,
} from './api'

const roleNames = {
  user: 'Darbuotojas',
  specialist: 'Specialistas',
  admin: 'Administratorius',
}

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
    <main className="dashboard">
      <h1>Sveiki, {user.full_name}</h1>
      <p>El. paštas: {user.email}</p>
      <p>Rolė: {roleNames[user.role]}</p>

      <button onClick={handleLogout}>
        Atsijungti
      </button>
    </main>
  )
}