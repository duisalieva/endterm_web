import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { changePassword, changeUsername, getProfile, updateProfile } from '../api/authService'
import { useAuth } from '../AuthContext'
export default function Profile() {
  const { user, refreshUser, invalidate } = useAuth()
  const navigate = useNavigate()
  const [profile, setProfile] = useState({ display_name: '', favorite_fragrance_family: '' })
  const [username, setUsername] = useState(user?.username || '')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [busy, setBusy] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => {
    let active = true
    getProfile().then(value => { if (active) setProfile(value) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  useEffect(() => setUsername(user?.username || ''), [user?.username])
  async function handle(event, action, work, done) {
    event.preventDefault(); setBusy(action); setError(''); setNotice('')
    try { await work(); await done?.(); setNotice('Saved successfully.') }
    catch (e) { setError(e.message) }
    finally { setBusy('') }
  }
  async function passwordSave(event) {
    event.preventDefault(); setBusy('password'); setError(''); setNotice('')
    try {
      await changePassword(currentPassword, newPassword)
      invalidate(); navigate('/login', { replace: true })
    } catch (e) { setError(e.message) }
    finally { setBusy('') }
  }
  return <div className="content narrow">
    <div className="section-head"><div><div className="eyebrow">ACCOUNT SETTINGS</div><h1>My profile</h1><p>Manage the person behind your collection.</p></div>
      <span className="stat-pill">ACCOUNT #{user?.id}</span></div>
    {error && <p className="error" role="alert">{error}</p>}
    {notice && <p className="success" role="status">{notice}</p>}
    {loading ? <div className="page-state">Loading your profile…</div> : <div className="grid-two">
      <section className="panel"><div className="eyebrow">PERSONAL DETAILS</div><h2>Public-facing name</h2>
        <form onSubmit={e => handle(e, 'profile', () => updateProfile({ display_name: profile.display_name, favorite_fragrance_family: profile.favorite_fragrance_family }), refreshUser)}>
          <label>Display name<input maxLength={100} value={profile.display_name || ''} onChange={e => setProfile(prev => ({ ...prev, display_name: e.target.value }))} /></label>
          <label>Favorite fragrance family<input maxLength={100} value={profile.favorite_fragrance_family || ''} onChange={e => setProfile(prev => ({ ...prev, favorite_fragrance_family: e.target.value }))} /></label>
          <button disabled={!!busy}>{busy === 'profile' ? 'Saving…' : 'Save profile'}</button>
        </form>
      </section>
      <section className="panel"><div className="eyebrow">YOUR LOGIN</div><h2>Change username</h2>
        <form onSubmit={e => handle(e, 'username', () => changeUsername(username), refreshUser)}>
          <label>Username<input required minLength={3} maxLength={50} value={username} onChange={e => setUsername(e.target.value)} /></label>
          <button disabled={!!busy}>{busy === 'username' ? 'Saving…' : 'Update username'}</button>
        </form><div className="divider" /><p className="muted small">Member since {user?.created_at ? new Date(user.created_at).toLocaleDateString() : 'recently'}.</p>
      </section>
      <section className="panel wide"><div className="eyebrow">SECURITY</div><h2>Change password</h2>
        <form onSubmit={passwordSave} className="edit-form">
          <label>Current password<input required type="password" value={currentPassword} onChange={e => setCurrentPassword(e.target.value)} /></label>
          <label>New password<input required minLength={8} maxLength={128} type="password" value={newPassword} onChange={e => setNewPassword(e.target.value)} /></label>
          <button disabled={!!busy}>{busy === 'password' ? 'Updating…' : 'Update password'}</button>
        </form><p className="muted small">Changing your password revokes existing tokens on all devices. You will sign in again.</p>
      </section>
    </div>}
  </div>
}
