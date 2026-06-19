<template>
  <div class="page-container">
    <div class="page-header">
      <div style="display:flex; justify-content:space-between; align-items:flex-end;">
        <div>
          <h1>報表分析</h1>
          <p>深入了解銷售趨勢、進貨成本與庫存狀況。</p>
        </div>
        <div style="display:flex; gap:8px;">
          <el-button :icon="Download" @click="exportReport">匯出報表</el-button>
          <el-select v-model="period" style="width:120px;">
            <el-option label="近6個月" value="6m" />
            <el-option label="近3個月" value="3m" />
            <el-option label="本月" value="1m" />
          </el-select>
        </div>
      </div>
    </div>

    <!-- KPI Row -->
    <el-row :gutter="16" style="margin-bottom: 20px;">
      <el-col :span="6" v-for="kpi in kpis" :key="kpi.label">
        <div class="kpi-card">
          <div class="kpi-top">
            <div class="kpi-label">{{ kpi.label }}</div>
            <div class="kpi-icon" :style="{ background: kpi.bg }">
              <el-icon size="18" :color="kpi.color"><component :is="kpi.icon" /></el-icon>
            </div>
          </div>
          <div class="kpi-value">{{ kpi.value }}</div>
          <div class="kpi-change" :class="kpi.change > 0 ? 'up' : 'down'">
            <el-icon size="12"><component :is="kpi.change > 0 ? 'CaretTop' : 'CaretBottom'" /></el-icon>
            {{ Math.abs(kpi.change) }}% vs 上期
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- Charts Row 1 -->
    <el-row :gutter="20" style="margin-bottom: 20px;">
      <el-col :span="16">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">銷售 & 進貨月度比較</div>
            <el-radio-group v-model="chartMode" size="small">
              <el-radio-button value="amount">金額</el-radio-button>
              <el-radio-button value="profit">毛利</el-radio-button>
            </el-radio-group>
          </div>
          <div ref="barChartEl" style="height:280px;" />
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">付款方式分析</div>
          </div>
          <div ref="paymentChartEl" style="height:280px;" />
        </div>
      </el-col>
    </el-row>

    <!-- Charts Row 2 -->
    <el-row :gutter="20" style="margin-bottom: 20px;">
      <el-col :span="12">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">熱銷商品 TOP 5</div>
          </div>
          <div ref="topProductsEl" style="height:260px;" />
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">庫存值分類佔比</div>
          </div>
          <div ref="invValueEl" style="height:260px;" />
        </div>
      </el-col>
    </el-row>

    <!-- Charts Row 3 -->
    <el-row :gutter="20" style="margin-bottom: 20px;">
      <el-col :span="8">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">毛利趨勢</div>
          </div>
          <div ref="profitTrendEl" style="height:240px;" />
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">訂單狀態分布</div>
          </div>
          <div ref="statusChartEl" style="height:240px;" />
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card">
          <div class="chart-title-row">
            <div class="chart-title">庫存風險 TOP</div>
          </div>
          <div ref="stockRiskEl" style="height:240px;" />
        </div>
      </el-col>
    </el-row>

    <!-- Sales Table -->
    <div class="card">
      <div class="chart-title-row" style="margin-bottom:16px;">
        <div class="chart-title">銷售明細</div>
        <el-input v-model="tableSearch" placeholder="搜尋..." :prefix-icon="Search" clearable style="width:200px;" />
      </div>
      <el-table :data="filteredSalesTable" stripe max-height="320">
        <el-table-column label="訂單號" width="130">
          <template #default="{ row }">{{ orderNo(row) }}</template>
        </el-table-column>
        <el-table-column prop="customer" label="客戶" width="160" />
        <el-table-column prop="date" label="日期" width="110" />
        <el-table-column label="商品" min-width="200">
          <template #default="{ row }">
            <span style="font-size:12px; color:#64748b;">
              {{ row.items.map(i => i.product).join(', ') }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="金額" align="right" width="130">
          <template #default="{ row }">
            <span style="font-weight:600; color:#3b82f6;">NT$ {{ row.total.toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="狀態" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="sType(row.status)" size="small">{{ sLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Search } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const period = ref('6m')
const chartMode = ref('amount')
const tableSearch = ref('')
let barChart = null, paymentChart = null, topChart = null, invChart = null
let profitTrendChart = null, statusChart = null, stockRiskChart = null

const barChartEl = ref(null)
const paymentChartEl = ref(null)
const topProductsEl = ref(null)
const invValueEl = ref(null)
const profitTrendEl = ref(null)
const statusChartEl = ref(null)
const stockRiskEl = ref(null)

const n = (value) => Number(value) || 0
const money = (value) => `NT$ ${Math.round(n(value)).toLocaleString()}`
const orderNo = (row) => row.orderNo || row.order_no || '-'
const productCost = (p) => n(p.costPrice ?? p.cost_price)
const productMinStock = (p) => n(p.minStock ?? p.min_stock)
const months = computed(() => dataStore.monthlySales.months || [])
const sales = computed(() => dataStore.monthlySales.sales || [])
const purchases = computed(() => dataStore.monthlySales.purchases || [])
const profits = computed(() => sales.value.map((s, i) => Math.max(0, n(s) - n(purchases.value[i]))))
const grossMarginRate = computed(() => {
  const totalSales = sales.value.reduce((a, b) => a + n(b), 0)
  const totalProfit = profits.value.reduce((a, b) => a + n(b), 0)
  return totalSales ? Math.round(totalProfit / totalSales * 100) : 0
})

const kpis = computed(() => [
  { label: '總銷售額', value: money(sales.value.reduce((a, b) => a + n(b), 0)), change: 22, icon: 'TrendCharts', bg: 'rgba(59,130,246,0.1)', color: '#3b82f6' },
  { label: '總進貨成本', value: money(purchases.value.reduce((a, b) => a + n(b), 0)), change: -8, icon: 'ShoppingCart', bg: 'rgba(99,102,241,0.1)', color: '#6366f1' },
  { label: '累計毛利', value: money(profits.value.reduce((a, b) => a + n(b), 0)), change: 15, icon: 'Coin', bg: 'rgba(16,185,129,0.1)', color: '#10b981' },
  { label: '毛利率', value: `${grossMarginRate.value}%`, change: 3, icon: 'DataAnalysis', bg: 'rgba(245,158,11,0.1)', color: '#f59e0b' },
])

const filteredSalesTable = computed(() => {
  if (!tableSearch.value) return dataStore.sales
  const q = tableSearch.value.toLowerCase()
  return dataStore.sales.filter(s => orderNo(s).toLowerCase().includes(q) || (s.customer || '').toLowerCase().includes(q))
})

const sType = (s) => ({ completed: 'success', pending: 'warning', cancelled: 'danger' }[s] || 'info')
const sLabel = (s) => ({ completed: '完成', pending: '待處理', cancelled: '取消' }[s] || s)

const initBarChart = () => {
  if (!barChartEl.value) return
  barChart = echarts.init(barChartEl.value)
  updateBarChart()
}

const updateBarChart = () => {
  if (!barChart) return
  const seriesData = chartMode.value === 'amount'
    ? [
        { name: '銷售', data: sales.value, color: '#3b82f6' },
        { name: '進貨', data: purchases.value, color: '#6366f1' }
      ]
    : [{ name: '毛利', data: profits.value, color: '#10b981' }]

  barChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p) => {
        let s = `<b>${p[0].name}</b><br/>`
        p.forEach(item => { s += `${item.marker} ${item.seriesName}: NT$ ${Number(item.value).toLocaleString()}<br/>` })
        return s
      }
    },
    legend: { data: seriesData.map(s => s.name), bottom: 0 },
    grid: { top: 20, bottom: 40, left: 70, right: 20 },
    xAxis: { type: 'category', data: months.value, axisLabel: { color: '#64748b' }, axisLine: { lineStyle: { color: '#e2e8f0' } } },
    yAxis: { type: 'value', axisLabel: { color: '#64748b', formatter: v => `${v / 10000}萬` }, splitLine: { lineStyle: { color: '#f0f2f5' } } },
    series: seriesData.map(s => ({
      name: s.name, type: 'bar', data: s.data,
      itemStyle: { color: s.color, borderRadius: [4, 4, 0, 0] },
      barMaxWidth: 40
    }))
  }, true)
}

