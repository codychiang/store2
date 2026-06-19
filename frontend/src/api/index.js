import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

// Products
export const getProducts = () => api.get('/products')
export const createProduct = (data) => api.post('/products', data)
export const updateProduct = (id, data) => api.put(`/products/${id}`, data)
export const deleteProduct = (id) => api.delete(`/products/${id}`)

// Suppliers
export const getSuppliers = () => api.get('/suppliers')
export const createSupplier = (data) => api.post('/suppliers', data)
export const updateSupplier = (id, data) => api.put(`/suppliers/${id}`, data)
export const deleteSupplier = (id) => api.delete(`/suppliers/${id}`)

// Purchases
export const getPurchases = () => api.get('/purchases')
export const createPurchase = (data) => api.post('/purchases', data)
export const updatePurchaseStatus = (id, status) => api.put(`/purchases/${id}/status`, { status })

// Sales
export const getSales = () => api.get('/sales')
export const createSale = (data) => api.post('/sales', data)
export const updateSaleStatus = (id, status) => api.put(`/sales/${id}/status`, { status })

// Dashboard
export const getDashboardStats = () => api.get('/dashboard/stats')

export default api
