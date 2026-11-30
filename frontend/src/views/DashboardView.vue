<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { CircleCheck, Document, StarFilled, Tickets, TrendCharts } from '@element-plus/icons-vue'
import { currentWeather, dashboardSummary, getKnowledge, knowledgeAnnouncements } from '@/api'
import type { DashboardSummary, KnowledgeItemOut, WeatherCurrentOut } from '@/api/types'
import { useRouter } from 'vue-router'
import { useIsMobile } from '@/composables/useIsMobile'

const { isMobile } = useIsMobile()
const router = useRouter()
const chartHeight = computed(() => (isMobile.value ? '220px' : '260px'))

const summary = ref<DashboardSummary | null>(null)

// ── 通知公告 ──
const bulletins = ref<{ pinned: KnowledgeItemOut[]; latest: KnowledgeItemOut[] }>({ pinned: [], latest: [] })
const bulletinDetail = ref<KnowledgeItemOut | null>(null)
const bulletinVisible = ref(false)

async function openBulletin(id: number) {
  bulletinDetail.value = await getKnowledge(id)
  bulletinVisible.value = true
}

const categoryType: Record<string, string> = {
  政策: 'warning',
  产品方案: 'success',
  项目: 'primary',
  流程: 'info',
  通知: 'danger',
  其他: 'info',
}

// ── 天气播报 ──
const weather = ref<WeatherCurrentOut | null>(null)
const weatherAlertVisible = ref(false)
const weatherBrief = computed(() => {
  const text = weather.value?.text
  if (!text) return '天气播报尚未生成'
  const limit = isMobile.value ? 22 : 42
  return text.slice(0, limit) + (text.length > limit ? '…' : '')
})

function checkWeatherAlert() {
  if (!weather.value?.alert || !weather.value.text) return
  const key = `weather_alert_${weather.value.report_date ?? ''}`
  if (localStorage.getItem(key)) return
  weatherAlertVisible.value = true
}

function dismissWeatherAlert() {
  weatherAlertVisible.value = false
  localStorage.setItem(`weather_alert_${weather.value?.report_date ?? ''}`, '1')
}

const statusLabel: Record<string, string> = {
  todo: '待开始',
  in_progress: '进行中',
  done: '已完成',
  blocked: '阻塞',
}
const statusColor: Record<string, string> = {
  todo: '#94a3b8',
  in_progress: '#2563eb',
  done: '#0f9d76',
  blocked: '#dc2626',
}
const statusTag: Record<string, string> = {
  todo: 'info',
  in_progress: 'primary',
  done: 'success',
  blocked: 'danger',
}
const priorityLabel: Record<string, string> = { urgent: '紧急', high: '高', mid: '中', low: '低' }
const priorityTag: Record<string, string> = { urgent: 'danger', high: 'warning', mid: 'info', low: 'info' }

const pieEl = ref<HTMLElement>()
const trendEl = ref<HTMLElement>()
const loadEl = ref<HTMLElement>()
let charts: echarts.ECharts[] = []

const axisLabel = { color: '#94a3b8', fontSize: 11 }
const splitLine = { lineStyle: { color: '#eef2f7' } }
const tooltipStyle = {
  backgroundColor: '#0f172a',
  borderWidth: 0,
  textStyle: { color: '#e2e8f0', fontSize: 12 },
}