const initPaymentChart = () => {
  if (!paymentChartEl.value) return
  paymentChart = echarts.init(paymentChartEl.value)
  const payment = { cash: 0, transfer: 0, credit: 0 }
  dataStore.sales.filter(s => s.status === 'completed').forEach(s => {
    payment[s.payment] = (payment[s.payment] || 0) + s.total
  })
  paymentChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: NT$ {c} ({d}%)' },
    legend: { bottom: 0, textStyle: { color: '#64748b' } },
    color: ['#10b981', '#3b82f6', '#f59e0b'],
    series: [{
      type: 'pie', radius: ['40%', '68%'], center: ['50%', '44%'],
      label: { show: false },
      emphasis: { label: { show: true, fontWeight: 'bold' } },
      data: [
        { name: '現金', value: payment.cash },
        { name: '轉帳', value: payment.transfer },
        { name: '信用卡', value: payment.credit },
      ]
    }]
  })
}

const initTopProductsChart = () => {
  if (!topProductsEl.value) return
  topChart = echarts.init(topProductsEl.value)
  const productSales = {}
  dataStore.sales.filter(s => s.status === 'completed').forEach(s => {
    s.items.forEach(item => {
      const name = item.product || item.product_name || '未命名商品'
      productSales[name] = (productSales[name] || 0) + n(item.qty) * n(item.price)
    })
  })
  const top5 = Object.entries(productSales).sort((a, b) => b[1] - a[1]).slice(0, 5)
  topChart.setOption({
    tooltip: { trigger: 'axis', formatter: (p) => `${p[0].name}<br/>NT$ ${Number(p[0].value).toLocaleString()}` },
    grid: { top: 10, bottom: 30, left: 140, right: 20 },
    xAxis: { type: 'value', axisLabel: { color: '#64748b', formatter: v => `${v / 10000}萬` }, splitLine: { lineStyle: { color: '#f0f2f5' } } },
    yAxis: { type: 'category', data: top5.map(([n]) => n.length > 10 ? n.slice(0, 10) + '…' : n), axisLabel: { color: '#64748b', fontSize: 12 } },
    series: [{
      type: 'bar', data: top5.map(([, v]) => v),
      itemStyle: { color: { type: 'linear', x: 1, y: 0, x2: 0, y2: 0, colorStops: [{ offset: 0, color: '#3b82f6' }, { offset: 1, color: '#6366f1' }] }, borderRadius: [0, 4, 4, 0] },
      barMaxWidth: 28
    }]
  })
}

