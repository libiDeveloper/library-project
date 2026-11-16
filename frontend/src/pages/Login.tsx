import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { ApiError } from '../lib/api'

export default function Login() {
  const { token, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const from = (location.state as { from?: string } | null)?.from ?? '/admin'

  if (token) return <Navigate to={from} replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(password)
      navigate(from, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'לא ניתן להתחבר כרגע. נסו שוב.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-wrap">
      <form className="card auth-card stack" onSubmit={submit}>
        <img
          className="auth-card__logo"
          src="/images/logo-brizza.png"
          alt="בריזה — נבחרת אירועי כח ורוח, רובינשטיין & פלדמן קיץ 26"
          width={986}
          height={560}
        />
        <div className="center">
          <span className="eyebrow" style={{ justifyContent: 'center' }}>
            בריזה
          </span>
          <h1 style={{ fontSize: '1.75rem', marginBottom: '0.25rem' }}>כניסת מזכירות</h1>
          <p className="muted small" style={{ margin: 0 }}>
            מערכת הניהול של הרשמות הנופש
          </p>
        </div>

        <div className="field">
          <label htmlFor="password">סיסמת ניהול</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            autoFocus
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </div>

        {error && <div className="alert alert--error">{error}</div>}

        <button className="button button--block" type="submit" disabled={loading || !password}>
          {loading ? 'מתחברת…' : 'כניסה'}
        </button>
      </form>
    </div>
  )
}
