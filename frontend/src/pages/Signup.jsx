import React, { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { signUp } from '../api/authService'
import { useAuth } from '../AuthContext'
export default function Signup() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { user, loading } = useAuth()
  const navigate = useNavigate()
  if (loading) return <div className="page-state">Checking session…</div>
  if (user) return <Navigate to="/perfumes" replace />
  async function submit(e) {
    e.preventDefault()
    if (password !== confirm) { setError('Passwords do not match'); return }
    setBusy(true); setError('')
    try { await signUp({ username, password }); navigate('/login', { replace: true }) }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  return <section className="auth-card">
    <div className="eyebrow">JOIN THE COLLECTION</div><h1>Begin your<br /><em>fragrance journey.</em></h1>
    <p className="muted">Your collection starts here. No demo credentials needed.</p>
    <form onSubmit={submit}>
      <label>Username<input required minLength={3} maxLength={50} pattern="[A-Za-z0-9_]+" autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} /></label>
      <label>Password<input required type="password" minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} /></label>
      <label>Confirm password<input required type="password" autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? 'Creating account…' : 'Sign up →'}</button>
    </form><p className="muted">Already a member? <Link to="/login">Log in</Link></p>
  </section>
}
