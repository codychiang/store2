import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '../api/index'

export const useAppStore = defineStore('app', () => {
  const sidebarCollapsed = ref(false)
  const toggleSidebar = () => { sidebarCollapsed.value = !sidebarCollapsed.value }
  return { sidebarCollapsed, toggleSidebar }
})

export const useDataStore = defineStore('data', () => {
  const products = ref([])
  const suppliers = ref([])
  const purchases = ref([])
  const sales = ref([])
  const dashboardStats = ref(null)
  const loading = ref({ products: false, suppliers: false, purchases: false, sales: false, dashboard: false })

  // --- computed ---
  const lowStockProducts = computed(() =>
    products.value.filter(p => p.stock <= p.min_stock && p.status === 'active')
  )

  const totalInventoryValue = computed(() =>
    products.value.reduce((sum, p) => sum + p.stock * Number(p.cost_price), 0)
  )

  const monthlySales = computed(() => {
    if (dashboardStats.value?.monthly_trend) return dashboardStats.value.monthly_trend
    return { months: [], sales: [], purchases: [] }
  })

  // --- Products ---
  const fetchProducts = async () => {
    loading.value.products = true
    try {
      const { data } = await api.getProducts()
      products.value = data.map(p => ({
        ...p,
        costPrice: Number(p.cost_price),
        sellPrice: Number(p.sell_price),
        minStock: p.min_stock,
        supplier: p.supplier,
      }))
    } finally {
      loading.value.products = false
    }
  }

  const addProduct = async (form) => {
    const payload = {
      code: form.code, name: form.name, category: form.category, unit: form.unit,
      cost_price: form.costPrice, sell_price: form.sellPrice,
      stock: form.stock, min_stock: form.minStock,
      supplier_id: suppliers.value.find(s => s.name === form.supplier)?.id || null,
      status: form.status
    }
    const { data } = await api.createProduct(payload)
    await fetchProducts()
    return data
  }

  const updateProduct = async (id, form) => {
    const payload = {
      code: form.code, name: form.name, category: form.category, unit: form.unit,
      cost_price: form.costPrice ?? form.cost_price,
      sell_price: form.sellPrice ?? form.sell_price,
      stock: form.stock,
      min_stock: form.minStock ?? form.min_stock,
      supplier_id: suppliers.value.find(s => s.name === form.supplier)?.id || form.supplier_id || null,
      status: form.status
    }
    await api.updateProduct(id, payload)
    await fetchProducts()
  }

  const deleteProduct = async (id) => {
    await api.deleteProduct(id)
    await fetchProducts()
  }

  // --- Suppliers ---
  const fetchSuppliers = async () => {
    loading.value.suppliers = true
    try {
      const { data } = await api.getSuppliers()
      suppliers.value = data
    } finally {
      loading.value.suppliers = false
    }
  }

  const addSupplier = async (form) => {
    await api.createSupplier({ ...form })
    await fetchSuppliers()
  }

  const updateSupplier = async (id, form) => {
    await api.updateSupplier(id, { ...form })
    await fetchSuppliers()
  }

  const deleteSupplier = async (id) => {
    await api.deleteSupplier(id)
    await fetchSuppliers()
  }

  // --- Purchases ---
  const fetchPurchases = async () => {
    loading.value.purchases = true
    try {
      const { data } = await api.getPurchases()
      purchases.value = data.map(p => ({
        ...p,
        total: Number(p.total),
        items: p.items.map(i => ({ ...i, price: Number(i.price) }))
      }))
    } finally {
      loading.value.purchases = false
    }
  }

  const addPurchase = async (form) => {
    const supplier = suppliers.value.find(s => s.name === form.supplier)
    const payload = {
      supplier_id: supplier?.id || null,
      supplier: form.supplier,
      date: form.date,
      note: form.note || '',
      status: form.status || 'pending',
      items: form.items.map(i => ({
        product_name: i.product,
        qty: i.qty,
        price: i.price
      }))
    }
    await api.createPurchase(payload)
    await fetchPurchases()
  }

  const updatePurchaseStatus = async (id, status) => {
    await api.updatePurchaseStatus(id, status)
    await fetchPurchases()
    await fetchProducts()
  }

  // --- Sales ---
  const fetchSales = async () => {
    loading.value.sales = true
    try {
      const { data } = await api.getSales()
      sales.value = data.map(s => ({
        ...s,
        total: Number(s.total),
        items: s.items.map(i => ({ ...i, price: Number(i.price) }))
      }))
    } finally {
      loading.value.sales = false
    }
  }

  const addSale = async (form) => {
    const payload = {
      customer: form.customer,
      date: form.date,
      payment: form.payment,
      status: form.status,
      items: form.items.map(i => ({
        product_name: i.product,
        qty: i.qty,
        price: i.price
      }))
    }
    await api.createSale(payload)
    await fetchSales()
    await fetchProducts()
  }

  const updateSaleStatus = async (id, status) => {
    await api.updateSaleStatus(id, status)
    await fetchSales()
    await fetchProducts()
  }

  // --- Dashboard ---
  const fetchDashboard = async () => {
    loading.value.dashboard = true
    try {
      const { data } = await api.getDashboardStats()
      dashboardStats.value = data
    } finally {
      loading.value.dashboard = false
    }
  }

  // Bootstrap: load all data
  const bootstrap = async () => {
    await Promise.all([
      fetchSuppliers(),
      fetchProducts(),
      fetchPurchases(),
      fetchSales(),
      fetchDashboard(),
    ])
  }

  return {
    products, suppliers, purchases, sales, dashboardStats, loading,
    lowStockProducts, totalInventoryValue, monthlySales,
    fetchProducts, addProduct, updateProduct, deleteProduct,
    fetchSuppliers, addSupplier, updateSupplier, deleteSupplier,
    fetchPurchases, addPurchase, updatePurchaseStatus,
    fetchSales, addSale, updateSaleStatus,
    fetchDashboard, bootstrap,
  }
})
