import { request } from './client'
export const listRetailers = () => request('/retailers')
export const addRetailer = (data) => request('/retailers', { method: 'POST', body: JSON.stringify(data) })
export const editRetailer = (id, data) => request(`/retailers/${id}`, { method: 'PUT', body: JSON.stringify(data) })
export const deleteRetailer = (id) => request(`/retailers/${id}`, { method: 'DELETE' })
