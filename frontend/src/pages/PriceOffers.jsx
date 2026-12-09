import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getPerfume } from '../api/perfumeService'
import { addOffer, deleteOffer, editOffer, perfumeOffers } from '../api/offerService'
import { addRetailer, listRetailers } from '../api/retailerService'
const money = amount => `${Number(amount).toLocaleString('en-US', { maximumFractionDigits: 2 })} ₸`
const blank = { retailer_id: '', volume_ml: '100', price_kzt: '', product_url: '', is_available: true }
export default function PriceOffers() {
  const { id } = useParams()
  const [perfume, setPerfume] = useState(null)
  const [offers, setOffers] = useState([])
  const [retailers, setRetailers] = useState([])
  const [form, setForm] = useState(null)
  const [editing, setEditing] = useState(null)
  const [storeForm, setStoreForm] = useState(false)
  const [storeName, setStoreName] = useState('')
  const [storeUrl, setStoreUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const refresh = async () => {
    const [p, o, shops] = await Promise.all([getPerfume(id), perfumeOffers(id), listRetailers()])
    setPerfume(p); setOffers(o); setRetailers(shops)
  }
  useEffect(() => {
    let mounted = true
    setLoading(true)
    Promise.all([getPerfume(id), perfumeOffers(id), listRetailers()])
      .then(([p, o, shops]) => { if (mounted) { setPerfume(p); setOffers(o); setRetailers(shops) } })
      .catch(e => { if (mounted) setError(e.message) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [id])
  const resetForm = () => { setForm(null); setEditing(null) }
  const startNew = () => { setForm({ ...blank, volume_ml: String(perfume?.volume_ml || 100), retailer_id: String(retailers[0]?.id || '') }); setEditing(null) }
  const startEdit = o => {
    setForm({ retailer_id: String(o.retailer_id), volume_ml: String(o.volume_ml), price_kzt: String(o.price_kzt), product_url: o.product_url, is_available: o.is_available }); setEditing(o.id)
  }
  const change = (key, val) => setForm(old => ({ ...old, [key]: val }))
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    const data = { perfume_id: Number(id), retailer_id: Number(form.retailer_id), volume_ml: Number(form.volume_ml), price_kzt: form.price_kzt, product_url: form.product_url.trim(), is_available: form.is_available }
    try {
      if (editing) await editOffer(editing, data)
      else await addOffer(data)
      await refresh(); resetForm(); setNotice(editing ? 'Offer updated.' : 'Offer added.')
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function remove(o) {
    if (!window.confirm(`Delete this price offer from ${o.retailer_name}?`)) return
    setBusy(true); setError('')
    try { await deleteOffer(o.id); await refresh(); setNotice('Offer deleted.') }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function createStore(event) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      const store = await addRetailer({ name: storeName, website_url: storeUrl })
      setRetailers(await listRetailers()); setStoreForm(false); setStoreName(''); setStoreUrl('')
      setForm(old => ({ ...(old || blank), retailer_id: String(store.id), volume_ml: old?.volume_ml || String(perfume.volume_ml) }))
      setNotice('Store created. You can now save your offer.')
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  const sorted = [...offers].sort((a, b) => {
    if (a.is_available !== b.is_available) return a.is_available ? -1 : 1
    return Number(a.price_kzt) - Number(b.price_kzt)
  })
  const best = sorted.find(o => o.is_available && o.volume_ml === perfume?.volume_ml)
  return <div className="content narrow">
    <Link to="/perfumes" className="back-link">← My collection</Link>
    {loading ? <div className="page-state">Loading offers…</div> : perfume && <>
      <div className="section-head"><div><div className="eyebrow">COMPARE RETAIL OFFERS</div><h1>{perfume.name}</h1><p>{perfume.brand} · Your bottle: {perfume.volume_ml} ml</p></div>
        <button onClick={startNew}>+ Add price offer</button></div>
      {best && <div className="highlight"><span>LOWEST AVAILABLE PRICE · {perfume.volume_ml} ML</span><strong>{money(best.price_kzt)}</strong><span>at {best.retailer_name}</span></div>}
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="success" role="status">{notice}</p>}
      {form && <section className="panel edit-panel"><div className="section-head compact-head"><h2>{editing ? 'Edit offer' : 'New offer'}</h2><button className="ghost" onClick={resetForm}>Close ✕</button></div>
        <form onSubmit={submit} className="edit-form">
          <label>Store<select required value={form.retailer_id} onChange={e => change('retailer_id', e.target.value)}><option value="">Select a store</option>{retailers.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
          <label>Volume (ml)<input required min="1" step="1" type="number" value={form.volume_ml} onChange={e => change('volume_ml', e.target.value)} /></label>
          <label>Price (KZT)<input required min="0.01" step="0.01" type="number" value={form.price_kzt} onChange={e => change('price_kzt', e.target.value)} /></label>
          <label>Product URL<input required type="url" value={form.product_url} onChange={e => change('product_url', e.target.value)} placeholder="https://…" /></label>
          <label className="check-label"><input type="checkbox" checked={form.is_available} onChange={e => change('is_available', e.target.checked)} /><span>Currently available</span></label>
          <div className="form-action"><button disabled={busy}>{busy ? 'Saving…' : 'Save offer'}</button></div>
        </form><button className="text-button" onClick={() => setStoreForm(v => !v)}>+ Add a new store instead</button>
      </section>}
      {storeForm && <section className="panel edit-panel"><h2>Create a store</h2><form className="edit-form" onSubmit={createStore}>
        <label>Store name<input required maxLength={150} value={storeName} onChange={e => setStoreName(e.target.value)} /></label>
        <label>Website<input required type="url" placeholder="https://example.com" value={storeUrl} onChange={e => setStoreUrl(e.target.value)} /></label>
        <button disabled={busy}>Create store</button><button className="ghost" type="button" onClick={() => setStoreForm(false)}>Cancel</button>
      </form></section>}
      <div className="panel"><div className="section-head compact-head"><div><h2>All price offers</h2><p className="muted">Compare only the same bottle volume; prices entered manually.</p></div><span className="stat-pill">{offers.length} OFFERS</span></div>
        {sorted.length === 0 ? <div className="empty">No offers yet. Add the first store price.</div> : <div className="table-wrap"><table><thead><tr><th>Store</th><th>Volume</th><th>Price</th><th>Price / ml</th><th>Availability</th><th>Actions</th></tr></thead><tbody>
          {sorted.map(o => <tr key={o.id}><td><strong>{o.retailer_name}</strong><div><a href={o.product_url} target="_blank" rel="noreferrer">Product ↗</a></div></td>
            <td>{o.volume_ml} ml</td><td><strong>{money(o.price_kzt)}</strong></td><td>{money(Number(o.price_kzt) / o.volume_ml)}</td>
            <td><span className={`status ${o.is_available ? 'ok' : 'off'}`}>{o.is_available ? 'Available' : 'Unavailable'}</span></td>
            <td><div className="row-actions"><button className="outline" disabled={busy} onClick={() => startEdit(o)}>Edit</button><button className="danger-outline" disabled={busy} onClick={() => remove(o)}>Delete</button></div></td>
          </tr>)}
        </tbody></table></div>}
      </div>
    </>}
  </div>
}
