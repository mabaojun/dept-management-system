<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useIsMobile } from '@/composables/useIsMobile'
import {
  archiveTask,
  createTask,
  deleteTask,
  estimateDifficulty,
  getDifficultyScores,
  getTaskChanges,
  listTasks,
  listUsers,
  reopenTask,
  rescoreDifficulty,
  updateTask,
} from '@/api'
import type { DifficultyScoreOut, TaskChangeLogOut, TaskOut, UserOut } from '@/api/types'

const auth = useAuthStore()
const { isMobile } = useIsMobile()

const tasks = ref<TaskOut[]>([])
const users = ref<UserOut[]>([])
const loading = ref(false)

const filterStatus = ref('')
const filterAssignee = ref<number | undefined>()
const showArchived = ref(false)

const statusLabel: Record<string, string> = {
  todo: '待开始',
  in_progress: '进行中',
  done: '已完成',
  blocked: '阻塞',
}
const statusTag: Record<string, string> = {
  todo: 'info',
  in_progress: 'primary',
  done: 'success',
  blocked: 'danger',
}
const priorityLabel: Record<string, string> = { urgent: '紧急', high: '高', mid: '中', low: '低' }
const priorityTag: Record<string, string> = { urgent: 'danger', high: 'warning', mid: 'primary', low: 'info' }

// 创建/编辑对话框
const dialogVisible = ref(false)
const editing = ref<TaskOut | null>(null)
// 提交中锁定按钮：接口返回慢时连续点击会重复建任务
const submitting = ref(false)
const form = ref({
  title: '',
  description: '',
  assignee_id: undefined as number | undefined,
  collaborator_ids: [] as number[],
  priority: 'mid',
  due_date: '',
  difficulty_process: 3,
  difficulty_cross_dept: 3,
  difficulty_client: 3,
})
const estimating = ref(false)

const difficultyLabel: Record<number, string> = {
  1: '1 很简单',
  2: '2 较简单',
  3: '3 常规',
  4: '4 较复杂',
  5: '5 很复杂',
}
const difficultySourceLabel: Record<string, string> = {
  ai: 'AI 按进展核算',
  manual: '管理员手动调整',
  rule: '规则兜底',
  default: '未核算',
}

async function aiEstimate() {
  if (!form.value.title.trim()) return ElMessage.warning('请先填写任务标题')
  estimating.value = true
  try {
    const r = await estimateDifficulty({
      title: form.value.title.trim(),
      description: form.value.description,
      progress: editing.value?.progress,
      status: editing.value?.status,
    })
    form.value.difficulty_process = r.process
    form.value.difficulty_cross_dept = r.cross_dept
    form.value.difficulty_client = r.client
    ElMessage.success(r.reason || 'AI 已给出难度建议，可手动调整')
  } finally {
    estimating.value = false
  }
}

const userMap = computed(() => Object.fromEntries(users.value.map((u) => [u.id, u.name])))

// 本人或管理侧可维护进展/详情
function canEdit(task: TaskOut) {
  return !task.archived && (auth.isManager || task.assignee_id === auth.user?.id)
}

// ── 进展叙述 / 任务详情维护 + 改动记录 ──
const fieldLabel: Record<string, string> = {
  title: '标题',
  description: '任务详情',
  progress: '进展叙述',
  assignee_id: '负责人',
  priority: '优先级',
  status: '状态',
  due_date: '截止日期',
  difficulty_process: '流程复杂度',
  difficulty_cross_dept: '跨部门协作',
  difficulty_client: '客户协调难度',
}
const detailVisible = ref(false)
const detailTask = ref<TaskOut | null>(null)
const detailForm = ref({ status: '', description: '', progress: '' })
const detailChanges = ref<TaskChangeLogOut[]>([])
const detailScores = ref<DifficultyScoreOut[]>([])
const detailLoading = ref(false)
const rescoring = ref(false)

function openDetail(task: TaskOut) {
  detailTask.value = task
  detailForm.value = { status: task.status, description: task.description, progress: task.progress }
  detailVisible.value = true
  loadChanges(task.id)
  loadDifficultyScores(task.id)
}

