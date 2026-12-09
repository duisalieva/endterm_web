import { request, query } from './client'
export const perfumeOffers = (id) => request(`/perfumes/${id}/offers`)
export const cheapestOffer = (id, volume_ml) => request(`/perfumes/${id}/cheapest${query({ volume_ml })}`)
export const addOffer = (data) => request('/price-offers', { method: 'POST', body: JSON.stringify(data) })
export const editOffer = (id, data) => request(`/price-offers/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const deleteOffer = (id) => request(`/price-offers/${id}`, { method: 'DELETE' })
