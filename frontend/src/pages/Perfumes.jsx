import React, { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { addPerfume, deletePerfume, editPerfume, listPerfumes } from '../api/perfumeService'
import { Filters, Pagination } from '../components/Filters'

const empty = {
  brand: '', name: '', concentration: 'EDP', volume_ml: '100',
  remaining_ml: '', status: 'wishlist', top_notes: '', heart_notes: '',
  base_notes: '', fragrance_family: '', is_public: false,
}
const textOptional = ['concentration', 'top_notes', 'heart_notes', 'base_notes', 'fragrance_family']
function toForm(item) {
  return Object.fromEntries(Object.keys(empty).map(key => [key, item[key] ?? empty[key]]))
}
function payload(form) {
  const data = {
    brand: form.brand.trim(), name: form.name.trim(), status: form.status,
    volume_ml: form.volume_ml === '' ? null : Number(form.volume_ml),
    remaining_ml: form.status === 'owned' && form.remaining_ml !== '' ? Number(form.remaining_ml) : null,
    is_public: Boolean(form.is_public),
  }
  for (const field of textOptional) data[field] = form[field]?.trim() || null
  return data
}

export default function Perfumes() {
  const [params, setParams] = useSearchParams()
  const [version, setVersion] = useState(0)
  const values = Object.fromEntries(params.entries())
  const [result, setResult] = useState({ results: [], pagination: null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState(null)
  const [editing, setEditing] = useState(null)
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    listPerfumes(values).then(data => { if (active) setResult(data) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [params.toString(), version])
  const refresh = () => setVersion(n => n + 1)
  const change = (key, value) => setForm(previous => ({ ...previous, [key]: value }))
  const applyFilters = next => {
    const cleaned = Object.fromEntries(Object.entries(next).filter(([, v]) => v !== '' && v !== undefined && v !== null))
    delete cleaned.page; setParams(cleaned)
  }
  async function submit(event) {
    event.preventDefault()
    setError(''); setNotice('')
    const data = payload(form)
    if (!data.brand || !data.name || !Number.isInteger(data.volume_ml) || data.volume_ml < 1) {
      setError('Brand, name and positive bottle volume are required.'); return
    }
    if (data.remaining_ml !== null && (!Number.isInteger(data.remaining_ml) || data.remaining_ml < 0 || data.remaining_ml > data.volume_ml)) {
      setError('Remaining volume must be within the bottle volume.'); return
    }
    setSaving(true)
    try {
      if (editing) await editPerfume(editing, data)
      else await addPerfume(data)
      setNotice(editing ? 'Perfume updated.' : 'Perfume added.')
      setForm(null); setEditing(null); refresh()
    } catch (err) { setError(err.message) }
    finally { setSaving(false) }
  }
  async function remove(item) {
    if (!window.confirm(`Delete ${item.brand} — ${item.name}? Related offers will also be deleted.`)) return
    setSaving(true); setError(''); setNotice('')
    try { await deletePerfume(item.id); setNotice('Perfume removed.'); refresh() }
    catch (err) { setError(err.message) }
    finally { setSaving(false) }
  }
  const startEdit = item => { setEditing(item.id); setForm(toForm(item)); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  return <div className="content">
    <div className="section-head"><div><div className="eyebrow">YOUR PRIVATE SPACE</div><h1>My collection</h1>
      <p>Only you can edit your perfumes. Share selected items with the public Explore catalog.</p></div>
      <button onClick={() => { setForm({ ...empty }); setEditing(null); setError('') }}>+ Add perfume</button>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {notice && <p className="success" role="status">{notice}</p>}
    {form && <section className="panel edit-panel">
      <div className="section-head compact-head"><h2>{editing ? 'Edit perfume' : 'New perfume'}</h2><button className="ghost" onClick={() => { setForm(null); setEditing(null) }}>Close ✕</button></div>
      <form onSubmit={submit} className="edit-form">
        <label>Brand *<input required maxLength={100} value={form.brand} onChange={e => change('brand', e.target.value)} /></label>
        <label>Name *<input required maxLength={150} value={form.name} onChange={e => change('name', e.target.value)} /></label>
        <label>Status<select value={form.status} onChange={e => change('status', e.target.value)}><option value="wishlist">Wishlist</option><option value="owned">Owned</option><option value="want_to_test">Want to test</option></select></label>
        <label>Bottle size (ml) *<input type="number" min="1" step="1" required value={form.volume_ml} onChange={e => change('volume_ml', e.target.value)} /></label>
        {form.status === 'owned' && <label>Remaining (ml)<input type="number" min="0" step="1" value={form.remaining_ml} onChange={e => change('remaining_ml', e.target.value)} /></label>}
        <label>Concentration<input value={form.concentration} maxLength={30} onChange={e => change('concentration', e.target.value)} /></label>
        <label>Fragrance family<input value={form.fragrance_family} maxLength={100} onChange={e => change('fragrance_family', e.target.value)} /></label>
        <label>Top notes<input value={form.top_notes} onChange={e => change('top_notes', e.target.value)} /></label>
        <label>Heart notes<input value={form.heart_notes} onChange={e => change('heart_notes', e.target.value)} /></label>
        <label>Base notes<input value={form.base_notes} onChange={e => change('base_notes', e.target.value)} /></label>
        <label className="check-label"><input type="checkbox" checked={!!form.is_public} onChange={e => change('is_public', e.target.checked)} /><span>Share perfume name and price offers publicly (remaining amount stays private)</span></label>
        <div className="form-action"><button type="submit" disabled={saving}>{saving ? 'Saving…' : editing ? 'Save changes' : 'Add to collection'}</button></div>
      </form>
    </section>}
    <Filters values={values} onApply={applyFilters} privateMode />
    <div className="list-toolbar"><span>{result.pagination?.total_items ?? '—'} perfumes in your collection</span><span>🔒 PRIVATE BY DEFAULT</span></div>
    {loading ? <div className="page-state">Loading collection…</div> : result.results.length === 0 ?
      <div className="empty"><h3>Nothing here yet</h3><p>Add a perfume or change your search filters.</p></div> :
      <div className="perfume-grid">
        {result.results.map((p, index) => <article key={p.id} className="perfume-card">
          <div className={`card-image swatch-${index % 6}`} aria-hidden="true"><span>◈</span></div>
          <div className="card-badge">{p.status.replaceAll('_', ' ')}</div>
          <div className="card-brand">{p.brand}</div><h3 className="perfume-name">{p.name}</h3>
          <p className="card-meta">{p.volume_ml || '—'} ml · {p.concentration || 'Fragrance'} · {p.fragrance_family || '—'}</p>
          {p.status === 'owned' && <p className="card-meta">{p.remaining_ml ?? '—'} ml remaining</p>}
          <div className="subtle-label">{p.is_public ? '◉ Listed in Explore' : '◌ Private entry'}</div>
          <div className="price-line"><div><small>BEST BOTTLE PRICE</small><strong>{p.best_price_kzt ? `${Number(p.best_price_kzt).toLocaleString('en-US')} ₸` : 'Not tracked'}</strong></div></div>
          <div className="card-actions"><Link className="outline" to={`/perfumes/${p.id}/offers`}>Price offers ↗</Link><button className="outline" onClick={() => startEdit(p)}>Edit</button><button className="danger-outline" disabled={saving} onClick={() => remove(p)}>Delete</button></div>
        </article>)}
      </div>}
    <Pagination pagination={result.pagination} onPage={page => setParams(old => { const next = new URLSearchParams(old); next.set('page', page); return next })} />
  </div>
}
