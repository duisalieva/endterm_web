import React, { useEffect, useState } from 'react'

export function Filters({ values, onApply, privateMode = false }) {
  const [draft, setDraft] = useState(values)
  useEffect(() => { setDraft(values) }, [JSON.stringify(values)])
  const update = (key, value) => setDraft(prev => ({ ...prev, [key]: value }))
  return <form className="filters" onSubmit={event => { event.preventDefault(); onApply(draft) }}>
    <label>Search by brand or name<input placeholder="Try amber, rose, sandal…" value={draft.search || ''} onChange={e => update('search', e.target.value)} /></label>
    <label>Brand<input placeholder="All brands" value={draft.brand || ''} onChange={e => update('brand', e.target.value)} /></label>
    <label>Bottle (ml)<input type="number" min="1" step="1" placeholder="Any size" value={draft.volume_ml || ''} onChange={e => update('volume_ml', e.target.value)} /></label>
    {privateMode && <label>Status<select value={draft.status || ''} onChange={e => update('status', e.target.value)}>
      <option value="">All statuses</option><option value="owned">Owned</option><option value="wishlist">Wishlist</option><option value="want_to_test">Want to test</option>
    </select></label>}
    <label>Sort by<select value={draft.sort || ''} onChange={e => update('sort', e.target.value)}>
      <option value={privateMode ? 'newest' : 'name_asc'}>{privateMode ? 'Recently added' : 'Name A–Z'}</option>
      <option value="brand_asc">Brand A–Z</option><option value="price_asc">Price: low to high</option>
      <option value="price_desc">Price: high to low</option>{privateMode && <option value="name_asc">Name A–Z</option>}
      {privateMode && <><option value="volume_asc">Smallest bottle</option><option value="volume_desc">Largest bottle</option></>}
    </select></label>
    <div className="filter-actions"><button type="submit">Apply filters ↗</button><button className="ghost" type="button" onClick={() => onApply({})}>Clear</button></div>
  </form>
}

export function Pagination({ pagination, onPage }) {
  if (!pagination || pagination.total_pages <= 1) return null
  const { page, total_pages, total_items } = pagination
  return <nav className="pagination" aria-label="Pagination">
    <span>{total_items} matches · Page {page} of {total_pages}</span>
    <div><button className="outline" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Previous</button>
      <button className="outline" disabled={page >= total_pages} onClick={() => onPage(page + 1)}>Next →</button></div>
  </nav>
}
