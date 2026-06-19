<template>
  <div class="page-container">
    <div class="page-header">
      <h1>儀表板</h1>
      <p>歡迎回來，管理員！以下是今日業務概況。</p>
    </div>

    <!-- Stat Cards -->
    <el-row :gutter="20" class="stats-row">
      <el-col :span="6" v-for="stat in stats" :key="stat.label">
        <div class="stat-card">
          <div class="stat-icon" :style="{ background: stat.bg }">
            <el-icon size="26" :color="stat.color"><component :is="stat.icon" /></el-icon>
          </div>
          <div class="stat-info">
            <div class="label">{{ stat.label }}</div>
            <div class="value">{{ stat.value }}</div>
            <div class="trend" :class="stat.trend > 0 ? 'trend-up' : 'trend-down'">
              <el-icon size="12"><component :is="stat.trend > 0 ? 'CaretTop' : 'CaretBottom'" /></el-icon>
              {{ Math.abs(stat.trend) }}% 較上月
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- Charts Row -->
    <el-row :gutter="20" style="margin-top: 20px;">
      <el-col :span="16">
        <div class="card">
          <div class="chart-header">
            <div>
              <div class="chart-title">銷售 / 進貨趨勢</div>
              <div class="chart-sub">近 6 個月</div>
            </div>
            <el-radio-group v-model="chartType" size="small">
              <el-radio-button value="line">折線</el-radio-button>
              <el-radio-button value="bar">柱狀</el-radio-button>
            </el-radio-group>
          </div>
          <div ref="trendChartEl" style="height: 280px;" />
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card">
          <div class="chart-header">
            <div>
              <div class="chart-title">商品分類佔比</div>
              <div class="chart-sub">依庫存數量</div>
            </div>
          </div>
          <div ref="pieChartEl" style="height: 280px;" />
        </div>
      </el-col>
    </el-row>

    <!-- Bottom Row -->
    <el-row :gutter="20" style="margin-top: 20px;">
      <!-- Recent Sales -->
      <el-col :span="14">
        <div class="card">
          <div class="chart-header">
            <div class="chart-title">最近銷售訂單</div>
            <router-link to="/sales">
              <el-button size="small" text type="primary">查看全部</el-button>
            </router-link>
          </div>
          <el-table :data="recentSales" style="margin-top: 12px;" :show-header="true">
            <el-table-column prop="orderNo" label="訂單號" width="130" />
            <el-table-column prop="customer" label="客戶" />
            <el-table-column prop="date" label="日期" width="100" />
            <el-table-column label="金額" align="right" width="120">
              <template #default="{ row }">
                <span class="amount">NT$ {{ row.total.toLocaleString() }}</span>
              </template>
            </el-table-column>
            <el-table-column label="狀態" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="statusType(row.status)" size="small">
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>

      <!-- Low Stock Alert -->
      <el-col :span="10">
        <div class="card">
          <div class="chart-header">
            <div class="chart-title">庫存警告</div>
            <el-tag type="danger" size="small" v-if="dataStore.lowStockProducts.length > 0">
              {{ dataStore.lowStockProducts.length }} 項
            </el-tag>
            <el-tag type="success" size="small" v-else>正常</el-tag>
          </div>
          <div v-if="dataStore.lowStockProducts.length === 0" class="no-alerts">
            <el-icon size="40" color="#10b981"><CircleCheck /></el-icon>
            <p>所有商品庫存充足</p>
          </div>
          <div v-else class="alert-list">
            <div
              v-for="p in dataStore.lowStockProducts"
              :key="p.id"
              class="alert-item"
            >
              <div class="alert-info">
                <div class="alert-name">{{ p.name }}</div>
                <div class="alert-code">{{ p.code }}</div>
              </div>
              <div class="alert-stock">
                <div class="stock-current">{{ p.stock }}</div>
                <div class="stock-min">/ {{ p.min_stock }}</div>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useDataStore } from '../stores/app'
import * as echarts from 'echarts'

const dataStore = useDataStore()
const trendChartEl = ref(null)
const pieChartEl = ref(null)
const chartType = ref('line')
let trendChart = null
let pieChart = null

const stats = computed(() => {
  const ds = dataStore.dashboardStats
  const monthlySales = Number(ds?.monthly_sales) || 0
  const monthlyPurchases = Number(ds?.monthly_purchases) || 0
  const inventoryVal = Number(ds?.inventory_value) || dataStore.totalInventoryValue || 0
  return [
    {
      label: '本月銷售額',
      value: `NT$ ${monthlySales.toLocaleString()}`,
      trend: 22,
      icon: 'TrendCharts',
      bg: 'rgba(59,130,246,0.1)',
      color: '#3b82f6'
    },
    {
      label: '本月進貨額',
      value: `NT$ ${monthlyPurchases.toLocaleString()}`,
      trend: -8,
      icon: 'ShoppingCart',
      bg: 'rgba(99,102,241,0.1)',
      color: '#6366f1'
    },
    {
      label: '商品總數',
      value: ds ? ds.total_products : dataStore.products.length,
      trend: 5,
      icon: 'Box',
      bg: 'rgba(16,185,129,0.1)',
      color: '#10b981'
    },
    {
      label: '庫存總值',
      value: `NT$ ${Math.round(inventoryVal / 10000)}萬`,
      trend: 3,
      icon: 'Coin',
      bg: 'rgba(245,158,11,0.1)',
      color: '#f59e0b'
    }
  ]
})

