<template>
  <div class="app-layout">
    <!-- Sidebar -->
    <aside class="sidebar" :class="{ collapsed: store.sidebarCollapsed }">
      <div class="sidebar-logo">
        <div class="logo-icon">
          <el-icon size="24" color="#fff"><ShoppingBag /></el-icon>
        </div>
        <transition name="fade">
          <span v-if="!store.sidebarCollapsed" class="logo-text">進銷存系統</span>
        </transition>
      </div>

      <nav class="sidebar-nav">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
        >
          <el-icon size="20"><component :is="item.icon" /></el-icon>
          <transition name="fade">
            <span v-if="!store.sidebarCollapsed" class="nav-label">{{ item.label }}</span>
          </transition>
          <el-badge
            v-if="item.badge && !store.sidebarCollapsed"
            :value="item.badge"
            type="danger"
            class="nav-badge"
          />
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <div class="user-info" v-if="!store.sidebarCollapsed">
          <div class="user-avatar">A</div>
          <div class="user-detail">
            <div class="user-name">管理員</div>
            <div class="user-role">系統管理</div>
          </div>
        </div>
        <div class="user-avatar-small" v-else>A</div>
      </div>
    </aside>

    <!-- Main content -->
    <div class="main-wrapper">
      <!-- Header -->
      <header class="app-header">
        <div class="header-left">
          <el-button
            class="toggle-btn"
            :icon="store.sidebarCollapsed ? 'Expand' : 'Fold'"
            text
            size="large"
            @click="store.toggleSidebar()"
          />
          <div class="breadcrumb">
            <span class="breadcrumb-root">進銷存系統</span>
            <el-icon size="12" color="#94a3b8"><ArrowRight /></el-icon>
            <span class="breadcrumb-current">{{ currentTitle }}</span>
          </div>
        </div>
        <div class="header-right">
          <el-badge :value="dataStore.lowStockProducts.length" :hidden="dataStore.lowStockProducts.length === 0" type="danger">
            <el-button :icon="Bell" circle text size="large" @click="showAlerts = true" />
          </el-badge>
          <div class="header-divider" />
          <el-dropdown>
            <div class="header-user">
              <div class="user-avatar-header">A</div>
              <span>admin</span>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item :icon="User">個人設定</el-dropdown-item>
                <el-dropdown-item :icon="SwitchButton" divided>登出</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <!-- Page content -->
      <main class="app-content">
        <router-view v-slot="{ Component }">
          <transition name="slide" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>

    <!-- Low stock alert dialog -->
    <el-dialog v-model="showAlerts" title="庫存警告" width="500px">
      <div v-if="dataStore.lowStockProducts.length === 0" class="empty-alerts">
        <el-icon size="48" color="#10b981"><CircleCheck /></el-icon>
        <p>目前沒有庫存警告</p>
      </div>
      <el-table v-else :data="dataStore.lowStockProducts" stripe>
        <el-table-column prop="name" label="商品名稱" />
        <el-table-column prop="stock" label="目前庫存" width="90" align="center">
          <template #default="{ row }">
            <el-tag type="danger" size="small">{{ row.stock }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="minStock" label="安全庫存" width="90" align="center" />
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore, useDataStore } from './stores/app'
import { Bell, User, SwitchButton } from '@element-plus/icons-vue'

const store = useAppStore()
const dataStore = useDataStore()
const route = useRoute()
const showAlerts = ref(false)

onMounted(() => dataStore.bootstrap())

const navItems = computed(() => [
  { path: '/dashboard', label: '儀表板', icon: 'Odometer' },
  { path: '/products', label: '商品管理', icon: 'Box' },
  { path: '/purchase', label: '進貨管理', icon: 'ShoppingCart' },
  { path: '/sales', label: '銷售管理', icon: 'Goods' },
  { path: '/inventory', label: '庫存管理', icon: 'DataBoard', badge: dataStore.lowStockProducts.length || null },
  { path: '/suppliers', label: '供應商', icon: 'OfficeBuilding' },
  { path: '/reports', label: '報表分析', icon: 'TrendCharts' },
  { path: '/analytics', label: '數據中心', icon: 'DataAnalysis' },
])

const currentTitle = computed(() => {
  return navItems.value.find(i => i.path === route.path)?.label || ''
})
</script>

<style>
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

.sidebar {
  width: var(--sidebar-width);
  background: var(--sidebar-bg);
  display: flex;
  flex-direction: column;
  transition: width 0.3s ease;
  overflow: hidden;
  flex-shrink: 0;
  position: relative;
  z-index: 100;
}

