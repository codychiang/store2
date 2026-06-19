<template>
  <div class="page-container analytics-page">
    <div class="page-header">
      <div class="analytics-header">
        <div>
          <h1>數據中心</h1>
          <p>整合營收、庫存、商品與訂單表現，快速判斷營運狀態。</p>
        </div>
        <el-segmented v-model="viewMode" :options="['營收', '庫存', '商品']" />
      </div>
    </div>

    <div class="analytics-kpis">
      <div v-for="kpi in kpis" :key="kpi.label" class="analytics-kpi">
        <div class="kpi-dot" :style="{ background: kpi.color }" />
        <div>
          <div class="kpi-label">{{ kpi.label }}</div>
          <div class="kpi-value">{{ kpi.value }}</div>
          <div class="kpi-note">{{ kpi.note }}</div>
        </div>
      </div>
    </div>

    <el-row :gutter="20" class="analytics-row">
      <el-col :span="15">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div>
              <div class="chart-title">進銷存趨勢</div>
              <div class="chart-sub">銷售、進貨與推估毛利</div>
            </div>
          </div>
          <div v-if="hasMonthlyData" ref="trendEl" class="chart-lg" />
          <div v-else class="chart-empty">目前沒有月度趨勢資料</div>
        </div>
      </el-col>
      <el-col :span="9">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div>
              <div class="chart-title">營收漏斗</div>
              <div class="chart-sub">訂單總額到推估毛利</div>
            </div>
          </div>
          <div v-if="salesTotal > 0" ref="funnelEl" class="chart-lg" />
          <div v-else class="chart-empty">目前沒有銷售資料</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="analytics-row">
      <el-col :span="8">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div class="chart-title">商品銷售排行</div>
          </div>
          <div v-if="topProducts.length" ref="topProductsEl" class="chart-md" />
          <div v-else class="chart-empty">尚無熱銷商品</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div class="chart-title">分類庫存價值</div>
          </div>
          <div v-if="categoryInventory.length" ref="categoryEl" class="chart-md" />
          <div v-else class="chart-empty">尚無庫存資料</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div class="chart-title">付款方式佔比</div>
          </div>
          <div v-if="paymentMix.length" ref="paymentEl" class="chart-md" />
          <div v-else class="chart-empty">尚無付款資料</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="analytics-row">
      <el-col :span="14">
        <div class="card chart-card">
          <div class="chart-title-row">
            <div>
              <div class="chart-title">低庫存風險矩陣</div>
              <div class="chart-sub">越靠右上代表庫存壓力與價值影響越高</div>
            </div>
          </div>
          <div v-if="riskScatter.length" ref="riskEl" class="chart-md" />
          <div v-else class="chart-empty">目前沒有庫存風險</div>
        </div>
      </el-col>
      <el-col :span="10">
        <div class="card insights-card">
          <div class="chart-title-row">
            <div class="chart-title">洞察摘要</div>
          </div>
          <div class="insight-list">
            <div v-for="item in insights" :key="item.title" class="insight-item">
              <div class="insight-icon" :style="{ background: item.bg, color: item.color }">
                <el-icon><component :is="item.icon" /></el-icon>
              </div>
              <div>
                <div class="insight-title">{{ item.title }}</div>
                <div class="insight-text">{{ item.text }}</div>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { useDataStore } from '../stores/app'

const dataStore = useDataStore()
const viewMode = ref('營收')

const trendEl = ref(null)
const funnelEl = ref(null)
const topProductsEl = ref(null)
const categoryEl = ref(null)
const paymentEl = ref(null)
const riskEl = ref(null)

let trendChart = null
let funnelChart = null
let topProductsChart = null
let categoryChart = null
let paymentChart = null
let riskChart = null

const n = (value) => Number(value) || 0
const productCost = (p) => n(p.costPrice ?? p.cost_price)
const productSell = (p) => n(p.sellPrice ?? p.sell_price)
const productMinStock = (p) => n(p.minStock ?? p.min_stock)
const money = (value) => `NT$ ${Math.round(n(value)).toLocaleString()}`

const completedSales = computed(() => dataStore.sales.filter(s => s.status === 'completed'))
const salesTotal = computed(() => completedSales.value.reduce((sum, s) => sum + n(s.total), 0))
const purchaseTotal = computed(() => dataStore.purchases.reduce((sum, p) => sum + n(p.total), 0))
const estimatedProfit = computed(() => Math.max(0, salesTotal.value - purchaseTotal.value))
const completionRate = computed(() => {
  if (!dataStore.sales.length) return 0
  return Math.round(completedSales.value.length / dataStore.sales.length * 100)
})
const inventoryRiskCount = computed(() => dataStore.lowStockProducts.length)

const kpis = computed(() => [
  { label: '完成營收', value: money(salesTotal.value), note: `${completedSales.value.length} 筆完成訂單`, color: '#2563eb' },
  { label: '推估毛利', value: money(estimatedProfit.value), note: '以銷售額扣除進貨額推估', color: '#059669' },
  { label: '庫存風險', value: `${inventoryRiskCount.value} 項`, note: '低於安全庫存的上架商品', color: '#dc2626' },
  { label: '訂單完成率', value: `${completionRate.value}%`, note: `${dataStore.sales.length} 筆總訂單`, color: '#7c3aed' },
])