const recentSales = computed(() =>
  [...dataStore.sales].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 5)
)

const statusType = (s) => ({ completed: 'success', pending: 'warning', cancelled: 'danger' }[s] || 'info')
const statusLabel = (s) => ({ completed: '完成', pending: '待處理', cancelled: '取消' }[s] || s)

const initTrendChart = () => {
  if (!trendChartEl.value) return
  trendChart = echarts.init(trendChartEl.value)
  updateTrendChart()
}

const updateTrendChart = () => {
  if (!trendChart) return
  const { months, sales, purchases } = dataStore.monthlySales
  const type = chartType.value

  trendChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        let s = `<b>${params[0].name}</b><br/>`
        params.forEach(p => {
          s += `${p.marker} ${p.seriesName}: NT$ ${Number(p.value).toLocaleString()}<br/>`
        })
        return s
      }
    },
    legend: { data: ['銷售', '進貨'], bottom: 0 },
    grid: { top: 20, bottom: 40, left: 60, right: 20 },
    xAxis: { type: 'category', data: months, axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', axisLabel: { color: '#64748b', formatter: v => `${v / 10000}萬` }, splitLine: { lineStyle: { color: '#f0f2f5' } } },
    series: [
      {
        name: '銷售',
        type,
        data: sales,
        smooth: true,
        lineStyle: { color: '#3b82f6', width: 3 },
        itemStyle: { color: '#3b82f6' },
        areaStyle: type === 'line' ? { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(59,130,246,0.3)' }, { offset: 1, color: 'rgba(59,130,246,0)' }] } } : undefined
      },
      {
        name: '進貨',
        type,
        data: purchases,
        smooth: true,
        lineStyle: { color: '#6366f1', width: 3 },
        itemStyle: { color: '#6366f1' },
        areaStyle: type === 'line' ? { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(99,102,241,0.3)' }, { offset: 1, color: 'rgba(99,102,241,0)' }] } } : undefined
      }
    ]
  })
}

const initPieChart = () => {
  if (!pieChartEl.value) return
  pieChart = echarts.init(pieChartEl.value)
  const categories = {}
  dataStore.products.forEach(p => {
    categories[p.category] = (categories[p.category] || 0) + p.stock
  })
  pieChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} 件 ({d}%)' },
    legend: { bottom: 0, textStyle: { color: '#64748b' } },
    color: ['#3b82f6', '#6366f1', '#10b981', '#f59e0b', '#ef4444', '#ec4899'],
    series: [{
      name: '庫存分類',
      type: 'pie',
      radius: ['42%', '70%'],
      center: ['50%', '45%'],
      avoidLabelOverlap: false,
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' } },
      data: Object.entries(categories).map(([name, value]) => ({ name, value }))
    }]
  })
}

const resizeCharts = () => {
  trendChart?.resize()
  pieChart?.resize()
}

onMounted(async () => {
  await nextTick()
  initTrendChart()
  initPieChart()
  window.addEventListener('resize', resizeCharts)
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCharts)
})

watch(chartType, updateTrendChart)

// Re-render charts when API data loads
watch(() => dataStore.dashboardStats, async () => {
  await nextTick()
  updateTrendChart()
})

watch(() => dataStore.products, async () => {
  await nextTick()
  if (pieChart) {
    const categories = {}
    dataStore.products.forEach(p => {
      categories[p.category] = (categories[p.category] || 0) + p.stock
    })
    pieChart.setOption({
      series: [{ data: Object.entries(categories).map(([name, value]) => ({ name, value })) }]
    })
  }
}, { deep: true })
</script>

<style scoped>
.stats-row .el-col {
  margin-bottom: 0;
}

.chart-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 8px;
}

.chart-title {
  font-size: 15px;
  font-weight: 600;
  color: #1a1a2e;
}

.chart-sub {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 2px;
}

.amount {
  font-weight: 600;
  color: #3b82f6;
}

.no-alerts {
  text-align: center;
  padding: 40px 20px;
  color: #64748b;
}

.no-alerts p {
  margin-top: 12px;
  font-size: 14px;
}

.alert-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.alert-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #fff5f5;
  border-radius: 8px;
  border-left: 3px solid #ef4444;
}

.alert-name {
  font-size: 13px;
  font-weight: 500;
  color: #1a1a2e;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 160px;
}

.alert-code {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}

.alert-stock {
  display: flex;
  align-items: baseline;
  gap: 2px;
}

.stock-current {
  font-size: 20px;
  font-weight: 700;
  color: #ef4444;
}

.stock-min {
  font-size: 12px;
  color: #94a3b8;
}
</style>
