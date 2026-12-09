import React, { useEffect, useState } from 'react'
import { useAuth } from '../AuthContext'
import { addRetailer, deleteRetailer, editRetailer, listRetailers } from '../api/retailerService'
export default function Stores() {
  const { user } = useAuth()
  const [stores, setStores] = useState([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState(null)
  const [editing, setEditing] = useState(null)
  const refresh = async () => setStores(await listRetailers())
  useEffect(() => { let active = true; listRetailers().then(d => { if (active) setStores(d) }).catch(e => { if (active) setError(e.message) }).finally(() => { if (active) setLoading(false) }); return () => { active = false } }, [])
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      if (editing) await editRetailer(editing, form)
      else await addRetailer(form)
      setForm(null); setEditing(null); await refresh(); setNotice('Store saved.')
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function remove(store) {
    if (!window.confirm(`Delete ${store.name}? Stores with existing offers cannot be removed.`)) return
    setBusy(true); setError('')
    try { await deleteRetailer(store.id); await refresh(); setNotice('Store removed.') }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  return <div className="content narrow">
    <div className="section-head"><div><div className="eyebrow">PRICE SOURCES</div><h1>Retail stores</h1><p>Browse stores and manage the ones you created.</p></div>
      <button onClick={() => { setForm({ name: '', website_url: '' }); setEditing(null) }}>+ Add store</button></div>
    {error && <p className="error" role="alert">{error}</p>}{notice && <p className="success" role="status">{notice}</p>}
    {form && <section className="panel edit-panel"><h2>{editing ? 'Edit store' : 'New store'}</h2><form className="edit-form" onSubmit={submit}>
      <label>Store name<input required maxLength={150} value={form.name} onChange={e => setForm(old => ({ ...old, name: e.target.value }))} /></label>
      <label>Website<input required type="url" value={form.website_url} onChange={e => setForm(old => ({ ...old, website_url: e.target.value }))} /></label>
      <button disabled={busy}>{busy ? 'Saving…' : 'Save store'}</button><button className="ghost" type="button" onClick={() => setForm(null)}>Cancel</button>
    </form></section>}
    {loading ? <div className="page-state">Loading stores…</div> : <div className="panel"><div className="table-wrap"><table><thead><tr><th>Name</th><th>Website</th><th>Ownership</th><th>Actions</th></tr></thead><tbody>
      {stores.map(store => <tr key={store.id}><td><strong>{store.name}</strong></td><td><a href={store.website_url} target="_blank" rel="noreferrer">Open website ↗</a></td>
        <td>{store.created_by === user?.id ? <span className="status ok">Your store</span> : <span className="status off">Shared directory</span>}</td>
        <td>{store.created_by === user?.id && <div className="row-actions"><button className="outline" onClick={() => { setForm({ name: store.name, website_url: store.website_url }); setEditing(store.id) }}>Edit</button><button className="danger-outline" disabled={busy} onClick={() => remove(store)}>Delete</button></div>}</td></tr>)}
    </tbody></table></div></div>}
  </div>
}