const monthly = computed(() => dataStore.monthlySales)
const hasMonthlyData = computed(() => monthly.value.months?.length > 0)
const monthlyProfit = computed(() =>
  (monthly.value.sales || []).map((sale, index) => Math.max(0, n(sale) - n(monthly.value.purchases?.[index])))
)

const topProducts = computed(() => {
  const totals = {}
  completedSales.value.forEach(sale => {
    sale.items.forEach(item => {
      const name = item.product || item.product_name || '未命名商品'
      totals[name] = (totals[name] || 0) + n(item.qty) * n(item.price)
    })
  })
  return Object.entries(totals).sort((a, b) => b[1] - a[1]).slice(0, 8)
})

const categoryInventory = computed(() => {
  const totals = {}
  dataStore.products.forEach(p => {
    const category = p.category || '未分類'
    totals[category] = (totals[category] || 0) + n(p.stock) * productCost(p)
  })
  return Object.entries(totals).filter(([, value]) => value > 0).sort((a, b) => b[1] - a[1])
})

const paymentMix = computed(() => {
  const labels = { cash: '現金', transfer: '轉帳', credit: '信用卡' }
  const totals = {}
  completedSales.value.forEach(s => {
    const key = labels[s.payment] || s.payment || '未分類'
    totals[key] = (totals[key] || 0) + n(s.total)
  })
  return Object.entries(totals).map(([name, value]) => ({ name, value }))
})

const riskScatter = computed(() =>
  dataStore.products
    .filter(p => p.status === 'active' && productMinStock(p) > 0 && n(p.stock) <= productMinStock(p) * 2)
    .map(p => {
      const minStock = productMinStock(p)
      const gap = Math.max(0, minStock - n(p.stock))
      const risk = Math.min(100, Math.round((gap / minStock) * 100))
      const value = n(p.stock) * productCost(p)
      return [risk, value, p.name, n(p.stock), minStock]
    })
)

const insights = computed(() => {
  const top = topProducts.value[0]
  const highRisk = riskScatter.value.slice().sort((a, b) => b[0] - a[0])[0]
  const category = categoryInventory.value[0]
  const marginProduct = dataStore.products
    .map(p => ({ name: p.name, margin: productSell(p) - productCost(p) }))
    .sort((a, b) => b.margin - a.margin)[0]

  return [
    {
      title: '最強銷售動能',
      text: top ? `${top[0]} 貢獻 ${money(top[1])}` : '尚無完成訂單可分析',
      icon: 'TrendCharts',
      color: '#2563eb',
      bg: 'rgba(37,99,235,0.1)'
    },
    {
      title: '庫存優先處理',
      text: highRisk ? `${highRisk[2]} 庫存 ${highRisk[3]}，安全庫存 ${highRisk[4]}` : '目前沒有明顯庫存風險',
      icon: 'Warning',
      color: '#dc2626',
      bg: 'rgba(220,38,38,0.1)'
    },
    {
      title: '庫存資金集中',
      text: category ? `${category[0]} 庫存價值 ${money(category[1])}` : '尚無庫存價值資料',
      icon: 'DataBoard',
      color: '#7c3aed',
      bg: 'rgba(124,58,237,0.1)'
    },
    {
      title: '單品毛利亮點',
      text: marginProduct ? `${marginProduct.name} 單件毛利 ${money(marginProduct.margin)}` : '尚無商品價格資料',
      icon: 'Coin',
      color: '#059669',
      bg: 'rgba(5,150,105,0.1)'
    },
  ]
})

const initCharts = () => {
  if (trendEl.value && !trendChart) trendChart = echarts.init(trendEl.value)
  if (funnelEl.value && !funnelChart) funnelChart = echarts.init(funnelEl.value)
  if (topProductsEl.value && !topProductsChart) topProductsChart = echarts.init(topProductsEl.value)
  if (categoryEl.value && !categoryChart) categoryChart = echarts.init(categoryEl.value)
  if (paymentEl.value && !paymentChart) paymentChart = echarts.init(paymentEl.value)
  if (riskEl.value && !riskChart) riskChart = echarts.init(riskEl.value)
  renderCharts()
}

