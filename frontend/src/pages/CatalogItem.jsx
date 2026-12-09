import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getCatalogItem, getCatalogOffers } from '../api/catalogService'
const price = number => `${Number(number).toLocaleString('en-US')} ₸`
export default function CatalogItem() {
  const { id } = useParams()
  const [item, setItem] = useState(null)
  const [offers, setOffers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    Promise.all([getCatalogItem(id), getCatalogOffers(id)])
      .then(([p, o]) => { if (active) { setItem(p); setOffers(o) } })
      .catch(e => { if (active) setError(e.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [id])
  return <div className="content narrow">
    <Link to="/" className="back-link">← Back to catalog</Link>
    {error && <p role="alert" className="error">{error}</p>}
    {loading ? <div className="page-state">Loading details…</div> : item && <>
      <div className="section-head"><div><div className="eyebrow">PUBLIC PRODUCT DETAILS</div><h1>{item.name}</h1><p className="muted">{item.brand} · {item.concentration || 'Fragrance'} · {item.volume_ml} ml · {item.fragrance_family || '—'}</p></div></div>
      <div className="panel"><h2>Price offers</h2>
        {offers.length === 0 ? <p>No price offers available yet.</p> : <div className="table-wrap"><table><thead><tr><th>Store</th><th>Volume</th><th>Price</th><th>Price / ml</th><th>Status</th><th>Source</th></tr></thead><tbody>
          {offers.map(o => <tr key={o.id}><td>{o.retailer_name}</td><td>{o.volume_ml} ml</td><td><strong>{price(o.price_kzt)}</strong></td><td>{price(Number(o.price_kzt) / o.volume_ml)}</td><td><span className={`status ${o.is_available ? 'ok' : 'off'}`}>{o.is_available ? 'Available' : 'Unavailable'}</span></td><td><a href={o.product_url} target="_blank" rel="noreferrer">Open ↗</a></td></tr>)}
        </tbody></table></div>}
        <p className="muted small">Sample Atelier / Demo Fragrance House offers are fictional teaching data, not current shop quotes.</p>
      </div>
    </>}
  </div>
}
