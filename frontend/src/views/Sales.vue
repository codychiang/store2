<template>
  <div class="page-container">
    <div class="page-header">
      <div style="display:flex; justify-content:space-between; align-items:flex-end;">
        <div>
          <h1>銷售管理</h1>
          <p>建立銷售訂單，追蹤收款與出貨狀態。</p>
        </div>
        <el-button type="primary" :icon="Plus" @click="openDialog()">新增銷售單</el-button>
      </div>
    </div>

    <!-- Summary Cards -->
    <el-row :gutter="16" style="margin-bottom: 20px;">
      <el-col :span="6" v-for="s in summaries" :key="s.label">
        <div class="mini-stat" :style="{ borderLeft: `4px solid ${s.color}` }">
          <div class="mini-label">{{ s.label }}</div>
          <div class="mini-value" :style="{ color: s.color }">{{ s.value }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- Filter Bar -->
    <div class="card" style="margin-bottom: 16px; padding: 16px 20px;">
      <el-row :gutter="12">
        <el-col :span="8">
          <el-input v-model="search" placeholder="搜尋訂單號或客戶名稱..." :prefix-icon="Search" clearable />
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterStatus" placeholder="全部狀態" clearable style="width:100%">
            <el-option label="完成" value="completed" />
            <el-option label="待處理" value="pending" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterPayment" placeholder="付款方式" clearable style="width:100%">
            <el-option label="現金" value="cash" />
            <el-option label="轉帳" value="transfer" />
            <el-option label="信用卡" value="credit" />
          </el-select>
        </el-col>
      </el-row>
    </div>

    <!-- Table -->
    <div class="card">
      <el-table :data="filteredSales" stripe style="width:100%">
        <el-table-column prop="order_no" label="訂單號" width="140" />
        <el-table-column prop="customer" label="客戶" width="160" />
        <el-table-column prop="date" label="日期" width="110" />
        <el-table-column label="商品" min-width="200">
          <template #default="{ row }">
            <div>
              <el-tag
                v-for="(item, i) in row.items.slice(0, 2)"
                :key="i"
                size="small"
                type="info"
                style="margin-right: 4px; margin-bottom: 2px;"
              >
                {{ item.product }} × {{ item.qty }}
              </el-tag>
              <el-tag v-if="row.items.length > 2" size="small">+{{ row.items.length - 2 }}</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="金額" width="140" align="right">
          <template #default="{ row }">
            <span class="sale-amount">NT$ {{ row.total.toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="付款" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="paymentType(row.payment)" size="small">{{ paymentLabel(row.payment) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="狀態" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" align="center" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'pending'" size="small" type="success"
              @click="updateStatus(row, 'completed')">確認完成</el-button>
            <el-button v-if="row.status === 'pending'" size="small" type="danger" text
              @click="updateStatus(row, 'cancelled')">取消</el-button>
            <el-button size="small" text :icon="View" @click="viewDetail(row)">明細</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- New Sale Dialog -->
    <el-dialog v-model="dialogVisible" title="新增銷售單" width="700px" destroy-on-close>
      <el-form :model="form" ref="formRef" label-width="80px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="客戶名稱" prop="customer" :rules="[{required:true,message:'請輸入客戶名稱'}]">
              <el-input v-model="form.customer" placeholder="輸入客戶名稱" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="銷售日期">
              <el-date-picker v-model="form.date" type="date" format="YYYY-MM-DD" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="付款方式">
              <el-select v-model="form.payment" style="width:100%">
                <el-option label="現金" value="cash" />
                <el-option label="轉帳" value="transfer" />
                <el-option label="信用卡" value="credit" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <div class="items-section">
          <div class="items-header">
            <span class="items-title">銷售商品</span>
            <el-button size="small" :icon="Plus" @click="addItem">新增商品</el-button>
          </div>

          <el-table :data="form.items" border style="margin-top:8px;">
            <el-table-column label="商品" min-width="180">
              <template #default="{ row }">
                <el-select v-model="row.product" placeholder="選擇商品" size="small" style="width:100%"
                  @change="(v) => fillSalePrice(row, v)">
                  <el-option
                    v-for="p in dataStore.products.filter(p=>p.status==='active')"
                    :key="p.id"
                    :label="`${p.name} (庫存:${p.stock})`"
                    :value="p.name"
                    :disabled="p.stock === 0"
                  />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="數量" width="100">
              <template #default="{ row }">
                <el-input-number v-model="row.qty" :min="1" :max="getStock(row.product)" size="small" style="width:100%" controls-position="right" />
              </template>
            </el-table-column>
            <el-table-column label="售價" width="130">
              <template #default="{ row }">
                <el-input-number v-model="row.price" :min="0" size="small" style="width:100%" controls-position="right" />
              </template>
            </el-table-column>
            <el-table-column label="小計" width="130" align="right">
              <template #default="{ row }">
                <span style="font-weight:600; color:#10b981;">NT$ {{ (row.qty * row.price).toLocaleString() }}</span>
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

        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="訂單狀態">
              <el-select v-model="form.status" style="width:100%">
                <el-option label="完成" value="completed" />
                <el-option label="待處理" value="pending" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="saving">建立銷售單</el-button>
      </template>
    </el-dialog>

    <!-- Detail Dialog -->
    <el-dialog v-model="detailVisible" title="訂單明細" width="480px">
      <div v-if="detailRow" class="detail-content">
        <div class="detail-header">
          <div class="detail-order-no">{{ detailRow.order_no }}</div>
          <el-tag :type="statusType(detailRow.status)">{{ statusLabel(detailRow.status) }}</el-tag>
        </div>
        <el-descriptions :column="2" border class="detail-desc">
          <el-descriptions-item label="客戶">{{ detailRow.customer }}</el-descriptions-item>
          <el-descriptions-item label="日期">{{ detailRow.date }}</el-descriptions-item>
          <el-descriptions-item label="付款方式">{{ paymentLabel(detailRow.payment) }}</el-descriptions-item>
          <el-descriptions-item label="總金額">
            <span style="font-weight:700; color:#3b82f6;">NT$ {{ detailRow.total.toLocaleString() }}</span>
          </el-descriptions-item>
        </el-descriptions>
        <div class="detail-items-title">商品明細</div>
        <el-table :data="detailRow.items" border>
          <el-table-column prop="product" label="商品" />
          <el-table-column prop="qty" label="數量" width="70" align="center" />
          <el-table-column label="單價" width="120" align="right">
            <template #default="{ row }">NT$ {{ row.price.toLocaleString() }}</template>
          </el-table-column>
          <el-table-column label="小計" width="120" align="right">
            <template #default="{ row }">
              <span style="font-weight:600;">NT$ {{ (row.qty * row.price).toLocaleString() }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Delete, View } from '@element-plus/icons-vue'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const search = ref('')
const filterStatus = ref('')
const filterPayment = ref('')
const dialogVisible = ref(false)
const detailVisible = ref(false)
const detailRow = ref(null)
const saving = ref(false)
const formRef = ref(null)

const defaultForm = () => ({
  customer: '',
  date: new Date().toISOString().slice(0, 10),
  payment: 'cash',
  status: 'completed',
  items: [{ product: '', qty: 1, price: 0 }]
})

const form = ref(defaultForm())

const summaries = computed(() => {
  const completed = dataStore.sales.filter(s => s.status === 'completed')
  const total = completed.reduce((s, o) => s + o.total, 0)
  const pending = dataStore.sales.filter(s => s.status === 'pending').length
  const cancelled = dataStore.sales.filter(s => s.status === 'cancelled').length
  const avg = completed.length ? Math.round(total / completed.length) : 0
  return [
    { label: '總銷售金額', value: `NT$ ${total.toLocaleString()}`, color: '#3b82f6' },
    { label: '完成訂單', value: `${completed.length} 筆`, color: '#10b981' },
    { label: '待處理', value: `${pending} 筆`, color: '#f59e0b' },
    { label: '平均客單價', value: `NT$ ${avg.toLocaleString()}`, color: '#6366f1' },
  ]
})

const filteredSales = computed(() => {
  let data = dataStore.sales
  if (search.value) {
    const q = search.value.toLowerCase()
    data = data.filter(s => s.order_no.toLowerCase().includes(q) || s.customer.toLowerCase().includes(q))
  }
  if (filterStatus.value) data = data.filter(s => s.status === filterStatus.value)
  if (filterPayment.value) data = data.filter(s => s.payment === filterPayment.value)
  return [...data].sort((a, b) => b.date.localeCompare(a.date))
})

const formTotal = computed(() => form.value.items.reduce((s, i) => s + i.qty * i.price, 0))

const statusType = (s) => ({ completed: 'success', pending: 'warning', cancelled: 'danger' }[s] || 'info')
const statusLabel = (s) => ({ completed: '完成', pending: '待處理', cancelled: '已取消' }[s] || s)
const paymentType = (s) => ({ cash: 'success', transfer: 'primary', credit: 'warning' }[s] || 'info')
const paymentLabel = (s) => ({ cash: '現金', transfer: '轉帳', credit: '信用卡' }[s] || s)

const getStock = (name) => {
  const p = dataStore.products.find(p => p.name === name)
  return p ? p.stock : 999
}

const addItem = () => form.value.items.push({ product: '', qty: 1, price: 0 })
const removeItem = (i) => {
  if (form.value.items.length > 1) form.value.items.splice(i, 1)
}

const fillSalePrice = (row, name) => {
  const product = dataStore.products.find(p => p.name === name)
  if (product) row.price = product.sellPrice
}

const openDialog = () => {
  form.value = defaultForm()
  dialogVisible.value = true
}

const viewDetail = (row) => {
  detailRow.value = row
  detailVisible.value = true
}

const handleSubmit = async () => {
  if (!form.value.customer) return ElMessage.warning('請輸入客戶名稱')
  if (form.value.items.some(i => !i.product)) return ElMessage.warning('請選擇所有商品')
  saving.value = true
  try {
    await dataStore.addSale({ ...form.value, total: formTotal.value })
    ElMessage.success('銷售單已建立')
    dialogVisible.value = false
  } finally {
    saving.value = false
  }
}

const updateStatus = (row, status) => {
  ElMessageBox.confirm(`確定要${status === 'completed' ? '確認完成' : '取消'}此訂單嗎？`, '確認', {
    confirmButtonText: '確定',
    cancelButtonText: '取消',
    type: 'info'
  }).then(async () => {
    await dataStore.updateSaleStatus(row.id, status)
    ElMessage.success('狀態已更新')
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
  color: #10b981;
}

.sale-amount {
  font-weight: 600;
  color: #10b981;
}

.detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.detail-order-no {
  font-size: 18px;
  font-weight: 700;
  color: #1a1a2e;
}

.detail-desc {
  margin-bottom: 16px;
}

.detail-items-title {
  font-size: 14px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 8px;
}
</style>