const renderCharts = () => {
  trendChart?.setOption({
    tooltip: { trigger: 'axis', valueFormatter: value => money(value) },
    legend: { bottom: 0 },
    grid: { left: 64, right: 24, top: 28, bottom: 44 },
    xAxis: { type: 'category', data: monthly.value.months || [] },
    yAxis: { type: 'value', axisLabel: { formatter: value => `${value / 10000}萬` } },
    series: [
      { name: '銷售', type: 'line', smooth: true, data: monthly.value.sales || [], areaStyle: { opacity: 0.12 }, itemStyle: { color: '#2563eb' } },
      { name: '進貨', type: 'bar', data: monthly.value.purchases || [], itemStyle: { color: '#93c5fd', borderRadius: [4, 4, 0, 0] } },
      { name: '推估毛利', type: 'line', smooth: true, data: monthlyProfit.value, itemStyle: { color: '#059669' } },
    ]
  })

  funnelChart?.setOption({
    tooltip: { trigger: 'item', formatter: p => `${p.name}<br/>${money(p.value)}` },
    series: [{
      type: 'funnel',
      left: 16,
      top: 20,
      bottom: 20,
      width: '92%',
      minSize: '35%',
      label: { formatter: '{b}' },
      itemStyle: { borderColor: '#fff', borderWidth: 2 },
      data: [
        { name: '訂單總額', value: salesTotal.value },
        { name: '完成營收', value: salesTotal.value },
        { name: '推估毛利', value: estimatedProfit.value },
      ]
    }]
  })

  topProductsChart?.setOption({
    tooltip: { trigger: 'axis', valueFormatter: value => money(value) },
    grid: { left: 96, right: 20, top: 12, bottom: 28 },
    xAxis: { type: 'value', axisLabel: { formatter: value => `${value / 10000}萬` } },
    yAxis: { type: 'category', data: topProducts.value.map(([name]) => name), inverse: true },
    series: [{ type: 'bar', data: topProducts.value.map(([, value]) => value), itemStyle: { color: '#2563eb', borderRadius: [0, 6, 6, 0] } }]
  })

  categoryChart?.setOption({
    tooltip: { trigger: 'item', formatter: p => `${p.name}<br/>${money(p.value)} (${p.percent}%)` },
    legend: { bottom: 0 },
    series: [{
      type: 'pie',
      radius: ['45%', '70%'],
      center: ['50%', '43%'],
      label: { show: false },
      data: categoryInventory.value.map(([name, value]) => ({ name, value }))
    }]
  })

  paymentChart?.setOption({
    tooltip: { trigger: 'item', formatter: p => `${p.name}<br/>${money(p.value)} (${p.percent}%)` },
    legend: { bottom: 0 },
    color: ['#059669', '#2563eb', '#f59e0b', '#94a3b8'],
    series: [{ type: 'pie', radius: '68%', center: ['50%', '43%'], data: paymentMix.value }]
  })

  riskChart?.setOption({
    tooltip: {
      formatter: p => `${p.data[2]}<br/>缺貨風險 ${p.data[0]}%<br/>庫存值 ${money(p.data[1])}`
    },
    grid: { left: 72, right: 28, top: 24, bottom: 44 },
    xAxis: { name: '缺貨風險', max: 100, axisLabel: { formatter: '{value}%' } },
    yAxis: { name: '庫存值', axisLabel: { formatter: value => `${value / 10000}萬` } },
    series: [{
      type: 'scatter',
      symbolSize: value => Math.max(12, Math.min(42, value[1] / 3000)),
      data: riskScatter.value,
      itemStyle: { color: '#dc2626', opacity: 0.72 }
    }]
  })
}

const resizeCharts = () => {
  trendChart?.resize()
  funnelChart?.resize()
  topProductsChart?.resize()
  categoryChart?.resize()
  paymentChart?.resize()
  riskChart?.resize()
}

onMounted(async () => {
  await nextTick()
  initCharts()
  window.addEventListener('resize', resizeCharts)
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCharts)
})

watch([() => dataStore.sales, () => dataStore.products, () => dataStore.purchases, viewMode], async () => {
  await nextTick()
  initCharts()
  renderCharts()
}, { deep: true })
</script>

<style scoped>
.analytics-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
}

.analytics-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.analytics-kpi {
  background: white;
  border-radius: 12px;
  box-shadow: var(--shadow);
  padding: 18px;
  display: flex;
  gap: 12px;
  min-width: 0;
}

.kpi-dot {
  width: 8px;
  border-radius: 999px;
  flex-shrink: 0;
}

.kpi-label,
.kpi-note,
.chart-sub,
.insight-text {
  color: #64748b;
  font-size: 12px;
}

.kpi-value {
  color: #111827;
  font-size: 22px;
  font-weight: 700;
  margin: 4px 0;
}

.analytics-row {
  margin-bottom: 20px;
}

.chart-card {
  min-height: 100%;
}

.chart-title-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 10px;
}

.chart-title {
  font-size: 15px;
  font-weight: 700;
  color: #111827;
}

.chart-lg {
  height: 340px;
}

.chart-md {
  height: 280px;
}

.chart-empty {
  height: 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 10px;
}

.insights-card {
  height: 100%;
}

.insight-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.insight-item {
  display: flex;
  gap: 12px;
  padding: 12px;
  border: 1px solid #eef2f7;
  border-radius: 10px;
  background: #fbfdff;
}

.insight-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.insight-title {
  color: #111827;
  font-weight: 700;
  font-size: 13px;
  margin-bottom: 3px;
}

@media (max-width: 768px) {
  .analytics-header,
  .analytics-kpis {
    display: block;
  }

  .analytics-kpi {
    margin-bottom: 10px;
  }

  .chart-lg,
  .chart-md {
    height: 260px;
  }
}
</style>
