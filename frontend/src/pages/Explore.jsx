import React, { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { exploreCatalog } from '../api/catalogService'
import { Filters, Pagination } from '../components/Filters'
import { useAuth } from '../AuthContext'

const kzt = (price) => price === null || price === undefined ? 'No price yet' : `${Number(price).toLocaleString('en-US')} ₸`

export default function Explore() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState({ results: [], pagination: null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const values = Object.fromEntries(params.entries())
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    exploreCatalog(values).then(result => { if (active) setData(result) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [params.toString()])
  const apply = (next) => {
    const cleaned = Object.fromEntries(Object.entries(next).filter(([, value]) => value !== '' && value !== null && value !== undefined))
    delete cleaned.page
    setParams(cleaned)
  }
  return <div className="content">
    <section className="hero">
      <div><div className="eyebrow light">A FRAGRANCE COMPANION</div>
        <h1>A world of scent,<br /><em>beautifully organized.</em></h1>
        <p>Explore perfumes, compare bottle prices and discover the stores behind every find. No account required to browse.</p>
        {!user && <Link className="hero-button" to="/signup">Start your collection ↗</Link>}
        {user && <Link className="hero-button" to="/perfumes">Open my collection ↗</Link>}
      </div><div className="hero-art" aria-hidden="true"><div className="bottle"><div className="bottle-cap"/><div className="bottle-glass"><span>ATELIER</span><strong>PARFUM</strong><small>NO. 07</small></div></div><div className="orbit orbit-one"/><div className="orbit orbit-two"/></div>
    </section>
    <div className="section-head"><div><div className="eyebrow">PUBLIC DISCOVERY</div><h2>Explore the catalog</h2>
      <p>Illustrative sample prices are clearly marked; no live retailer data is claimed.</p></div>
      <div className="stat-pill">{data.pagination?.total_items ?? '—'} FRAGRANCES</div>
    </div>
    <Filters values={values} onApply={apply} />
    {error && <p className="error" role="alert">{error}</p>}
    {loading ? <div className="page-state">Finding fragrances…</div> : data.results.length === 0 ?
      <div className="empty">No perfumes match those filters. Try a different search.</div> :
      <div className="perfume-grid">
        {data.results.map((p, index) => <Link className="perfume-card discover-card" key={p.id} to={`/catalog/${p.id}`}>
          <div className={`card-image swatch-${index % 6}`} aria-hidden="true"><span>◈</span></div>
          <div className="card-badge">{p.fragrance_family || 'Perfume'}</div>
          <div className="card-brand">{p.brand}</div><h3 className="perfume-name">{p.name}</h3>
          <p className="card-meta">{p.concentration || 'Fragrance'} · {p.volume_ml || '—'} ml</p>
          <div className="price-line"><div><small>FROM</small><strong>{kzt(p.best_price_kzt)}</strong></div><span>View offers ↗</span></div>
          {(p.brand.startsWith('Sample') || p.brand.startsWith('Demo')) && <div className="sample-notice">SAMPLE DATA</div>}
        </Link>)}
      </div>}
    <Pagination pagination={data.pagination} onPage={page => setParams(old => { const next = new URLSearchParams(old); next.set('page', page); return next })} />
    <section className="callout"><div><div className="eyebrow">WHY REGISTER?</div><h2>Keep your collection your own.</h2><p>Save perfumes privately, publish the ones you choose and manage price offers from one place.</p></div><Link className="button-link" to={user ? '/perfumes' : '/signup'}>{user ? 'My collection' : 'Create a free account'} ↗</Link></section>
  </div>
}
