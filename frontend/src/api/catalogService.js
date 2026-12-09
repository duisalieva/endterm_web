import { request, query } from './client'
export const exploreCatalog = (params = {}) => request(`/catalog${query(params)}`)
export const getCatalogItem = (id) => request(`/catalog/${id}`)
export const getCatalogOffers = (id) => request(`/catalog/${id}/offers`)
