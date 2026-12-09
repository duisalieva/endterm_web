import React, { useState } from 'react'
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useNavigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Signup from './pages/Signup'
import Profile from './pages/Profile'
import Perfumes from './pages/Perfumes'
import Explore from './pages/Explore'
import CatalogItem from './pages/CatalogItem'
import PriceOffers from './pages/PriceOffers'
import Stores from './pages/Stores'

function Navigation() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const signout = async () => {
    setBusy(true)
    try { await logout() } catch { /* token still cleared in context */ }
    finally { setBusy(false); navigate('/login', { replace: true }) }
  }
  return <div className="app-shell">
    <header className="topbar">
      <Link className="brand" to="/">✳ <span>PERFUME ATLAS</span><small>COLLECT · COMPARE · DISCOVER</small></Link>
      <nav aria-label="Main navigation">
        <NavLink to="/">Explore</NavLink>
        {user ? <>
          <NavLink to="/perfumes">My Collection</NavLink>
          <NavLink to="/stores">Stores</NavLink>
          <NavLink to="/profile">Profile</NavLink>
          <button className="nav-button" disabled={busy} onClick={signout}>{busy ? 'Signing out…' : 'Log out'}</button>
        </> : <>
          <NavLink to="/login">Log in</NavLink>
          <Link className="nav-cta" to="/signup">Sign up ↗</Link>
        </>}
      </nav>
    </header>
    <main className="page"><Outlet /></main>
    <footer><span>PERFUME ATLAS · END-TERM PROJECT</span><span>React · Flask REST API · PostgreSQL</span></footer>
  </div>
}

export default function App() {
  return <BrowserRouter><AuthProvider><Routes>
    <Route element={<Navigation />}>
      <Route index element={<Explore />} />
      <Route path="/catalog/:id" element={<CatalogItem />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/perfumes" element={<Perfumes />} />
        <Route path="/perfumes/:id/offers" element={<PriceOffers />} />
        <Route path="/stores" element={<Stores />} />
        <Route path="/profile" element={<Profile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route>
  </Routes></AuthProvider></BrowserRouter>
}
