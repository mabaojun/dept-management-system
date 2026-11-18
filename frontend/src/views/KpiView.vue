<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, MagicStick } from '@element-plus/icons-vue'
import { getKpiCommentary, getKpiRanking, refreshKpiDifficulty } from '@/api'
import type { KpiCommentaryOut, KpiMember, KpiOut } from '@/api/types'

const statusLabel: Record<string, string> = {
  todo: '待开工',
  in_progress: '进行中',
  done: '已拿下',
  blocked: '卡住了',
}
const statusTag: Record<string, string> = {
  todo: 'info',
  in_progress: 'primary',
  done: 'success',
  blocked: 'danger',
}
const tierTag: Record<string, string> = {
  领先: 'success',
  稳定: 'primary',
  需关注: 'warning',
  无数据: 'info',
}

function currentMonth() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

const periodType = ref<'month' | 'quarter' | 'custom'>('month')
const month = ref(currentMonth())
const now = new Date()
const year = ref(now.getFullYear())
const quarter = ref(Math.floor(now.getMonth() / 3) + 1)
const customRange = ref<[string, string] | null>(null)
const yearOptions = Array.from({ length: 6 }, (_, i) => now.getFullYear() - 3 + i)

const data = ref<KpiOut | null>(null)
const loading = ref(false)
const commentary = ref<KpiCommentaryOut | null>(null)
const aiLoading = ref(false)
const diffLoading = ref(false)
const difficultySourceLabel: Record<string, string> = {
  ai: 'AI 按进展',
  manual: '人工校准',
  rule: '规则兜底',
  default: '未核算',
}

const drawerVisible = ref(false)
const active = ref<KpiMember | null>(null)

const params = computed(() => {
  if (periodType.value === 'month') {
    return { period_type: 'month' as const, period: month.value }
  }
  if (periodType.value === 'quarter') {
    return { period_type: 'quarter' as const, period: `${year.value}-Q${quarter.value}` }
  }
  if (!customRange.value) return null
  return { period_type: 'custom' as const, start: customRange.value[0], end: customRange.value[1] }
})

async function load() {
  if (!params.value) return
  loading.value = true
  commentary.value = null
  try {
    data.value = await getKpiRanking(params.value)
  } finally {
    loading.value = false
  }
}

async function refreshDifficulty() {
  diffLoading.value = true
  try {
    const r = await refreshKpiDifficulty(true)
    ElMessage.success(`难度已重算 ${r.scored} 项${r.failed ? `，${r.failed} 项规则兜底` : ''}`)
    await load()
  } finally {
    diffLoading.value = false
  }
}

async function generateCommentary() {
  if (!params.value) return
  aiLoading.value = true
  try {
    commentary.value = await getKpiCommentary(params.value)
    ElMessage.success('AI 评语已生成')
  } finally {
    aiLoading.value = false
  }
}

function commentOf(name: string) {
  return commentary.value?.members.find((m) => m.name === name)
}

function openMember(m: KpiMember) {
  active.value = m
  drawerVisible.value = true
}

function fmt(n: number | null, digits = 1) {
  return n === null ? '-' : n.toFixed(digits)
}

onMounted(load)
</script>

