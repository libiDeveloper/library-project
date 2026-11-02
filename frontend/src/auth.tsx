import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { api, getToken, setToken } from './lib/api'

interface AuthState {
  token: string | null
  login: (password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken())

  // טוקן שפג — כל בקשה מוגנת תחזיר 401; כאן ננקה את המצב בהתאם.
  useEffect(() => {
    const onUnauthorized = () => setTokenState(null)
    window.addEventListener('smart-stay:unauthorized', onUnauthorized)
    return () => window.removeEventListener('smart-stay:unauthorized', onUnauthorized)
  }, [])

  const login = useCallback(async (password: string) => {
    const result = await api.post<{ access_token: string }>('/admin/login', { password })
    setToken(result.access_token)
    setTokenState(result.access_token)
  }, [])

  const logout = useCallback(() => {
    api.post('/admin/logout').catch(() => undefined)
    setToken(null)
    setTokenState(null)
  }, [])

  const value = useMemo(() => ({ token, login, logout }), [token, login, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}

export function RequireAdmin({ children }: { children: ReactNode }) {
  const { token } = useAuth()
  const location = useLocation()

  if (!token) {
    return <Navigate to="/admin/login" replace state={{ from: location.pathname }} />
  }
  return <>{children}</>
}
