<template>
  <div class="page-container">
    <div class="page-header">
      <div style="display:flex; justify-content:space-between; align-items:flex-end;">
        <div>
          <h1>供應商管理</h1>
          <p>管理所有供應商聯絡資訊與合作條件。</p>
        </div>
        <el-button type="primary" :icon="Plus" @click="openDialog()">新增供應商</el-button>
      </div>
    </div>

    <!-- Filter -->
    <div class="card" style="margin-bottom: 16px; padding: 16px 20px;">
      <el-row :gutter="12">
        <el-col :span="8">
          <el-input v-model="search" placeholder="搜尋供應商名稱或聯絡人..." :prefix-icon="Search" clearable />
        </el-col>
        <el-col :span="4">
          <el-select v-model="filterStatus" placeholder="全部狀態" clearable style="width:100%">
            <el-option label="合作中" value="active" />
            <el-option label="已停止" value="inactive" />
          </el-select>
        </el-col>
        <el-col :span="12" style="text-align:right; line-height:32px;">
          <span style="color:#64748b; font-size:13px;">共 {{ filteredSuppliers.length }} 家供應商</span>
        </el-col>
      </el-row>
    </div>

    <!-- Cards Grid -->
    <el-row :gutter="16">
      <el-col
        v-for="s in filteredSuppliers"
        :key="s.id"
        :span="8"
        style="margin-bottom: 16px;"
      >
        <div class="supplier-card" :class="{ inactive: s.status === 'inactive' }">
          <div class="supplier-card-header">
            <div class="supplier-avatar">{{ s.name[0] }}</div>
            <div class="supplier-meta">
              <div class="supplier-name">{{ s.name }}</div>
              <div class="supplier-code">{{ s.code }}</div>
            </div>
            <el-tag :type="s.status === 'active' ? 'success' : 'info'" size="small">
              {{ s.status === 'active' ? '合作中' : '已停止' }}
            </el-tag>
          </div>

          <div class="supplier-info">
            <div class="info-row">
              <el-icon color="#94a3b8"><User /></el-icon>
              <span>{{ s.contact }}</span>
            </div>
            <div class="info-row">
              <el-icon color="#94a3b8"><Phone /></el-icon>
              <span>{{ s.phone }}</span>
            </div>
            <div class="info-row">
              <el-icon color="#94a3b8"><Message /></el-icon>
              <span class="email-text">{{ s.email }}</span>
            </div>
            <div class="info-row">
              <el-icon color="#94a3b8"><Location /></el-icon>
              <span>{{ s.address }}</span>
            </div>
            <div class="info-row">
              <el-icon color="#94a3b8"><Calendar /></el-icon>
              <span>{{ s.paymentTerms }}</span>
            </div>
          </div>

          <div class="supplier-footer">
            <span class="since-date">合作自 {{ s.createdAt }}</span>
            <div class="supplier-actions">
              <el-button size="small" :icon="Edit" text @click="openDialog(s)">編輯</el-button>
              <el-button size="small" :icon="Delete" text type="danger" @click="handleDelete(s)">刪除</el-button>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-empty v-if="filteredSuppliers.length === 0" description="找不到供應商" style="padding: 60px 0;" />

    <!-- Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingSupplier ? '編輯供應商' : '新增供應商'"
      width="540px"
      destroy-on-close
    >
      <el-form :model="form" :rules="rules" ref="formRef" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="10">
            <el-form-item label="供應商代碼" prop="code">
              <el-input v-model="form.code" placeholder="S001" />
            </el-form-item>
          </el-col>
          <el-col :span="14">
            <el-form-item label="供應商名稱" prop="name">
              <el-input v-model="form.name" placeholder="輸入供應商名稱" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="聯絡人" prop="contact">
              <el-input v-model="form.contact" placeholder="聯絡人姓名" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="電話" prop="phone">
              <el-input v-model="form.phone" placeholder="02-XXXX-XXXX" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="Email" prop="email">
          <el-input v-model="form.email" placeholder="example@supplier.tw" />
        </el-form-item>
        <el-form-item label="地址">
          <el-input v-model="form.address" placeholder="公司地址" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="14">
            <el-form-item label="付款條件">
              <el-select v-model="form.paymentTerms" style="width:100%">
                <el-option label="月結30天" value="月結30天" />
                <el-option label="月結45天" value="月結45天" />
                <el-option label="月結60天" value="月結60天" />
                <el-option label="現金" value="現金" />
                <el-option label="預付" value="預付" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="10">
            <el-form-item label="狀態">
              <el-switch v-model="form.status" active-value="active" inactive-value="inactive"
                active-text="合作中" inactive-text="停止" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="saving">
          {{ editingSupplier ? '儲存變更' : '新增供應商' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Edit, Delete, User, Phone, Message, Location, Calendar } from '@element-plus/icons-vue'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const search = ref('')
const filterStatus = ref('')
const dialogVisible = ref(false)
const editingSupplier = ref(null)
const saving = ref(false)
const formRef = ref(null)

const defaultForm = () => ({
  code: '', name: '', contact: '', phone: '',
  email: '', address: '', paymentTerms: '月結30天', status: 'active'
})

const form = ref(defaultForm())

const rules = {
  code: [{ required: true, message: '請輸入代碼' }],
  name: [{ required: true, message: '請輸入名稱' }],
  contact: [{ required: true, message: '請輸入聯絡人' }],
  phone: [{ required: true, message: '請輸入電話' }],
}

const filteredSuppliers = computed(() => {
  let data = dataStore.suppliers
  if (search.value) {
    const q = search.value.toLowerCase()
    data = data.filter(s => s.name.toLowerCase().includes(q) || s.contact.toLowerCase().includes(q))
  }
  if (filterStatus.value) data = data.filter(s => s.status === filterStatus.value)
  return data
})

const openDialog = (supplier = null) => {
  editingSupplier.value = supplier
  form.value = supplier ? { ...supplier } : defaultForm()
  dialogVisible.value = true
}

const handleSubmit = async () => {
  await formRef.value.validate()
  saving.value = true
  try {
    if (editingSupplier.value) {
      await dataStore.updateSupplier(editingSupplier.value.id, form.value)
      ElMessage.success('供應商已更新')
    } else {
      await dataStore.addSupplier(form.value)
      ElMessage.success('供應商已新增')
    }
    dialogVisible.value = false
  } finally {
    saving.value = false
  }
}

const handleDelete = (s) => {
  ElMessageBox.confirm(`確定要刪除「${s.name}」嗎？`, '確認刪除', {
    confirmButtonText: '刪除',
    cancelButtonText: '取消',
    type: 'warning',
    confirmButtonClass: 'el-button--danger'
  }).then(async () => {
    await dataStore.deleteSupplier(s.id)
    ElMessage.success('已刪除')
  }).catch(() => {})
}
</script>

<style scoped>
.supplier-card {
  background: white;
  border-radius: 14px;
  padding: 20px;
  box-shadow: var(--shadow);
  transition: transform 0.2s, box-shadow 0.2s;
  height: 100%;
}

.supplier-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.08);
}

.supplier-card.inactive {
  opacity: 0.65;
}

.supplier-card-header {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 16px;
}

.supplier-avatar {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-size: 18px;
  font-weight: 700;
  flex-shrink: 0;
}

.supplier-meta {
  flex: 1;
}

.supplier-name {
  font-size: 15px;
  font-weight: 600;
  color: #1a1a2e;
}

.supplier-code {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}

.supplier-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 16px;
}

.info-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #475569;
}

.email-text {
  color: #3b82f6;
  font-size: 12px;
}

.supplier-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 12px;
  border-top: 1px solid #f0f2f5;
}

.since-date {
  font-size: 11px;
  color: #94a3b8;
}
</style>