const initInvValueChart = () => {
  if (!invValueEl.value) return
  invChart = echarts.init(invValueEl.value)
  const catValue = {}
  dataStore.products.forEach(p => {
    catValue[p.category] = (catValue[p.category] || 0) + n(p.stock) * productCost(p)
  })
  invChart.setOption({
    tooltip: { trigger: 'item', formatter: (p) => `${p.name}<br/>NT$ ${Number(p.value).toLocaleString()} (${p.percent}%)` },
    legend: { bottom: 0, textStyle: { color: '#64748b' } },
    color: ['#3b82f6', '#6366f1', '#10b981', '#f59e0b', '#ef4444', '#ec4899'],
    series: [{
      type: 'pie', radius: ['35%', '65%'], center: ['50%', '44%'],
      label: { show: false },
      emphasis: { label: { show: true, fontWeight: 'bold' } },
      data: Object.entries(catValue).map(([name, value]) => ({ name, value }))
    }]
  })
}

const initProfitTrendChart = () => {
  if (!profitTrendEl.value) return
  profitTrendChart = echarts.init(profitTrendEl.value)
  profitTrendChart.setOption({
    tooltip: { trigger: 'axis', valueFormatter: v => money(v) },
    grid: { top: 20, bottom: 32, left: 58, right: 16 },
    xAxis: { type: 'category', data: months.value, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', axisLabel: { color: '#64748b', formatter: v => `${v / 10000}萬` } },
    series: [{ type: 'line', smooth: true, data: profits.value, areaStyle: { opacity: 0.18 }, itemStyle: { color: '#10b981' } }]
  })
}

const initStatusChart = () => {
  if (!statusChartEl.value) return
  statusChart = echarts.init(statusChartEl.value)
  const counts = { completed: 0, pending: 0, cancelled: 0 }
  dataStore.sales.forEach(s => { counts[s.status] = (counts[s.status] || 0) + 1 })
  statusChart.setOption({
    tooltip: { trigger: 'item' },
    legend: { bottom: 0 },
    color: ['#10b981', '#f59e0b', '#ef4444'],
    series: [{
      type: 'pie',
      radius: ['42%', '68%'],
      center: ['50%', '43%'],
      label: { show: false },
      data: Object.entries(counts).map(([status, value]) => ({ name: sLabel(status), value }))
    }]
  })
}

const initStockRiskChart = () => {
  if (!stockRiskEl.value) return
  stockRiskChart = echarts.init(stockRiskEl.value)
  const rows = dataStore.products
    .map(p => ({ name: p.name, gap: Math.max(0, productMinStock(p) - n(p.stock)) }))
    .filter(p => p.gap > 0)
    .sort((a, b) => b.gap - a.gap)
    .slice(0, 6)
  stockRiskChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { top: 12, bottom: 24, left: 92, right: 16 },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: rows.map(r => r.name), inverse: true },
    series: [{ type: 'bar', data: rows.map(r => r.gap), itemStyle: { color: '#ef4444', borderRadius: [0, 4, 4, 0] } }]
  })
}

const exportReport = () => {
  ElMessage.success('報表匯出功能開發中...')
}

const resizeCharts = () => {
  barChart?.resize()
  paymentChart?.resize()
  topChart?.resize()
  invChart?.resize()
  profitTrendChart?.resize()
  statusChart?.resize()
  stockRiskChart?.resize()
}

onMounted(async () => {
  await nextTick()
  initBarChart()
  initPaymentChart()
  initTopProductsChart()
  initInvValueChart()
  initProfitTrendChart()
  initStatusChart()
  initStockRiskChart()
  window.addEventListener('resize', resizeCharts)
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCharts)
})

watch(chartMode, updateBarChart)
watch(() => [dataStore.sales, dataStore.products, dataStore.purchases, dataStore.dashboardStats], async () => {
  await nextTick()
  updateBarChart()
  initProfitTrendChart()
  initStatusChart()
  initStockRiskChart()
}, { deep: true })
</script>

<style scoped>
.kpi-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: var(--shadow);
}

.kpi-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
}

.kpi-label {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
}

.kpi-icon {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.kpi-value {
  font-size: 22px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 6px;
}

.kpi-change {
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 3px;
  font-weight: 500;
}

.kpi-change.up { color: #10b981; }
.kpi-change.down { color: #ef4444; }

.chart-title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.chart-title {
  font-size: 15px;
  font-weight: 600;
  color: #1a1a2e;
}
</style>
