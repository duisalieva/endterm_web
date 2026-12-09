import { request, query } from './client'
export const listPerfumes = (params = {}) => request(`/perfumes${query(params)}`)
export const getPerfume = (id) => request(`/perfumes/${id}`)
export const addPerfume = (data) => request('/perfumes', { method: 'POST', body: JSON.stringify(data) })
export const editPerfume = (id, data) => request(`/perfumes/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const patchPerfume = (id, data) => request(`/perfumes/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const deletePerfume = (id) => request(`/perfumes/${id}`, { method: 'DELETE' })