function renderCharts(s: DashboardSummary) {
  charts.forEach((c) => c.dispose())
  charts = []
  if (pieEl.value) {
    const pie = echarts.init(pieEl.value)
    pie.setOption({
      tooltip: { trigger: 'item', ...tooltipStyle },
      legend: {
        bottom: 0,
        type: 'scroll',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: '#64748b' },
      },
      series: [
        {
          type: 'pie',
          radius: ['44%', '64%'],
          center: ['50%', '43%'],
          avoidLabelOverlap: true,
          itemStyle: { borderColor: '#ffffff', borderWidth: 2 },
          label: { formatter: '{b}  {c}', fontSize: 11, color: '#475569' },
          labelLine: { length: 8, length2: 6, lineStyle: { color: '#cbd5e1' } },
          data: Object.entries(s.task_stats).map(([k, v]) => ({
            name: statusLabel[k] ?? k,
            value: v,
            itemStyle: { color: statusColor[k] },
          })),
        },
      ],
    })
    charts.push(pie)
  }
  if (trendEl.value) {
    const trend = echarts.init(trendEl.value)
    trend.setOption({
      tooltip: { trigger: 'axis', ...tooltipStyle },
      grid: { left: 12, right: 18, top: 18, bottom: 8, containLabel: true },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: s.completion_trend.map((d) => d.date.slice(5)),
        axisLine: { lineStyle: { color: '#e2e8f0' } },
        axisTick: { show: false },
        axisLabel,
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine,
        axisLabel,
      },
      series: [
        {
          type: 'line',
          smooth: true,
          showSymbol: false,
          symbol: 'circle',
          symbolSize: 5,
          lineStyle: { width: 2, color: '#2563eb' },
          itemStyle: { color: '#2563eb' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(37, 99, 235, 0.16)' },
              { offset: 1, color: 'rgba(37, 99, 235, 0)' },
            ]),
          },
          data: s.completion_trend.map((d) => d.count),
        },
      ],
    })
    charts.push(trend)
  }
  if (loadEl.value) {
    const load = echarts.init(loadEl.value)
    const names = s.member_load.map((m) => m.name)
    load.setOption({
      tooltip: { trigger: 'axis', ...tooltipStyle },
      legend: {
        data: ['已完成', '未完成'],
        right: 0,
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        textStyle: { fontSize: 11, color: '#64748b' },
      },
      grid: { left: 64, right: 18, top: 32, bottom: 8 },
      xAxis: {
        type: 'value',
        minInterval: 1,
        splitLine,
        axisLabel,
      },
      yAxis: {
        type: 'category',
        data: names,
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: '#475569', fontSize: 11 },
      },
      series: [
        {
          name: '已完成',
          type: 'bar',
          stack: 'total',
          barWidth: 10,
          itemStyle: { color: '#2563eb', borderRadius: [4, 0, 0, 4] },
          data: s.member_load.map((m) => m.done),
        },
        {
          name: '未完成',
          type: 'bar',
          stack: 'total',
          barWidth: 10,
          itemStyle: { color: '#dbe3ef', borderRadius: [0, 4, 4, 0] },
          data: s.member_load.map((m) => m.total - m.done),
        },
      ],
    })
    charts.push(load)
  }
}

function onResize() {
  charts.forEach((c) => c.resize())
}

onMounted(async () => {
  summary.value = await dashboardSummary()
  // 等待 v-if 区块随 DOM 更新挂载完成，否则负载图容器 ref 尚不存在，图表不会初始化
  await nextTick()
  if (summary.value) renderCharts(summary.value)
  window.addEventListener('resize', onResize)

  // 公告与天气：失败不阻塞首页
  try {
    bulletins.value = await knowledgeAnnouncements()
  } catch {
    /* 公告加载失败不影响首页 */
  }
  try {
    weather.value = await currentWeather()
    checkWeatherAlert()
  } catch {
    /* 天气加载失败不影响首页 */
  }
})
onUnmounted(() => window.removeEventListener('resize', onResize))
</script>

