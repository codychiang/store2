<template>
  <div class="page-container">
    <div class="page-header">
      <h1>庫存管理</h1>
      <p>即時掌握庫存狀況，避免缺貨與積壓。</p>
    </div>

    <!-- Summary -->
    <el-row :gutter="16" style="margin-bottom: 20px;">
      <el-col :span="6">
        <div class="inv-stat">
          <div class="inv-icon" style="background:rgba(59,130,246,0.1);">
            <el-icon size="24" color="#3b82f6"><Box /></el-icon>
          </div>
          <div>
            <div class="inv-label">商品種類</div>
            <div class="inv-val">{{ dataStore.products.length }} 種</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="inv-stat">
          <div class="inv-icon" style="background:rgba(16,185,129,0.1);">
            <el-icon size="24" color="#10b981"><Coin /></el-icon>
          </div>
          <div>
            <div class="inv-label">庫存總值</div>
            <div class="inv-val">NT$ {{ Math.round(dataStore.totalInventoryValue / 10000) }}萬</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="inv-stat">
          <div class="inv-icon" style="background:rgba(245,158,11,0.1);">
            <el-icon size="24" color="#f59e0b"><Warning /></el-icon>
          </div>
          <div>
            <div class="inv-label">庫存警告</div>
            <div class="inv-val" style="color:#f59e0b;">{{ dataStore.lowStockProducts.length }} 項</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="inv-stat">
          <div class="inv-icon" style="background:rgba(99,102,241,0.1);">
            <el-icon size="24" color="#6366f1"><DataAnalysis /></el-icon>
          </div>
          <div>
            <div class="inv-label">平均庫存量</div>
            <div class="inv-val">
              {{ Math.round(dataStore.products.reduce((s, p) => s + p.stock, 0) / dataStore.products.length) }} 件
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- Alert Banner -->
    <el-alert
      v-if="dataStore.lowStockProducts.length > 0"
      :title="`⚠️ 有 ${dataStore.lowStockProducts.length} 項商品庫存低於安全庫存量，建議盡快補貨！`"
      type="warning"
      show-icon
      style="margin-bottom: 16px; border-radius: 10px;"
      :closable="false"
    />

    <!-- Tabs -->
    <div class="card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="全部商品" name="all" />
        <el-tab-pane name="low">
          <template #label>
            <span>
              庫存警告
              <el-badge
                :value="dataStore.lowStockProducts.length"
                :hidden="!dataStore.lowStockProducts.length"
                type="danger"
                style="margin-left: 4px;"
              />
            </span>
          </template>
        </el-tab-pane>
        <el-tab-pane label="充足庫存" name="good" />
      </el-tabs>

      <!-- Search -->
      <div style="display:flex; gap:12px; margin-bottom:16px; margin-top:4px;">
        <el-input v-model="search" placeholder="搜尋商品..." :prefix-icon="Search" clearable style="width:280px;" />
        <el-select v-model="filterCategory" placeholder="全部分類" clearable style="width:150px;">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
      </div>

      <el-table :data="tableData" stripe :row-class-name="rowClass">
        <el-table-column prop="code" label="代碼" width="90" />
        <el-table-column label="商品名稱" min-width="200">
          <template #default="{ row }">
            <div style="display:flex; align-items:center; gap:10px;">
              <div class="cat-badge" :style="{ background: catColor(row.category) }">
                {{ row.category[0] }}
              </div>
              <div>
                <div style="font-weight:500; font-size:13px;">{{ row.name }}</div>
                <div style="font-size:11px; color:#94a3b8;">{{ row.category }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="目前庫存" width="120" align="center">
          <template #default="{ row }">
            <el-tag :type="stockTagType(row)" size="default" effect="light">
              {{ row.stock }} {{ row.unit }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="安全庫存" width="100" align="center">
          <template #default="{ row }">
            <span style="color:#64748b;">{{ row.min_stock }} {{ row.unit }}</span>
          </template>
        </el-table-column>
        <el-table-column label="庫存狀態" width="200">
          <template #default="{ row }">
            <div class="stock-progress-wrap">
              <el-progress
                :percentage="Math.min(100, Math.round(row.stock / (row.min_stock * 3) * 100))"
                :color="progressColor(row)"
                :stroke-width="8"
                :show-text="false"
              />
              <div class="stock-status-text" :style="{ color: progressColor(row) }">
                {{ stockStatusText(row) }}
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="庫存值" width="140" align="right">
          <template #default="{ row }">
            <span style="font-weight:600; color:#6366f1;">
              NT$ {{ (row.stock * row.costPrice).toLocaleString() }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="supplier" label="供應商" width="130" />
        <el-table-column label="快速調整" width="140" align="center">
          <template #default="{ row }">
            <div style="display:flex; gap:4px; justify-content:center;">
              <el-button size="small" :icon="Plus" circle @click="adjustStock(row, 1)" />
              <el-button size="small" :icon="Minus" circle type="info" @click="adjustStock(row, -1)" />
              <el-button size="small" :icon="Edit" circle type="warning" @click="openAdjust(row)" />
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- Adjust Dialog -->
    <el-dialog v-model="adjustVisible" title="調整庫存" width="400px">
      <div v-if="adjustProduct" class="adjust-content">
        <div class="adjust-product-name">{{ adjustProduct.name }}</div>
        <div class="adjust-current">
          目前庫存：
          <el-tag :type="stockTagType(adjustProduct)" size="large">
            {{ adjustProduct.stock }} {{ adjustProduct.unit }}
          </el-tag>
        </div>
        <el-form-item label="調整後庫存" style="margin-top:20px;">
          <el-input-number v-model="newStock" :min="0" :step="1" style="width:100%;" />
        </el-form-item>
        <el-input v-model="adjustReason" placeholder="調整原因（選填）" style="margin-top:8px;" />
      </div>
      <template #footer>
        <el-button @click="adjustVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmAdjust">確認調整</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Plus, Minus, Edit } from '@element-plus/icons-vue'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const search = ref('')
const filterCategory = ref('')
const activeTab = ref('all')
const adjustVisible = ref(false)
const adjustProduct = ref(null)
const newStock = ref(0)
const adjustReason = ref('')

const categories = computed(() => [...new Set(dataStore.products.map(p => p.category))])

const baseData = computed(() => {
  let data = dataStore.products
  if (search.value) {
    const q = search.value.toLowerCase()
    data = data.filter(p => p.name.toLowerCase().includes(q) || p.code.toLowerCase().includes(q))
  }
  if (filterCategory.value) data = data.filter(p => p.category === filterCategory.value)
  return data
})

const tableData = computed(() => {
  if (activeTab.value === 'low') return baseData.value.filter(p => p.stock <= p.min_stock)
  if (activeTab.value === 'good') return baseData.value.filter(p => p.stock > p.min_stock)
  return baseData.value
})

const catColors = {
  '電腦': '#3b82f6', '手機': '#6366f1', '平板': '#10b981',
  '配件': '#f59e0b', '顯示器': '#ef4444'
}
const catColor = (cat) => catColors[cat] || '#8b5cf6'

const stockTagType = (row) => {
  if (row.stock === 0) return 'danger'
  if (row.stock <= row.min_stock) return 'danger'
  if (row.stock <= row.min_stock * 2) return 'warning'
  return 'success'
}

const progressColor = (row) => {
  if (row.stock <= row.min_stock) return '#ef4444'
  if (row.stock <= row.min_stock * 2) return '#f59e0b'
  return '#10b981'
}

const stockStatusText = (row) => {
  if (row.stock === 0) return '無庫存'
  if (row.stock <= row.min_stock) return '庫存不足'
  if (row.stock <= row.min_stock * 2) return '庫存偏低'
  return '庫存充足'
}

const rowClass = ({ row }) => row.stock <= row.min_stock ? 'low-stock-row' : ''

const adjustStock = async (row, delta) => {
  const newVal = Math.max(0, row.stock + delta)
  await dataStore.updateProduct(row.id, { ...row, stock: newVal })
}

const openAdjust = (row) => {
  adjustProduct.value = row
  newStock.value = row.stock
  adjustReason.value = ''
  adjustVisible.value = true
}

const confirmAdjust = async () => {
  await dataStore.updateProduct(adjustProduct.value.id, { ...adjustProduct.value, stock: newStock.value })
  ElMessage.success(`庫存已調整為 ${newStock.value} ${adjustProduct.value.unit}`)
  adjustVisible.value = false
}
</script>

<style scoped>
.inv-stat {
  background: white;
  border-radius: 12px;
  padding: 16px 20px;
  box-shadow: var(--shadow);
  display: flex;
  align-items: center;
  gap: 14px;
}

.inv-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.inv-label {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
}

.inv-val {
  font-size: 20px;
  font-weight: 700;
  color: #1a1a2e;
  margin-top: 4px;
}

.cat-badge {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 700;
  font-size: 13px;
  flex-shrink: 0;
}

.stock-progress-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stock-progress-wrap .el-progress {
  flex: 1;
}

.stock-status-text {
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  min-width: 48px;
}

.adjust-product-name {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 12px;
}

.adjust-current {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  color: #64748b;
}

:deep(.low-stock-row) {
  background-color: #fff5f5 !important;
}
</style>