.sidebar.collapsed {
  width: 68px;
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 16px;
  border-bottom: 1px solid rgba(255,255,255,0.08);
  min-height: 72px;
}

.logo-icon {
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.logo-text {
  color: white;
  font-size: 16px;
  font-weight: 700;
  white-space: nowrap;
  letter-spacing: 0.5px;
}

.sidebar-nav {
  flex: 1;
  padding: 12px 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  color: #94a3b8;
  text-decoration: none;
  transition: all 0.2s ease;
  white-space: nowrap;
  position: relative;
}

.nav-item:hover {
  background: rgba(255,255,255,0.06);
  color: #e2e8f0;
}

.nav-item.active {
  background: linear-gradient(135deg, rgba(59,130,246,0.2), rgba(99,102,241,0.15));
  color: #60a5fa;
  border: 1px solid rgba(59,130,246,0.2);
}

.nav-item.active .el-icon {
  color: #3b82f6;
}

.nav-label {
  font-size: 14px;
  font-weight: 500;
  flex: 1;
}

.nav-badge {
  position: absolute;
  right: 10px;
}

.sidebar-footer {
  padding: 16px;
  border-top: 1px solid rgba(255,255,255,0.08);
  display: flex;
  align-items: center;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-avatar,
.user-avatar-small {
  width: 36px;
  height: 36px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 700;
  font-size: 14px;
  flex-shrink: 0;
}

.user-detail .user-name {
  color: #e2e8f0;
  font-size: 13px;
  font-weight: 600;
}

.user-detail .user-role {
  color: #64748b;
  font-size: 11px;
  margin-top: 1px;
}

.main-wrapper {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.app-header {
  height: var(--header-height);
  background: white;
  border-bottom: 1px solid #f0f2f5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  flex-shrink: 0;
  box-shadow: 0 1px 4px rgba(0,0,0,0.04);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.toggle-btn {
  color: #64748b !important;
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}

.breadcrumb-root {
  color: #94a3b8;
}

.breadcrumb-current {
  color: #1a1a2e;
  font-weight: 600;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-divider {
  width: 1px;
  height: 24px;
  background: #e2e8f0;
  margin: 0 4px;
}

.header-user {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 6px 10px;
  border-radius: 8px;
  color: #475569;
  font-size: 14px;
  transition: background 0.2s;
}

.header-user:hover {
  background: #f8fafc;
}

.user-avatar-header {
  width: 32px;
  height: 32px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 700;
  font-size: 13px;
}

.app-content {
  flex: 1;
  overflow-y: auto;
  background: #f0f2f5;
}

.empty-alerts {
  text-align: center;
  padding: 40px;
  color: #64748b;
}

.empty-alerts p {
  margin-top: 12px;
  font-size: 16px;
}

@media (max-width: 768px) {
  .app-layout {
    display: block;
    height: 100dvh;
    overflow: hidden;
  }

  .sidebar,
  .sidebar.collapsed {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    top: auto;
    width: 100%;
    height: 64px;
    z-index: 1000;
    border-top: 1px solid rgba(255,255,255,0.08);
  }

  .sidebar-logo,
  .sidebar-footer {
    display: none;
  }

  .sidebar-nav {
    height: 64px;
    padding: 6px 8px;
    flex-direction: row;
    align-items: stretch;
    gap: 4px;
    overflow-x: auto;
    overflow-y: hidden;
  }

  .nav-item {
    min-width: 62px;
    flex: 1 0 62px;
    justify-content: center;
    padding: 8px 6px;
    border-radius: 8px;
  }

  .nav-label,
  .nav-badge {
    display: none;
  }

  .main-wrapper {
    height: 100dvh;
    min-width: 0;
  }

  .app-header {
    height: 54px;
    padding: 0 12px;
  }

  .toggle-btn,
  .breadcrumb-root,
  .breadcrumb .el-icon,
  .header-divider,
  .header-user span,
  .header-user .el-icon {
    display: none !important;
  }

  .breadcrumb {
    font-size: 16px;
  }

  .breadcrumb-current {
    font-weight: 700;
  }

  .header-left,
  .header-right {
    min-width: 0;
  }

  .header-user {
    padding: 4px;
  }

  .app-content {
    height: calc(100dvh - 54px);
    padding-bottom: 76px;
  }

  .el-dialog {
    width: calc(100vw - 24px) !important;
    max-width: calc(100vw - 24px);
    margin: 12px auto !important;
  }
}
</style>