async function loadChanges(taskId: number) {
  detailLoading.value = true
  try {
    detailChanges.value = await getTaskChanges(taskId)
  } finally {
    detailLoading.value = false
  }
}

async function loadDifficultyScores(taskId: number) {
  detailScores.value = await getDifficultyScores(taskId)
}

async function doRescore() {
  if (!detailTask.value) return
  rescoring.value = true
  try {
    const updated = await rescoreDifficulty(detailTask.value.id)
    detailTask.value = updated
    await loadDifficultyScores(updated.id)
    ElMessage.success('已按当前实际进展重新核算难度')
    reload()
  } finally {
    rescoring.value = false
  }
}

async function saveDetail() {
  if (!detailTask.value) return
  await updateTask(detailTask.value.id, {
    status: detailForm.value.status,
    description: detailForm.value.description,
    progress: detailForm.value.progress,
  })
  ElMessage.success('已保存，改动已记录')
  detailVisible.value = false
  reload()
}

async function reload() {
  loading.value = true
  try {
    tasks.value = await listTasks({
      status: filterStatus.value || undefined,
      assignee_id: auth.isManager ? filterAssignee.value : undefined,
      archived: showArchived.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = {
    title: '',
    description: '',
    // 成员只能给自己建任务，负责人固定为本人
    assignee_id: auth.isManager ? undefined : auth.user?.id,
    collaborator_ids: [],
    priority: 'mid',
    due_date: '',
    difficulty_process: 3,
    difficulty_cross_dept: 3,
    difficulty_client: 3,
  }
  dialogVisible.value = true
}

function openEdit(task: TaskOut) {
  editing.value = task
  form.value = {
    title: task.title,
    description: task.description,
    assignee_id: task.assignee_id,
    collaborator_ids: [],
    priority: task.priority,
    due_date: task.due_date ?? '',
    difficulty_process: task.difficulty_process ?? 3,
    difficulty_cross_dept: task.difficulty_cross_dept ?? 3,
    difficulty_client: task.difficulty_client ?? 3,
  }
  dialogVisible.value = true
}

async function submitForm() {
  if (submitting.value) return
  if (!form.value.title.trim()) return ElMessage.warning('请填写任务标题')
  if (!editing.value && !form.value.assignee_id) return ElMessage.warning('请选择负责人')
  const body: Record<string, unknown> = {
    title: form.value.title.trim(),
    description: form.value.description,
    collaborator_ids: form.value.collaborator_ids,
    priority: form.value.priority,
    due_date: form.value.due_date || null,
  }
  body.assignee_id = auth.isManager ? form.value.assignee_id : auth.user?.id
  // 难度仅管理侧可评，成员提交时不带难度字段
  if (auth.isManager) {
    body.difficulty_process = form.value.difficulty_process
    body.difficulty_cross_dept = form.value.difficulty_cross_dept
    body.difficulty_client = form.value.difficulty_client
  }
  submitting.value = true
  try {
    if (editing.value) {
      delete body.collaborator_ids
      await updateTask(editing.value.id, body)
      ElMessage.success('任务已更新')
    } else {
      const created = await createTask(body as never)
      const n = created.length
      ElMessage.success(n > 1 ? `任务已创建，负责人与协作人共生成 ${n} 条独立任务` : '任务已创建')
    }
    dialogVisible.value = false
    reload()
  } finally {
    submitting.value = false
  }
}

async function changeStatus(task: TaskOut, status: string) {
  await updateTask(task.id, { status })
  task.status = status
}

async function removeTask(task: TaskOut) {
  await ElMessageBox.confirm(`确认删除任务「${task.title}」？`, '提示', { type: 'warning' })
  await deleteTask(task.id)
  ElMessage.success('已删除')
  reload()
}

async function doArchive(task: TaskOut) {
  try {
    await ElMessageBox.confirm(
      `确认将任务「${task.title}」存档？存档后不在主清单显示，可在存档区查看或重新启用。`,
      '存档任务',
      { type: 'warning', confirmButtonText: '存档', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await archiveTask(task.id)
  ElMessage.success('任务已存档')
  reload()
}

async function doReopen(task: TaskOut) {
  try {
    await ElMessageBox.confirm(
      `确认重新启用任务「${task.title}」？任务将恢复为「待开始」并回到主清单。`,
      '重新启用',
      { type: 'info', confirmButtonText: '启用', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await reopenTask(task.id)
  ElMessage.success('任务已重新启用')
  reload()
}

onMounted(async () => {
  // 成员名单全员加载：协作人选择与负责人列显示均需要
  users.value = await listUsers()
  await reload()
})
</script>

<template>
  <div>
    <div class="toolbar">
      <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width: 140px" @change="reload">
        <el-option v-for="(label, key) in statusLabel" :key="key" :label="label" :value="key" />
      </el-select>
      <el-select
        v-if="auth.isManager"
        v-model="filterAssignee"
        placeholder="全部成员"
        clearable
        style="width: 140px"
        @change="reload"
      >
        <el-option v-for="u in users" :key="u.id" :label="u.name" :value="u.id" />
      </el-select>
      <el-switch v-model="showArchived" active-text="显示存档" @change="reload" />
      <div style="flex: 1" />
      <el-button type="primary" :icon="Plus" @click="openCreate">新建任务</el-button>
    </div>

    <div v-if="isMobile" v-loading="loading" class="task-list">
      <div v-for="task in tasks" :key="task.id" class="task-card">
        <div class="task-card-top">
          <span class="task-card-title">{{ task.title }}</span>
          <el-tag :type="(statusTag[task.status] as never)" size="small" effect="light">
            {{ statusLabel[task.status] }}
          </el-tag>
        </div>
        <div class="task-card-meta">
          <span>负责人 {{ userMap[task.assignee_id] ?? task.assignee_id }}</span>
          <span>优先级 {{ priorityLabel[task.priority] }}</span>
          <span v-if="task.due_date">截止 {{ task.due_date }}</span>
        </div>
        <p class="task-card-progress">{{ task.progress || '暂无进展' }}</p>
        <div class="task-card-actions">
          <el-button v-if="canEdit(task)" link type="primary" @click="openDetail(task)">更新进展</el-button>
          <el-button v-if="task.archived && auth.isManager" link type="warning" @click="doReopen(task)">重新启用</el-button>
          <el-button v-else-if="task.status === 'done' && auth.isManager" link type="primary" @click="doArchive(task)">存档</el-button>
          <el-button v-if="auth.isManager && !task.archived" link type="primary" @click="openEdit(task)">编辑</el-button>
          <el-button v-if="auth.isManager" link type="danger" @click="removeTask(task)">删除</el-button>
        </div>
      </div>
      <el-empty v-if="!tasks.length" description="暂无任务" />
    </div>

    <el-card v-else shadow="never">
      <el-table v-loading="loading" :data="tasks">
        <el-table-column prop="title" label="任务" min-width="220">
          <template #default="{ row }">
            <div style="font-weight: 600">{{ row.title }}</div>
            <div v-if="row.description" class="muted task-desc" :title="row.description">{{ row.description }}</div>
          </template>
        </el-table-column>
        <el-table-column label="负责人" width="110">
          <template #default="{ row }">{{ userMap[row.assignee_id] ?? row.assignee_id }}</template>
        </el-table-column>
        <el-table-column label="当前进展" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.progress">{{ row.progress }}</span>
            <span v-else class="muted">暂无进展</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="150">
          <template #default="{ row }">
            <el-tag v-if="row.archived" :type="statusTag[row.status] as never" size="small">
              {{ statusLabel[row.status] }}
            </el-tag>
            <el-select v-else :model-value="row.status" size="small" @change="(v: string) => changeStatus(row, v)">
              <el-option v-for="(label, key) in statusLabel" :key="key" :label="label" :value="key" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="优先级" width="90">
          <template #default="{ row }">
            <el-tag :type="priorityTag[row.priority] as never" effect="plain">{{ priorityLabel[row.priority] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="auth.isManager && !isMobile" label="难度" width="80">
          <template #default="{ row }">
            {{ ((row.difficulty_process + row.difficulty_cross_dept + row.difficulty_client) / 3).toFixed(1) }}
          </template>
        </el-table-column>
        <el-table-column prop="due_date" label="截止" width="110" />
        <el-table-column label="操作" width="220" :fixed="isMobile ? false : 'right'">
          <template #default="{ row }">
            <el-button v-if="canEdit(row)" link type="primary" @click="openDetail(row)">进展</el-button>
            <el-button v-if="row.archived && auth.isManager" link type="warning" @click="doReopen(row)">重新启用</el-button>
            <el-button v-else-if="row.status === 'done' && auth.isManager" link type="primary" @click="doArchive(row)">存档</el-button>
            <el-button v-if="auth.isManager && !row.archived" link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button v-if="auth.isManager" link type="danger" @click="removeTask(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 进展/详情维护 + 改动记录 -->
    <el-dialog
      v-model="detailVisible"
      :title="detailTask ? `任务进展 · ${detailTask.title}` : '任务进展'"
      width="640px"
      class="detail-dialog"
    >
      <el-form label-width="80px">
        <el-form-item label="状态">
          <el-radio-group v-model="detailForm.status">
            <el-radio-button v-for="(label, key) in statusLabel" :key="key" :value="key">{{ label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="当前进展">
          <el-input
            v-model="detailForm.progress"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="描述当前推进情况，例如：初稿已完成，等待客户反馈后修订。"
          />
        </el-form-item>
        <el-form-item label="任务详情">
          <el-input
            v-model="detailForm.description"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-word-limit
            placeholder="任务背景、要求、产出物等详细内容。"
          />
        </el-form-item>
        <el-form-item v-if="auth.isManager && detailTask" label="任务难度">
          <div>
            <el-tag size="small" effect="plain">流程 {{ detailTask.difficulty_process }}</el-tag>
            <el-tag size="small" effect="plain" style="margin-left: 6px">跨部门 {{ detailTask.difficulty_cross_dept }}</el-tag>
            <el-tag size="small" effect="plain" style="margin-left: 6px">客户协调 {{ detailTask.difficulty_client }}</el-tag>
            <el-button size="small" style="margin-left: 8px" :loading="rescoring" @click="doRescore">
              按当前进展重算
            </el-button>
            <div class="muted" style="font-size: 12px; line-height: 1.6; margin-top: 4px">
              来源：{{ difficultySourceLabel[detailTask.difficulty_source || 'default'] ?? detailTask.difficulty_source }}
              <template v-if="detailTask.difficulty_scored_at">
                ｜ 最近核算：{{ new Date(detailTask.difficulty_scored_at).toLocaleString('zh-CN') }}
              </template>
              <template v-if="detailTask.difficulty_reason">
                <br />依据：{{ detailTask.difficulty_reason }}
              </template>
            </div>
          </div>
        </el-form-item>
      </el-form>

      <el-divider content-position="left">难度核算历史（随实际进展多次核算）</el-divider>
      <div style="max-height: 220px; overflow: auto">
        <el-empty v-if="!detailScores.length" description="暂无核算记录" :image-size="50" />
        <el-timeline v-else style="padding-left: 4px">
          <el-timeline-item
            v-for="s in detailScores"
            :key="s.id"
            :timestamp="`${difficultySourceLabel[s.source] ?? s.source} · ${new Date(s.created_at).toLocaleString('zh-CN')}`"
            placement="top"
            :type="s.source === 'manual' ? 'warning' : 'success'"
          >
            <b>
              流程 {{ s.difficulty_process }} / 跨部门 {{ s.difficulty_cross_dept }} / 客户协调
              {{ s.difficulty_client }}
            </b>
            <span class="muted" style="font-size: 12px">（当时状态：{{ statusLabel[s.status] ?? s.status }}）</span>
            <div v-if="s.reason" class="muted" style="font-size: 12px; white-space: pre-wrap">{{ s.reason }}</div>
          </el-timeline-item>
        </el-timeline>
      </div>

      <el-divider content-position="left">改动记录</el-divider>
      <div v-loading="detailLoading" style="min-height: 60px; max-height: 260px; overflow: auto">
        <el-empty v-if="!detailLoading && !detailChanges.length" description="暂无改动记录" :image-size="60" />
        <el-timeline v-else style="padding-left: 4px">
          <el-timeline-item
            v-for="c in detailChanges"
            :key="c.id"
            :timestamp="`${c.user_name} · ${new Date(c.created_at).toLocaleString('zh-CN')}`"
            placement="top"
            type="primary"
          >
            <b>{{ fieldLabel[c.field] ?? c.field }}</b>
            <template v-if="c.field === 'status' || c.field === 'priority'">
              ：{{ c.old_value || '空' }} → {{ c.new_value || '空' }}
            </template>
            <template v-else>
              <div class="muted" style="font-size: 12px; white-space: pre-wrap">
                {{ c.old_value ? `旧：${c.old_value.slice(0, 80)}` : '旧：空' }}
              </div>
              <div style="font-size: 12px; white-space: pre-wrap">
                {{ c.new_value ? `新：${c.new_value.slice(0, 120)}` : '新：空' }}
              </div>
            </template>
          </el-timeline-item>
        </el-timeline>
      </div>

      <template #footer>
        <el-button @click="detailVisible = false">取消</el-button>
        <el-button type="primary" @click="saveDetail">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑任务' : '新建任务'" width="520px">
      <el-form label-width="80px">
        <el-form-item label="标题">
          <el-input v-model="form.title" maxlength="100" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="负责人">
          <el-select
            v-if="auth.isManager"
            v-model="form.assignee_id"
            placeholder="选择成员"
            style="width: 100%"
          >
            <el-option v-for="u in users" :key="u.id" :label="u.name" :value="u.id" />
          </el-select>
          <el-input v-else :model-value="auth.user?.name" disabled />
        </el-form-item>
        <el-form-item label="协作人">
          <el-select
            v-model="form.collaborator_ids"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="可选，选择协作成员"
            style="width: 100%"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.name"
              :value="u.id"
              :disabled="u.id === form.assignee_id"
            />
          </el-select>
          <div class="muted" style="font-size: 12px; line-height: 1.5; margin-top: 4px">
            保存后将按负责人和每位协作人各生成一条内容相同的独立任务，各自单独跟进进展。
          </div>
        </el-form-item>
        <el-form-item label="优先级">
          <el-radio-group v-model="form.priority">
            <el-radio-button v-for="(label, key) in priorityLabel" :key="key" :value="key">{{ label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="auth.isManager" label="任务难度">
          <div class="difficulty-row">
            <el-select v-model="form.difficulty_process" style="width: 108px">
              <el-option v-for="(label, key) in difficultyLabel" :key="key" :label="label" :value="Number(key)" />
            </el-select>
            <el-select v-model="form.difficulty_cross_dept" style="width: 108px">
              <el-option v-for="(label, key) in difficultyLabel" :key="key" :label="label" :value="Number(key)" />
            </el-select>
            <el-select v-model="form.difficulty_client" style="width: 108px">
              <el-option v-for="(label, key) in difficultyLabel" :key="key" :label="label" :value="Number(key)" />
            </el-select>
            <el-button :loading="estimating" @click="aiEstimate">AI 评估</el-button>
          </div>
          <div class="muted" style="font-size: 12px; line-height: 1.5; margin-top: 4px">
            依次为流程复杂度 / 跨部门协作 / 客户协调难度（1-5 分），用于效能评定加权；AI 评估后请人工确认。
          </div>
        </el-form-item>
        <el-form-item label="截止日期">
          <el-date-picker v-model="form.due_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
:deep(.detail-dialog .el-dialog__body) {
  max-height: 62vh;
  overflow-y: auto;
  padding-right: 16px;
}
.task-desc {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.task-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.task-card {
  background: var(--app-surface);
  border: 1px solid var(--app-border);
  border-radius: 10px;
  padding: 14px;
  box-shadow: var(--app-shadow-sm);
}
.task-card-top {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.task-card-title {
  flex: 1;
  min-width: 0;
  color: var(--app-text);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.55;
  word-break: break-word;
}
.task-card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: 8px;
  color: var(--app-muted);
  font-size: 11.5px;
}
.task-card-progress {
  margin: 10px 0 0;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--app-surface-2);
  color: var(--app-text-2);
  font-size: 12px;
  line-height: 1.6;
  word-break: break-word;
}
.task-card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid var(--app-border);
}
.difficulty-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
</style>
