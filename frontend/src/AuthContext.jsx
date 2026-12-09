import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { TOKEN_KEY } from './api/client'
import { currentUser, signOut } from './api/authService'

const AuthContext = createContext(null)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const refreshUser = useCallback(async () => {
    const account = await currentUser()
    setUser(account)
    return account
  }, [])
  useEffect(() => {
    let mounted = true
    const saved = sessionStorage.getItem(TOKEN_KEY)
    if (saved) {
      currentUser().then(account => { if (mounted) setUser(account) })
        .catch(() => { if (mounted) { sessionStorage.removeItem(TOKEN_KEY); setUser(null) } })
        .finally(() => { if (mounted) setLoading(false) })
    } else setLoading(false)
    const expired = () => setUser(null)
    window.addEventListener('auth-expired', expired)
    return () => { mounted = false; window.removeEventListener('auth-expired', expired) }
  }, [])
  const login = (token, account) => {
    sessionStorage.setItem(TOKEN_KEY, token)
    setUser(account)
  }
  const logout = async () => {
    try { if (sessionStorage.getItem(TOKEN_KEY)) await signOut() }
    finally { sessionStorage.removeItem(TOKEN_KEY); setUser(null) }
  }
  const invalidate = () => { sessionStorage.removeItem(TOKEN_KEY); setUser(null) }
  return <AuthContext.Provider value={{ user, loading, login, logout, invalidate, refreshUser }}>
    {children}
  </AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