<template>
  <div>
    <!-- 通知公告 + 天气 -->
    <el-card shadow="never" class="page-card bulletin-card">
      <template #header>
        <div class="bulletin-head">
          <span>通知公告</span>
          <el-tooltip :content="weather?.text || '天气播报尚未生成（每日两次更新）'" placement="bottom">
            <span class="weather-chip">
              济南 · 平阴&nbsp;{{ weatherBrief }}
            </span>
          </el-tooltip>
        </div>
      </template>
      <div v-if="bulletins.pinned.length || bulletins.latest.length">
        <div v-for="b in bulletins.pinned" :key="`p${b.id}`" class="bulletin-row pinned" @click="openBulletin(b.id)">
          <el-icon color="#2563eb"><StarFilled /></el-icon>
          <span class="bulletin-title">{{ b.title }}</span>
          <el-tag size="small" :type="categoryType[b.category] ?? 'info'" effect="plain">{{ b.category }}</el-tag>
          <span class="muted">{{ b.created_at.slice(0, 10) }}</span>
        </div>
        <div v-for="b in bulletins.latest" :key="b.id" class="bulletin-row" @click="openBulletin(b.id)">
          <span class="bulletin-title">{{ b.title }}</span>
          <el-tag size="small" :type="categoryType[b.category] ?? 'info'" effect="plain">{{ b.category }}</el-tag>
          <span class="muted">{{ b.creator_name }} · {{ b.created_at.slice(0, 10) }}</span>
        </div>
      </div>
      <div v-else class="bulletin-empty">
        <span class="bulletin-empty-title">暂无公告</span>
        <span class="bulletin-empty-desc">可在知识库中发布通知并设为首页置顶。</span>
      </div>
      <el-button link type="primary" style="margin-top: 4px" @click="router.push('/knowledge')">
        前往知识库
      </el-button>
    </el-card>

    <el-row :gutter="16" class="page-card">
      <el-col :xs="12" :sm="12" :md="6">
        <div class="stat-card">
          <div class="stat-icon icon-blue"><el-icon><Tickets /></el-icon></div>
          <div class="stat-body">
            <span class="stat-label">任务总数</span>
            <span class="stat-value">{{ summary?.task_total ?? 0 }}</span>
            <span class="stat-hint">全部在册任务</span>
          </div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <div class="stat-card">
          <div class="stat-icon icon-green"><el-icon><CircleCheck /></el-icon></div>
          <div class="stat-body">
            <span class="stat-label">已完成</span>
            <span class="stat-value">{{ summary?.task_done ?? 0 }}</span>
            <span class="stat-hint">已完成任务</span>
          </div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <div class="stat-card">
          <div class="stat-icon icon-cyan"><el-icon><TrendCharts /></el-icon></div>
          <div class="stat-body">
            <span class="stat-label">完成率</span>
            <span class="stat-value">
              {{ Number(((summary?.completion_rate ?? 0) * 100).toFixed(1)) }}<span class="stat-unit">%</span>
            </span>
            <span class="stat-hint">按任务数计算</span>
          </div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <div class="stat-card">
          <div class="stat-icon icon-slate"><el-icon><Document /></el-icon></div>
          <div class="stat-body">
            <span class="stat-label">本月日志</span>
            <span class="stat-value">{{ summary?.worklog_month_count ?? 0 }}</span>
            <span class="stat-hint">本月提交记录</span>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="page-card">
      <el-col :xs="24" :span="8">
        <el-card shadow="never">
          <template #header>任务状态分布</template>
          <div ref="pieEl" :style="{ height: chartHeight }" />
        </el-card>
      </el-col>
      <el-col :xs="24" :span="16">
        <el-card shadow="never">
          <template #header>近 14 天完成任务趋势</template>
          <div ref="trendEl" :style="{ height: chartHeight }" />
        </el-card>
      </el-col>
    </el-row>

    <el-row v-if="summary?.member_load?.length" :gutter="16" class="page-card">
      <el-col :xs="24" :span="24">
        <el-card shadow="never">
          <template #header>成员任务负载</template>
          <div ref="loadEl" :style="{ height: isMobile ? '300px' : '240px' }" />
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <template #header>最近更新的未完成任务</template>
      <el-table :data="summary?.recent_tasks ?? []" size="large">
        <el-table-column prop="title" label="任务" min-width="220" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="(statusTag[row.status] as never)" effect="light">
              {{ statusLabel[row.status] ?? row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="优先级" width="100">
          <template #default="{ row }">
            <el-tag :type="(priorityTag[row.priority] as never)" effect="plain">
              {{ priorityLabel[row.priority] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="due_date" label="截止日期" width="120" />
      </el-table>
    </el-card>

    <!-- 公告详情 -->
    <el-dialog v-model="bulletinVisible" :title="bulletinDetail?.title" width="520px">
      <template v-if="bulletinDetail">
        <div style="display: flex; gap: 8px; margin-bottom: 10px">
          <el-tag size="small" :type="categoryType[bulletinDetail.category] ?? 'info'" effect="plain">
            {{ bulletinDetail.category }}
          </el-tag>
          <span class="muted">{{ bulletinDetail.creator_name }} · {{ bulletinDetail.created_at.slice(0, 10) }}</span>
        </div>
        <p v-if="bulletinDetail.summary" style="line-height: 1.7; color: #475569">{{ bulletinDetail.summary }}</p>
        <p style="white-space: pre-wrap; line-height: 1.8">{{ bulletinDetail.content }}</p>
        <el-button link type="primary" @click="router.push('/knowledge')">在知识库中查看全文与附件</el-button>
      </template>
    </el-dialog>

    <!-- 特殊天气提醒（当日一次） -->
    <el-dialog v-model="weatherAlertVisible" title="天气提醒" width="400px">
      <el-alert type="warning" :closable="false" show-icon title="今日有特殊天气，请注意防范。" />
      <p style="line-height: 1.8; margin: 14px 0 0">{{ weather?.text }}</p>
      <template #footer>
        <el-button type="primary" @click="dismissWeatherAlert">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.bulletin-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.weather-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--app-border);
  border-radius: 6px;
  background: var(--app-surface-2);
  color: var(--app-text-2);
  font-size: 12px;
  line-height: 1.4;
}
.bulletin-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s ease;
}
.bulletin-row:hover {
  background: var(--app-surface-2);
}
.bulletin-row.pinned {
  background: #eff5ff;
}
.bulletin-row.pinned:hover {
  background: #e8f1ff;
}
.bulletin-empty {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 2px 6px;
}
.bulletin-empty-title {
  color: var(--app-text-2);
  font-size: 13px;
  font-weight: 500;
}
.bulletin-empty-desc {
  color: var(--app-muted);
  font-size: 12px;
}
.bulletin-title {
  font-weight: 500;
  flex-shrink: 0;
  max-width: 60%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 100%;
  padding: 18px;
  background: var(--app-surface);
  border: 1px solid var(--app-border);
  border-radius: 12px;
  box-shadow: var(--app-shadow-sm);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.stat-card:hover {
  border-color: #cbd5e1;
  box-shadow: var(--app-shadow-md);
}
.stat-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
}
.icon-blue {
  background: #eff5ff;
  color: #2563eb;
}
.icon-green {
  background: #ecfaf5;
  color: #0f9d76;
}
.icon-cyan {
  background: #ecfeff;
  color: #0891b2;
}
.icon-slate {
  background: #f1f5f9;
  color: #475569;
}
.stat-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.stat-label {
  color: var(--app-text-2);
  font-size: 12px;
}
.stat-value {
  color: var(--app-text);
  font-size: 26px;
  font-weight: 600;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}
.stat-unit {
  margin-left: 2px;
  font-size: 14px;
  font-weight: 500;
  color: var(--app-text-2);
}
.stat-hint {
  color: #64748b;
  font-size: 10.5px;
}

@media (max-width: 768px) {
  .stat-card {
    padding: 14px;
    gap: 10px;
  }
  .stat-icon {
    width: 34px;
    height: 34px;
    font-size: 17px;
  }
  .stat-value {
    font-size: 21px;
  }
  .stat-hint {
    display: none;
  }
}
</style>