<template>
  <div>
    <el-card shadow="never" style="margin-bottom: 12px">
      <div class="period-bar">
        <el-radio-group v-model="periodType" @change="load">
          <el-radio-button value="month">月度</el-radio-button>
          <el-radio-button value="quarter">季度</el-radio-button>
          <el-radio-button value="custom">自定义区间</el-radio-button>
        </el-radio-group>

        <el-date-picker
          v-if="periodType === 'month'"
          v-model="month"
          type="month"
          value-format="YYYY-MM"
          placeholder="选择月份"
          style="width: 150px"
          @change="load"
        />

        <template v-if="periodType === 'quarter'">
          <el-select v-model="year" style="width: 110px" @change="load">
            <el-option v-for="y in yearOptions" :key="y" :label="`${y} 年`" :value="y" />
          </el-select>
          <el-select v-model="quarter" style="width: 110px" @change="load">
            <el-option v-for="q in 4" :key="q" :label="`第 ${q} 季度`" :value="q" />
          </el-select>
        </template>

        <el-date-picker
          v-if="periodType === 'custom'"
          v-model="customRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          style="width: 280px"
          @change="load"
        />

        <div style="flex: 1" />
        <el-button :icon="Refresh" :loading="loading" @click="load">重新计算</el-button>
        <el-button :loading="diffLoading" @click="refreshDifficulty">重算全部难度</el-button>
        <el-button type="primary" :icon="MagicStick" :loading="aiLoading" @click="generateCommentary">
          生成 AI 评语
        </el-button>
      </div>
      <div v-if="data" class="muted" style="margin-top: 8px; font-size: 12px">
        统计周期：{{ data.period.label }}（{{ data.period.start }} ~ {{ data.period.end }}，共
        {{ data.period.days }} 天）｜成员 {{ data.summary.member_count }} 人｜本期更新
        {{ data.summary.total_updates }} 次｜无更新任务 {{ data.summary.stale_tasks }} 项｜平均 KPI
        {{ data.summary.avg_kpi }}
        <br />
        难度核算：本次按实际进展补齐 {{ data.summary.difficulty_scored }} 项
        <template v-if="data.summary.difficulty_pending">，仍有 {{ data.summary.difficulty_pending }} 项待核算</template>
        <template v-if="data.summary.difficulty_failed">，{{ data.summary.difficulty_failed }} 项已用规则兜底</template>
        ｜系统管理员不参与评分
      </div>
    </el-card>

    <el-card v-if="commentary?.dispatch_suggestions?.length" shadow="never" style="margin-bottom: 12px">
      <template #header><span>调度与协助建议</span></template>
      <ul class="point-list">
        <li v-for="(s, i) in commentary.dispatch_suggestions" :key="i">{{ s }}</li>
      </ul>
    </el-card>

    <el-card shadow="never">
      <el-table v-loading="loading" :data="data?.members ?? []" @row-click="openMember">
        <el-table-column label="名次" width="70">
          <template #default="{ row }">
            <span v-if="row.rank" class="rank-badge" :class="row.rank <= 3 ? 'rank-top' : ''">#{{ row.rank }}</span>
            <span v-else class="muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="成员" width="110" />
        <el-table-column label="KPI" width="90">
          <template #default="{ row }">
            <b>{{ fmt(row.kpi_score) }}</b>
          </template>
        </el-table-column>
        <el-table-column label="档位" width="90">
          <template #default="{ row }">
            <el-tag :type="tierTag[row.tier] as never" size="small" effect="plain">{{ row.tier }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="任务（完成/在办）" width="140">
          <template #default="{ row }">{{ row.task_done }} / {{ row.task_in_progress }}</template>
        </el-table-column>
        <el-table-column label="加权产出" width="100">
          <template #default="{ row }">{{ fmt(row.weighted_output, 2) }}</template>
        </el-table-column>
        <el-table-column label="更新次数" width="100">
          <template #default="{ row }">
            {{ row.updates }}
            <span class="muted">（进展 {{ row.progress_updates }}）</span>
          </template>
        </el-table-column>
        <el-table-column label="无更新任务" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.stale_tasks" type="danger" size="small" effect="plain">{{ row.stale_tasks }}</el-tag>
            <span v-else class="muted">0</span>
          </template>
        </el-table-column>
        <el-table-column label="按期率" width="90">
          <template #default="{ row }">{{ row.task_done ? `${Math.round(row.on_time_rate * 100)}%` : '-' }}</template>
        </el-table-column>
      </el-table>
      <div class="muted" style="margin-top: 8px; font-size: 12px">
        KPI 为同周期相对分：100 分为本期最高值；名次仅供参考，不构成考核结论。点击行查看逐任务拆解。
      </div>
    </el-card>

    <el-drawer v-model="drawerVisible" :title="active ? `${active.name} · 任务拆解` : '任务拆解'" size="720px">
      <template v-if="active">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="KPI">{{ fmt(active.kpi_score) }}（{{ active.tier }}）</el-descriptions-item>
          <el-descriptions-item label="名次">{{ active.rank ?? '-' }}</el-descriptions-item>
          <el-descriptions-item label="原始分">{{ fmt(active.raw_score, 2) }}</el-descriptions-item>
          <el-descriptions-item label="任务总数">{{ active.task_total }}</el-descriptions-item>
          <el-descriptions-item label="完成">{{ active.task_done }}</el-descriptions-item>
          <el-descriptions-item label="阻塞">{{ active.task_blocked }}</el-descriptions-item>
          <el-descriptions-item label="更新次数">{{ active.updates }}</el-descriptions-item>
          <el-descriptions-item label="进展更新">{{ active.progress_updates }}</el-descriptions-item>
          <el-descriptions-item label="无更新任务">{{ active.stale_tasks }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="commentOf(active.name)" class="ai-box">
          <div><b>AI 评语：</b>{{ commentOf(active.name)?.comment }}</div>
          <div v-if="commentOf(active.name)?.highlight" class="muted">亮点：{{ commentOf(active.name)?.highlight }}</div>
          <div v-if="commentOf(active.name)?.risk" class="muted">风险：{{ commentOf(active.name)?.risk }}</div>
        </div>

        <h4 style="margin: 16px 0 8px">逐任务明细</h4>
        <el-table :data="active.tasks" size="small">
          <el-table-column prop="title" label="任务" min-width="200" show-overflow-tooltip />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="statusTag[row.status] as never" size="small" effect="plain">
                {{ statusLabel[row.status] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="难度" width="70">
            <template #default="{ row }">{{ row.difficulty_avg }}</template>
          </el-table-column>
          <el-table-column label="难度来源" width="100">
            <template #default="{ row }">
              {{ difficultySourceLabel[row.difficulty_source] ?? row.difficulty_source }}
              <span v-if="row.difficulty_score_count" class="muted">×{{ row.difficulty_score_count }}</span>
            </template>
          </el-table-column>
          <el-table-column label="系数" width="70">
            <template #default="{ row }">{{ row.weight }}</template>
          </el-table-column>
          <el-table-column label="产出" width="70">
            <template #default="{ row }">{{ row.outcome }}</template>
          </el-table-column>
          <el-table-column label="跟进" width="70">
            <template #default="{ row }">{{ row.follow }}</template>
          </el-table-column>
          <el-table-column label="得分" width="80">
            <template #default="{ row }"><b>{{ fmt(row.points, 2) }}</b></template>
          </el-table-column>
          <el-table-column label="更新" width="70">
            <template #default="{ row }">{{ row.updates }}</template>
          </el-table-column>
        </el-table>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.period-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.point-list {
  margin: 0;
  padding-left: 20px;
  line-height: 1.9;
}
.rank-badge {
  font-weight: 600;
}
.rank-top {
  color: var(--el-color-warning, #e6a23c);
}
.ai-box {
  margin-top: 12px;
  padding: 10px 12px;
  background: var(--el-fill-color-lighter, #fafafa);
  border-left: 3px solid var(--el-color-success-light-5, #b3d8a8);
  line-height: 1.8;
}
:deep(.el-table__row) {
  cursor: pointer;
}
</style>
