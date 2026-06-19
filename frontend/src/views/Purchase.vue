<template>
  <div class="page-container">
    <div class="page-header">
      <div style="display:flex; justify-content:space-between; align-items:flex-end;">
        <div>
          <h1>進貨管理</h1>
          <p>建立與追蹤採購訂單，管理進貨流程。</p>
        </div>
        <el-button type="primary" :icon="Plus" @click="openDialog()">建立進貨單</el-button>
      </div>
    </div>

    <!-- Summary Cards -->
    <el-row :gutter="16" style="margin-bottom: 20px;">
      <el-col :span="6" v-for="s in summaries" :key="s.label">
        <div class="mini-stat">
          <div class="mini-label">{{ s.label }}</div>
          <div class="mini-value" :style="{ color: s.color }">{{ s.value }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- Filter Bar -->
    <div class="card" style="margin-bottom: 16px; padding: 16px 20px;">
      <el-row :gutter="12">
        <el-col :span="8">
          <el-input v-model="search" placeholder="搜尋訂單號或供應商..." :prefix-icon="Search" clearable />
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterStatus" placeholder="全部狀態" clearable style="width:100%">
            <el-option label="待處理" value="pending" />
            <el-option label="已訂購" value="ordered" />
            <el-option label="已收貨" value="received" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-col>
      </el-row>
    </div>

    <!-- Table -->
    <div class="card">
      <el-table :data="filteredPurchases" stripe style="width:100%">
        <el-table-column prop="order_no" label="訂單號" width="140" />
        <el-table-column prop="supplier" label="供應商" width="140" />
        <el-table-column prop="date" label="日期" width="110" />
        <el-table-column label="商品項目" min-width="220">
          <template #default="{ row }">
            <div class="items-preview">
              <el-tag
                v-for="(item, i) in row.items.slice(0, 2)"
                :key="i"
                size="small"
                style="margin-right: 4px; margin-bottom: 2px;"
              >
                {{ item.product }} × {{ item.qty }}
              </el-tag>
              <el-tag v-if="row.items.length > 2" size="small" type="info">
                +{{ row.items.length - 2 }} 項
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="總金額" width="140" align="right">
          <template #default="{ row }">
            <span class="total-amount">NT$ {{ row.total.toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="備註" width="100">
          <template #default="{ row }">
            <span style="color:#94a3b8; font-size:12px;">{{ row.note || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="狀態" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="purchaseStatusType(row.status)" size="small">
              {{ purchaseStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'pending'"
              size="small" type="primary"
              @click="updateStatus(row, 'ordered')"
            >確認訂購</el-button>
            <el-button
              v-if="row.status === 'ordered'"
              size="small" type="success"
              @click="updateStatus(row, 'received')"
            >確認收貨</el-button>
            <el-button
              v-if="['pending','ordered'].includes(row.status)"
              size="small" type="danger" text
              @click="updateStatus(row, 'cancelled')"
            >取消</el-button>
            <span v-if="row.status === 'received'" style="color:#94a3b8; font-size:12px;">已完成</span>
            <span v-if="row.status === 'cancelled'" style="color:#ef4444; font-size:12px;">已取消</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- New Purchase Dialog -->
    <el-dialog v-model="dialogVisible" title="建立進貨單" width="680px" destroy-on-close>
      <el-form :model="form" ref="formRef" label-width="80px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="供應商" prop="supplier" :rules="[{required:true,message:'請選擇供應商'}]">
              <el-select v-model="form.supplier" placeholder="選擇供應商" style="width:100%">
                <el-option v-for="s in dataStore.suppliers.filter(s=>s.status==='active')" :key="s.id" :label="s.name" :value="s.name" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="進貨日期" prop="date">
              <el-date-picker v-model="form.date" type="date" format="YYYY-MM-DD" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <!-- Items -->
        <div class="items-section">
          <div class="items-header">
            <span class="items-title">進貨商品</span>
            <el-button size="small" :icon="Plus" @click="addItem">新增商品</el-button>
          </div>

          <el-table :data="form.items" border style="margin-top:8px;">
            <el-table-column label="商品" min-width="180">
              <template #default="{ row }">
                <el-select v-model="row.product" placeholder="選擇商品" size="small" style="width:100%"
                  @change="(v) => fillPrice(row, v)">
                  <el-option v-for="p in dataStore.products" :key="p.id" :label="p.name" :value="p.name" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="數量" width="100">
              <template #default="{ row }">
                <el-input-number v-model="row.qty" :min="1" size="small" style="width:100%" controls-position="right" />
              </template>
            </el-table-column>
            <el-table-column label="進貨價" width="120">
              <template #default="{ row }">
                <el-input-number v-model="row.price" :min="0" size="small" style="width:100%" controls-position="right" />
              </template>
            </el-table-column>
            <el-table-column label="小計" width="120" align="right">
              <template #default="{ row }">
                <span style="font-weight:600; color:#3b82f6;">NT$ {{ (row.qty * row.price).toLocaleString() }}</span>
              </template>
            </el-table-column>
            <el-table-column width="50" align="center">
              <template #default="{ $index }">
                <el-button :icon="Delete" circle size="small" type="danger" text @click="removeItem($index)" />
              </template>
            </el-table-column>
          </el-table>

          <div class="order-total">
            <span>訂單總金額：</span>
            <span class="total-big">NT$ {{ formTotal.toLocaleString() }}</span>
          </div>
        </div>

        <el-form-item label="備註" style="margin-top:8px;">
          <el-input v-model="form.note" type="textarea" :rows="2" placeholder="輸入備註（選填）" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="saving">建立進貨單</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Delete } from '@element-plus/icons-vue'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const search = ref('')
const filterStatus = ref('')
const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref(null)

const defaultForm = () => ({
  supplier: '',
  date: new Date().toISOString().slice(0, 10),
  items: [{ product: '', qty: 1, price: 0 }],
  note: '',
  status: 'pending'
})

const form = ref(defaultForm())

const summaries = computed(() => {
  const total = dataStore.purchases.reduce((s, p) => s + p.total, 0)
  const pending = dataStore.purchases.filter(p => p.status === 'pending').length
  const ordered = dataStore.purchases.filter(p => p.status === 'ordered').length
  const received = dataStore.purchases.filter(p => p.status === 'received').length
  return [
    { label: '總採購金額', value: `NT$ ${total.toLocaleString()}`, color: '#3b82f6' },
    { label: '待處理', value: `${pending} 筆`, color: '#f59e0b' },
    { label: '已訂購', value: `${ordered} 筆`, color: '#6366f1' },
    { label: '已收貨', value: `${received} 筆`, color: '#10b981' },
  ]
})

const filteredPurchases = computed(() => {
  let data = dataStore.purchases
  if (search.value) {
    const q = search.value.toLowerCase()
    data = data.filter(p => p.order_no.toLowerCase().includes(q) || (p.supplier || '').toLowerCase().includes(q))
  }
  if (filterStatus.value) data = data.filter(p => p.status === filterStatus.value)
  return [...data].sort((a, b) => b.date.localeCompare(a.date))
})

const formTotal = computed(() => form.value.items.reduce((s, i) => s + i.qty * i.price, 0))

const purchaseStatusType = (s) => ({
  pending: 'warning', ordered: 'primary', received: 'success', cancelled: 'danger'
}[s] || 'info')

const purchaseStatusLabel = (s) => ({
  pending: '待處理', ordered: '已訂購', received: '已收貨', cancelled: '已取消'
}[s] || s)

const addItem = () => form.value.items.push({ product: '', qty: 1, price: 0 })
const removeItem = (i) => {
  if (form.value.items.length > 1) form.value.items.splice(i, 1)
}

const fillPrice = (row, name) => {
  const product = dataStore.products.find(p => p.name === name)
  if (product) row.price = product.costPrice
}

const openDialog = () => {
  form.value = defaultForm()
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!form.value.supplier) return ElMessage.warning('請選擇供應商')
  if (form.value.items.some(i => !i.product)) return ElMessage.warning('請選擇所有商品')
  saving.value = true
  try {
    await dataStore.addPurchase({ ...form.value, total: formTotal.value })
    ElMessage.success('進貨單已建立')
    dialogVisible.value = false
  } finally {
    saving.value = false
  }
}

const updateStatus = (row, status) => {
  const labels = { ordered: '確認訂購', received: '確認收貨', cancelled: '取消' }
  ElMessageBox.confirm(`確定要${labels[status]}「${row.order_no}」嗎？`, '確認操作', {
    confirmButtonText: '確定',
    cancelButtonText: '取消',
    type: status === 'cancelled' ? 'warning' : 'info'
  }).then(async () => {
    await dataStore.updatePurchaseStatus(row.id, status)
    ElMessage.success(`訂單已${labels[status]}`)
  }).catch(() => {})
}
</script>

<style scoped>
.mini-stat {
  background: white;
  border-radius: 12px;
  padding: 16px 20px;
  box-shadow: var(--shadow);
}

.mini-label {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
}

.mini-value {
  font-size: 22px;
  font-weight: 700;
  margin-top: 6px;
}

.items-section {
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 16px;
  margin-bottom: 16px;
}

.items-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.items-title {
  font-size: 14px;
  font-weight: 600;
  color: #1a1a2e;
}

.order-total {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  font-size: 13px;
  color: #64748b;
}

.total-big {
  font-size: 20px;
  font-weight: 700;
  color: #3b82f6;
}

.total-amount {
  font-weight: 600;
  color: #6366f1;
}
</style>
