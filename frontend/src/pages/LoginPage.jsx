import { useState } from 'react'

export default function LoginPage({ onLogin, notice }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  
  async function handleSubmit(event) {
    event.preventDefault()

    setError('')
    setLoading(true)

    try {
      await onLogin(email, password)
    } catch (err) {
      setError(
        err.status === 401
          ? 'Neteisingas el. paštas arba slaptažodis.'
          : err.message
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="login-container">
      <section className="login-card">
        <h1>Pagalbos tarnyba</h1>
        <p>Prisijunkite prie savo paskyros</p>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="email">El. paštas</label>

            <input
              id="email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Slaptažodis</label>

            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {(error || notice) && (
            <p className="error-message" role="alert">
              {error || notice}
            </p>
          )}

          <button type="submit" disabled={loading}>
            {loading ? 'Jungiamasi...' : 'Prisijungti'}
          </button>
        </form>
      </section>
    </main>
  )
}