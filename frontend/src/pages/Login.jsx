import React, { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { signIn } from '../api/authService'
import { useAuth } from '../AuthContext'
export default function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { user, login, loading } = useAuth()
  const navigate = useNavigate()
  if (loading) return <div className="page-state">Checking session…</div>
  if (user) return <Navigate to="/perfumes" replace />
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const result = await signIn({ username, password })
      login(result.access_token, result.user); navigate('/perfumes', { replace: true })
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <section className="auth-card">
    <div className="eyebrow">WELCOME BACK</div><h1>Every scent<br /><em>has a story.</em></h1>
    <p className="muted">Sign in to your personal fragrance space.</p>
    <form onSubmit={submit}>
      <label>Username<input required autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} /></label>
      <label>Password<input required type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={busy}>{busy ? 'Signing in…' : 'Log in →'}</button>
    </form><p className="muted">New here? <Link to="/signup">Create an account</Link></p>
  </section>
}
