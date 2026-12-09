import { request } from './client'
export const signUp = (data) => request('/auth/signup', { method: 'POST', body: JSON.stringify(data) })
export const signIn = (data) => request('/auth/login', { method: 'POST', body: JSON.stringify(data) })
export const signOut = () => request('/auth/logout', { method: 'POST' })
export const currentUser = () => request('/auth/me')
export const changeUsername = (username) => request('/auth/username', { method: 'PATCH', body: JSON.stringify({ username }) })
export const changePassword = (current_password, new_password) => request('/auth/password', { method: 'PATCH', body: JSON.stringify({ current_password, new_password }) })
export const getProfile = () => request('/profile')
export const updateProfile = (data) => request('/profile', { method: 'PATCH', body: JSON.stringify(data) })
