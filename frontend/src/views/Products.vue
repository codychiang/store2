<template>
  <div class="page-container">
    <div class="page-header">
      <div style="display:flex; justify-content:space-between; align-items:flex-end;">
        <div>
          <h1>商品管理</h1>
          <p>管理所有商品資料，包含定價與庫存設定。</p>
        </div>
        <el-button type="primary" :icon="Plus" @click="openDialog()">新增商品</el-button>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="card" style="margin-bottom: 16px; padding: 16px 20px;">
      <el-row :gutter="12" align="middle">
        <el-col :span="8">
          <el-input v-model="search" placeholder="搜尋商品名稱或代碼..." :prefix-icon="Search" clearable />
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterCategory" placeholder="全部分類" clearable style="width:100%">
            <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterStatus" placeholder="全部狀態" clearable style="width:100%">
            <el-option label="上架中" value="active" />
            <el-option label="已下架" value="inactive" />
          </el-select>
        </el-col>
        <el-col :span="8" style="text-align:right;">
          <span style="color:#64748b; font-size:13px;">共 {{ filtered.length }} 項商品</span>
        </el-col>
      </el-row>
    </div>

    <!-- Table -->
    <div class="card">
      <el-table :data="pagedData" stripe :row-class-name="rowClass" style="width:100%">
        <el-table-column prop="code" label="商品代碼" width="100" />
        <el-table-column prop="name" label="商品名稱" min-width="200">
          <template #default="{ row }">
            <div class="product-name-cell">
              <div class="product-avatar" :style="{ background: categoryColor(row.category) }">
                {{ row.category[0] }}
              </div>
              <div>
                <div class="pname">{{ row.name }}</div>
                <div class="pcategory">{{ row.category }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="unit" label="單位" width="70" align="center" />
        <el-table-column label="進貨價" width="120" align="right">
          <template #default="{ row }">
            <span class="price cost">NT$ {{ row.costPrice.toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="售價" width="120" align="right">
          <template #default="{ row }">
            <span class="price sell">NT$ {{ row.sellPrice.toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="毛利" width="80" align="center">
          <template #default="{ row }">
            <span class="margin">{{ Math.round((row.sellPrice - row.costPrice) / row.sellPrice * 100) }}%</span>
          </template>
        </el-table-column>
        <el-table-column label="庫存" width="110" align="center">
          <template #default="{ row }">
            <div class="stock-cell">
              <el-tag
                :type="row.stock <= row.minStock ? 'danger' : row.stock <= row.minStock * 2 ? 'warning' : 'success'"
                size="small"
              >
                {{ row.stock }} {{ row.unit }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="supplier" label="供應商" width="130" />
        <el-table-column label="狀態" width="90" align="center">
          <template #default="{ row }">
            <el-switch v-model="row.status" active-value="active" inactive-value="inactive"
              @change="toggleStatus(row)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-button-group>
              <el-button size="small" :icon="Edit" @click="openDialog(row)" />
              <el-button size="small" :icon="Delete" type="danger" @click="handleDelete(row)" />
            </el-button-group>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="filtered.length"
          layout="total, sizes, prev, pager, next"
          :page-sizes="[10, 20, 50]"
          background
        />
      </div>
    </div>

    <!-- Product Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingProduct ? '編輯商品' : '新增商品'"
      width="560px"
      destroy-on-close
    >
      <el-form :model="form" :rules="rules" ref="formRef" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="商品代碼" prop="code">
              <el-input v-model="form.code" placeholder="P001" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="分類" prop="category">
              <el-select v-model="form.category" placeholder="選擇分類" allow-create filterable style="width:100%">
                <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="商品名稱" prop="name">
          <el-input v-model="form.name" placeholder="輸入商品名稱" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="單位" prop="unit">
              <el-select v-model="form.unit" style="width:100%">
                <el-option v-for="u in ['台', '支', '個', '組', '套', '件', '盒']" :key="u" :label="u" :value="u" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="進貨價" prop="costPrice">
              <el-input-number v-model="form.costPrice" :min="0" :step="100" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="售價" prop="sellPrice">
              <el-input-number v-model="form.sellPrice" :min="0" :step="100" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="目前庫存" prop="stock">
              <el-input-number v-model="form.stock" :min="0" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="安全庫存" prop="minStock">
              <el-input-number v-model="form.minStock" :min="0" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="狀態">
              <el-switch v-model="form.status" active-value="active" inactive-value="inactive"
                active-text="上架" inactive-text="下架" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="供應商" prop="supplier">
          <el-select v-model="form.supplier" placeholder="選擇供應商" style="width:100%">
            <el-option v-for="s in dataStore.suppliers" :key="s.id" :label="s.name" :value="s.name" />
          </el-select>
        </el-form-item>
      </el-form>

      <div v-if="form.costPrice && form.sellPrice" class="margin-preview">
        <el-icon color="#10b981"><InfoFilled /></el-icon>
        毛利率：<strong>{{ Math.round((form.sellPrice - form.costPrice) / form.sellPrice * 100) }}%</strong>
        ，每件獲利 NT$ {{ (form.sellPrice - form.costPrice).toLocaleString() }}
      </div>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="saving">
          {{ editingProduct ? '儲存變更' : '新增商品' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Edit, Delete } from '@element-plus/icons-vue'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()

const search = ref('')
const filterCategory = ref('')
const filterStatus = ref('')
const page = ref(1)
const pageSize = ref(10)
const dialogVisible = ref(false)
const editingProduct = ref(null)
const saving = ref(false)
const formRef = ref(null)

const defaultForm = () => ({
  code: '', name: '', category: '', unit: '台',
  costPrice: 0, sellPrice: 0, stock: 0, minStock: 5,
  supplier: '', status: 'active'
})

const form = ref(defaultForm())

const rules = {
  code: [{ required: true, message: '請輸入商品代碼' }],
  name: [{ required: true, message: '請輸入商品名稱' }],
  category: [{ required: true, message: '請選擇分類' }],
  costPrice: [{ required: true, message: '請輸入進貨價' }],
  sellPrice: [{ required: true, message: '請輸入售價' }],
}

const categories = computed(() => [...new Set(dataStore.products.map(p => p.category))])

const filtered = computed(() => {
  let data = dataStore.products
  if (search.value) {
    const q = search.value.toLowerCase()
    data = data.filter(p => p.name.toLowerCase().includes(q) || p.code.toLowerCase().includes(q))
  }
  if (filterCategory.value) data = data.filter(p => p.category === filterCategory.value)
  if (filterStatus.value) data = data.filter(p => p.status === filterStatus.value)
  return data
})

const pagedData = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filtered.value.slice(start, start + pageSize.value)
})

const categoryColors = {
  '電腦': '#3b82f6', '手機': '#6366f1', '平板': '#10b981',
  '配件': '#f59e0b', '顯示器': '#ef4444'
}
const categoryColor = (cat) => categoryColors[cat] || '#8b5cf6'

const rowClass = ({ row }) => row.stock <= row.minStock ? 'low-stock-row' : ''

const openDialog = (product = null) => {
  editingProduct.value = product
  form.value = product ? { ...product } : defaultForm()
  dialogVisible.value = true
}

const handleSubmit = async () => {
  await formRef.value.validate()
  saving.value = true
  try {
    if (editingProduct.value) {
      await dataStore.updateProduct(editingProduct.value.id, form.value)
      ElMessage.success('商品已更新')
    } else {
      await dataStore.addProduct(form.value)
      ElMessage.success('商品已新增')
    }
    dialogVisible.value = false
  } finally {
    saving.value = false
  }
}

const handleDelete = (row) => {
  ElMessageBox.confirm(`確定要刪除「${row.name}」嗎？`, '確認刪除', {
    confirmButtonText: '刪除',
    cancelButtonText: '取消',
    type: 'warning',
    confirmButtonClass: 'el-button--danger'
  }).then(async () => {
    await dataStore.deleteProduct(row.id)
    ElMessage.success('已刪除')
  }).catch(() => {})
}

const toggleStatus = async (row) => {
  await dataStore.updateProduct(row.id, { ...row, status: row.status })
}
</script>

<style scoped>
.product-name-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.product-avatar {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 700;
  font-size: 14px;
  flex-shrink: 0;
}

.pname {
  font-weight: 500;
  font-size: 13px;
  color: #1a1a2e;
}

.pcategory {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}

.price {
  font-weight: 600;
  font-size: 13px;
}

.price.cost { color: #6366f1; }
.price.sell { color: #3b82f6; }

.margin {
  font-weight: 600;
  color: #10b981;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.margin-preview {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  color: #064e3b;
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

:deep(.low-stock-row) {
  background-color: #fff5f5 !important;
}
</style>
