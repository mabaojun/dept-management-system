<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { StarFilled } from '@element-plus/icons-vue'
import { currentWeather, dashboardSummary, getKnowledge, knowledgeAnnouncements } from '@/api'
import type { DashboardSummary, KnowledgeItemOut, WeatherCurrentOut } from '@/api/types'
import { useRouter } from 'vue-router'
import { useIsMobile } from '@/composables/useIsMobile'

const { isMobile } = useIsMobile()
const router = useRouter()
const chartHeight = computed(() => (isMobile.value ? '220px' : '260px'))

const summary = ref<DashboardSummary | null>(null)

// ── 草原公告栏 ──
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
  todo: '待开工',
  in_progress: '进行中',
  done: '已拿下',
  blocked: '卡住了',
}
const statusColor: Record<string, string> = {
  todo: '#9aa79d',
  in_progress: '#8db571',
  done: '#6b9e4f',
  blocked: '#e07a68',
}
const priorityLabel: Record<string, string> = { urgent: '紧急', high: '高', mid: '中', low: '低' }
const priorityTag: Record<string, string> = { urgent: 'danger', high: 'warning', mid: 'info', low: 'info' }

const pieEl = ref<HTMLElement>()
const trendEl = ref<HTMLElement>()
const loadEl = ref<HTMLElement>()
let charts: echarts.ECharts[] = []

function renderCharts(s: DashboardSummary) {
  charts.forEach((c) => c.dispose())
  charts = []
  if (pieEl.value) {
    const pie = echarts.init(pieEl.value)
    pie.setOption({
      tooltip: { trigger: 'item' },
      // 底部滚动图例：窄容器下不再截断
      legend: {
        bottom: 0,
        type: 'scroll',
        itemWidth: 12,
        itemHeight: 8,
        itemGap: 8,
        textStyle: { fontSize: 11 },
      },
      series: [
        {
          type: 'pie',
          radius: ['38%', '58%'],
          center: ['50%', '42%'],
          avoidLabelOverlap: true,
          label: { formatter: '{b}: {c}', fontSize: 11 },
          labelLine: { length: 8, length2: 6 },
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
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: s.completion_trend.map((d) => d.date.slice(5)) },
      yAxis: { type: 'value', minInterval: 1 },
      series: [
        {
          type: 'line',
          smooth: true,
          areaStyle: { opacity: 0.15 },
          data: s.completion_trend.map((d) => d.count),
          itemStyle: { color: '#6b9e4f' },
        },
      ],
    })
    charts.push(trend)
  }
  if (loadEl.value) {
    const load = echarts.init(loadEl.value)
    const names = s.member_load.map((m) => m.name)
    load.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['已拿下', '还没完'], right: 0, itemWidth: 12, itemHeight: 8, textStyle: { fontSize: 11 } },
      grid: { left: 60, right: 16, top: 30 },
      xAxis: { type: 'value', minInterval: 1 },
      yAxis: { type: 'category', data: names, inverse: true, axisLabel: { fontSize: 11 } },
      series: [
        { name: '已拿下', type: 'bar', stack: 'x', itemStyle: { color: '#6b9e4f' }, data: s.member_load.map((m) => m.done) },
        { name: '还没完', type: 'bar', stack: 'x', itemStyle: { color: '#b8c4ba' }, data: s.member_load.map((m) => m.total - m.done) },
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
  renderCharts(summary.value)
  window.addEventListener('resize', onResize)

  // 公告栏与天气：失败不阻塞首页
  try {
    bulletins.value = await knowledgeAnnouncements()
  } catch {
    /* 公告栏加载失败不影响首页 */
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
    <!-- 草原公告栏 + 天气 -->
    <el-card shadow="never" class="page-card bulletin-card">
      <template #header>
        <div class="bulletin-head">
          <span style="font-weight: 600">草原公告栏</span>
          <el-tooltip :content="weather?.text || '天气播报还未生成（每天 0 点 / 12 点更新）'" placement="bottom">
            <span class="weather-chip">
              济南·平阴&nbsp;{{ weather?.text ? weather.text.slice(0, 42) + (weather.text.length > 42 ? '…' : '') : '天气播报还未生成' }}
            </span>
          </el-tooltip>
        </div>
      </template>
      <div v-if="bulletins.pinned.length || bulletins.latest.length">
        <div v-for="b in bulletins.pinned" :key="`p${b.id}`" class="bulletin-row pinned" @click="openBulletin(b.id)">
          <el-icon color="#e8a866"><StarFilled /></el-icon>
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
      <el-empty
        v-else
        description="公告栏还空着，去「草原百宝箱」投喂第一条知识吧～"
        :image-size="70"
        style="padding: 8px 0"
      />
      <el-button link type="primary" style="margin-top: 4px" @click="router.push('/knowledge')">
        进百宝箱逛逛 →
      </el-button>
    </el-card>

    <el-row :gutter="16" class="page-card">
      <el-col :xs="12" :span="6">
        <el-card shadow="never"><el-statistic title="猎场任务" :value="summary?.task_total ?? 0" /></el-card>
      </el-col>
      <el-col :xs="12" :span="6">
        <el-card shadow="never"><el-statistic title="已拿下" :value="summary?.task_done ?? 0" /></el-card>
      </el-col>
      <el-col :xs="12" :span="6">
        <el-card shadow="never">
          <el-statistic title="拿下率" :value="Number(((summary?.completion_rate ?? 0) * 100).toFixed(1))" suffix="%" />
        </el-card>
      </el-col>
      <el-col :xs="12" :span="6">
        <el-card shadow="never"><el-statistic title="本月打卡" :value="summary?.worklog_month_count ?? 0" /></el-card>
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
            <el-tag :color="statusColor[row.status]" effect="dark" style="border: none">
              {{ statusLabel[row.status] ?? row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="优先级" width="100">
          <template #default="{ row }">
            <el-tag :type="priorityTag[row.priority]" effect="plain">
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
        <p v-if="bulletinDetail.summary" style="line-height: 1.7; color: #4a5d50">{{ bulletinDetail.summary }}</p>
        <p style="white-space: pre-wrap; line-height: 1.8">{{ bulletinDetail.content }}</p>
        <el-button link type="primary" @click="router.push('/knowledge')">去百宝箱查看全文与附件 →</el-button>
      </template>
    </el-dialog>

    <!-- 特殊天气提醒（当日一次） -->
    <el-dialog v-model="weatherAlertVisible" title="天气提醒" width="400px">
      <el-alert type="warning" :closable="false" show-icon title="今天有特殊天气，出门注意安全～" />
      <p style="line-height: 1.8; margin: 14px 0 0">{{ weather?.text }}</p>
      <template #footer>
        <el-button type="primary" @click="dismissWeatherAlert">知道了</el-button>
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
.bulletin-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.15s;
}
.bulletin-row:hover {
  background: rgba(107, 158, 79, 0.1);
}
.bulletin-row.pinned {
  background: rgba(232, 168, 102, 0.12);
}
.bulletin-row.pinned:hover {
  background: rgba(232, 168, 102, 0.2);
}
.bulletin-title {
  font-weight: 500;
  flex-shrink: 0;
  max-width: 60%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>

