<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type UploadFile, type UploadUserFile } from 'element-plus'
import { Collection, ChatDotRound, Plus, Position, RefreshRight, Star, StarFilled, Delete, Edit, Download } from '@element-plus/icons-vue'
import {
  askKnowledge,
  createKnowledge,
  deleteKnowledge,
  downloadKnowledgeFile,
  getKnowledge,
  listKnowledge,
  pinKnowledge,
  reindexKnowledge,
  updateKnowledge,
} from '@/api'
import type { KnowledgeItemOut } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { useIsMobile } from '@/composables/useIsMobile'

const auth = useAuthStore()
const { isMobile } = useIsMobile()
const isAdmin = computed(() => auth.user?.role === 'admin')

// 固定分类（与后端枚举一致）
const CATEGORIES = ['政策', '产品方案', '项目', '流程', '通知', '其他']
const categoryType: Record<string, string> = {
  政策: 'warning',
  产品方案: 'success',
  项目: 'primary',
  流程: 'info',
  通知: 'danger',
  其他: 'info',
}
const ALLOWED_EXTS = ['.pdf', '.docx', '.xlsx', '.xls', '.pptx', '.ppt', '.txt', '.md', '.png', '.jpg', '.jpeg', '.gif', '.webp']

// ── 知识列表 ──
const activeTab = ref('list')
const loading = ref(false)
const items = ref<KnowledgeItemOut[]>([])
const total = ref(0)
const query = reactive({ q: '', category: '', page: 1, page_size: 10 })

async function reload() {
  loading.value = true
  try {
    const res = await listKnowledge({
      q: query.q || undefined,
      category: query.category || undefined,
      page: query.page,
      page_size: query.page_size,
    })
    items.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function onSearch() {
  query.page = 1
  reload()
}

const indexLabel: Record<string, { text: string; type: string }> = {
  ai: { text: 'AI 已索引', type: 'success' },
  rule: { text: '规则索引', type: 'info' },
  '': { text: '未索引', type: 'warning' },
}

// ── 详情抽屉 ──
const detailVisible = ref(false)
const detail = ref<KnowledgeItemOut | null>(null)

async function openDetail(id: number) {
  detail.value = await getKnowledge(id)
  detailVisible.value = true
}

function fmtSize(size: number) {
  return size > 1024 * 1024 ? `${(size / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(size / 1024)} KB`
}

// ── 收集 / 编辑 ──
const dialogVisible = ref(false)
const saving = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ title: '', category: '', content: '' })
const fileList = ref<UploadUserFile[]>([])

function openCreate() {
  editingId.value = null
  form.title = ''
  form.category = ''
  form.content = ''
  fileList.value = []
  dialogVisible.value = true
}

function openEdit(item: KnowledgeItemOut) {
  editingId.value = item.id
  form.title = item.title
  form.category = item.category
  form.content = item.content
  fileList.value = []
  dialogVisible.value = true
}

function onFileChange(file: UploadFile) {
  const name = file.name.toLowerCase()
  const ext = name.slice(name.lastIndexOf('.'))
  if (!ALLOWED_EXTS.includes(ext)) {
    ElMessage.warning(`「${file.name}」不是支持的类型`)
    fileList.value = fileList.value.filter((f) => f.uid !== file.uid)
    return
  }
  if ((file.size ?? 0) > 10 * 1024 * 1024) {
    ElMessage.warning(`「${file.name}」超过 10MB 限制`)
    fileList.value = fileList.value.filter((f) => f.uid !== file.uid)
  }
}

async function submit() {
  if (!form.title.trim()) return ElMessage.warning('请填写标题')
  if (!form.category) return ElMessage.warning('请选择分类')
  saving.value = true
  try {
    if (editingId.value) {
      await updateKnowledge(editingId.value, {
        title: form.title.trim(),
        category: form.category,
        content: form.content,
      })
      ElMessage.success('知识条目已更新')
    } else {
      const fd = new FormData()
      fd.append('title', form.title.trim())
      fd.append('category', form.category)
      fd.append('content', form.content)
      for (const f of fileList.value) {
        if (f.raw) fd.append('files', f.raw)
      }
      const created = await createKnowledge(fd)
      ElMessage.success(created.index_kind ? '已入库并建立索引' : '已入库，索引稍后可重建')
    }
    dialogVisible.value = false
    await reload()
  } finally {
    saving.value = false
  }
}

// ── 管理员操作 ──
async function onPin(item: KnowledgeItemOut) {
  await pinKnowledge(item.id, !item.pinned)
  ElMessage.success(item.pinned ? '已取消置顶' : '已设为首页置顶')
  await reload()
  if (detail.value?.id === item.id) detail.value.pinned = !item.pinned
}

async function onReindex(item: KnowledgeItemOut) {
  const updated = await reindexKnowledge(item.id)
  ElMessage.success(`索引完成（${updated.index_kind === 'ai' ? 'AI 索引' : '规则索引'}）`)
  await reload()
  if (detail.value?.id === item.id) detail.value = updated
}

async function onDelete(item: KnowledgeItemOut) {
  await ElMessageBox.confirm(`确定删除知识条目「${item.title}」？附件也会一并删除。`, '删除确认', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消',
  })
  await deleteKnowledge(item.id)
  ElMessage.success('已删除')
  detailVisible.value = false
  await reload()
}

// ── 知识问答 ──
interface ChatMsg {
  role: 'user' | 'ai'
  text: string
  references?: { id: number; title: string }[]
}
const messages = ref<ChatMsg[]>([])
const question = ref('')
const asking = ref(false)

async function ask() {
  const q = question.value.trim()
  if (!q) return ElMessage.warning('请输入问题')
  question.value = ''
  messages.value.push({ role: 'user', text: q })
  asking.value = true
  try {
    const res = await askKnowledge(q)
    messages.value.push({ role: 'ai', text: res.answer, references: res.references })
  } catch {
    messages.value.push({ role: 'ai', text: '本次问答未返回结果，请稍后重试。' })
  } finally {
    asking.value = false
  }
}

/** 把答案里的 [1][2] 切成 文本 + 引用标记，便于渲染可点击 chips */
function parseAnswer(text: string) {
  return text.split(/(\[\d+\])/g).filter(Boolean)
}
function isRef(part: string) {
  return /^\[\d+\]$/.test(part)
}
function refOf(msg: ChatMsg, part: string) {
  const idx = Number(part.slice(1, -1)) - 1
  return msg.references?.[idx]
}
function onRefClick(msg: ChatMsg, part: string) {
  const refItem = refOf(msg, part)
  if (refItem) openDetail(refItem.id)
}

onMounted(reload)
</script>

<template>
  <div>
    <el-tabs v-model="activeTab">
      <el-tab-pane name="list">
        <template #label>
          <span style="display: inline-flex; align-items: center; gap: 4px">
            <el-icon><Collection /></el-icon> 知识清单
          </span>
        </template>

        <div class="toolbar">
          <el-input
            v-model="query.q"
            placeholder="搜索标题、摘要或关键词"
            clearable
            class="knowledge-search"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-select v-model="query.category" placeholder="全部分类" clearable style="width: 140px" @change="onSearch">
            <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
          </el-select>
          <div style="flex: 1" />
          <el-button type="primary" :icon="Plus" @click="openCreate">新增知识</el-button>
        </div>

        <div v-if="isMobile" v-loading="loading" class="knowledge-list">
          <div
            v-for="item in items"
            :key="item.id"
            class="knowledge-card"
            @click="openDetail(item.id)"
          >
            <div class="knowledge-card-top">
              <span class="knowledge-card-title">
                <el-icon v-if="item.pinned" color="#2563eb" style="vertical-align: -2px"><StarFilled /></el-icon>
                {{ item.title }}
              </span>
              <el-tag size="small" :type="categoryType[item.category] ?? 'info'" effect="plain">{{ item.category }}</el-tag>
            </div>
            <p class="knowledge-card-summary">{{ item.summary || '暂无摘要' }}</p>
            <div class="knowledge-card-meta">
              <span>{{ item.creator_name }}</span>
              <span>{{ item.created_at.slice(0, 10) }}</span>
              <span>{{ item.files.length }} 个附件</span>
              <el-tag size="small" :type="indexLabel[item.index_kind]?.type ?? 'warning'" effect="plain">
                {{ indexLabel[item.index_kind]?.text ?? '未索引' }}
              </el-tag>
            </div>
          </div>
          <el-empty v-if="!items.length" description="暂无知识条目，点击「新增知识」开始沉淀。" />
        </div>

        <el-card v-else shadow="never" class="page-card">
          <el-table v-loading="loading" :data="items" @row-click="(row: KnowledgeItemOut) => openDetail(row.id)">
            <el-table-column label="知识条目" min-width="240">
              <template #header>标题</template>
              <template #default="{ row }">
                <span style="cursor: pointer; font-weight: 500">
                  <el-icon v-if="row.pinned" color="#2563eb" style="vertical-align: -2px"><StarFilled /></el-icon>
                  {{ row.title }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="分类" width="100">
              <template #default="{ row }">
                <el-tag size="small" :type="categoryType[row.category] ?? 'info'" effect="plain">{{ row.category }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="摘要" min-width="260" show-overflow-tooltip>
              <template #default="{ row }">{{ row.summary || '—' }}</template>
            </el-table-column>
            <el-table-column label="附件" width="64" align="center">
              <template #default="{ row }">{{ row.files.length || '—' }}</template>
            </el-table-column>
            <el-table-column label="收集人" width="100" prop="creator_name" />
            <el-table-column label="索引" width="96">
              <template #default="{ row }">
                <el-tag size="small" :type="indexLabel[row.index_kind]?.type ?? 'warning'" effect="plain">
                  {{ indexLabel[row.index_kind]?.text ?? '未索引' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="收集时间" width="110">
              <template #default="{ row }">{{ row.created_at.slice(0, 10) }}</template>
            </el-table-column>
            <el-table-column v-if="isAdmin" label="操作" width="200" :fixed="isMobile ? false : 'right'">
              <template #default="{ row }">
                <el-button link type="primary" :icon="Edit" @click.stop="openEdit(row)">编辑</el-button>
                <el-button link :type="row.pinned ? 'warning' : 'primary'" :icon="row.pinned ? StarFilled : Star" @click.stop="onPin(row)">
                  {{ row.pinned ? '取下' : '置顶' }}
                </el-button>
                <el-dropdown trigger="click" @command="(cmd: string) => (cmd === 'del' ? onDelete(row) : onReindex(row))">
                  <el-button link type="primary" @click.stop>更多</el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="reindex" :icon="RefreshRight">重建索引</el-dropdown-item>
                      <el-dropdown-item command="del" :icon="Delete">删除</el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </template>
            </el-table-column>
            <template #empty>
              <el-empty description="暂无知识条目，点击「新增知识」开始沉淀。" />
            </template>
          </el-table>
        </el-card>

        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          :total="total"
          layout="total, prev, pager, next"
          class="knowledge-pagination"
          @current-change="reload"
        />
      </el-tab-pane>

      <el-tab-pane name="ask">
        <template #label>
          <span style="display: inline-flex; align-items: center; gap: 4px">
            <el-icon><ChatDotRound /></el-icon> 知识问答
          </span>
        </template>

        <el-card shadow="never" class="page-card ask-card">
          <div class="chat-area">
            <div v-if="messages.length === 0" class="ask-empty">
              <div class="ask-empty-mark">
                <el-icon :size="22"><ChatDotRound /></el-icon>
              </div>
              <p class="ask-empty-title">知识问答</p>
              <p class="ask-empty-desc">基于知识库内容提问，回答将附带引用来源。</p>
            </div>
            <div v-for="(m, i) in messages" :key="i" class="chat-msg" :class="m.role">
              <div class="bubble">
                <template v-for="(part, j) in parseAnswer(m.text)" :key="j">
                  <el-tag
                    v-if="isRef(part) && refOf(m, part)"
                    size="small"
                    class="ref-chip"
                    effect="plain"
                    @click="onRefClick(m, part)"
                  >
                    {{ part }}
                  </el-tag>
                  <template v-else>{{ part }}</template>
                </template>
                <div v-if="m.references?.length" class="ref-list">
                  <el-tag
                    v-for="r in m.references"
                    :key="r.id"
                    size="small"
                    effect="plain"
                    class="ref-chip"
                    @click="openDetail(r.id)"
                  >
                    {{ r.title }}
                  </el-tag>
                </div>
              </div>
            </div>
          </div>
          <div class="ask-bar">
            <el-input
              v-model="question"
              placeholder="输入问题（回车发送）"
              :disabled="asking"
              @keyup.enter="ask"
            />
            <el-button type="primary" :icon="Position" :loading="asking" @click="ask">发送</el-button>
          </div>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" size="480px" :title="detail?.title">
      <template v-if="detail">
        <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px">
          <el-tag :type="categoryType[detail.category] ?? 'info'" effect="plain">{{ detail.category }}</el-tag>
          <el-tag size="small" :type="indexLabel[detail.index_kind]?.type ?? 'warning'" effect="plain">
            {{ indexLabel[detail.index_kind]?.text ?? '未索引' }}
          </el-tag>
          <el-tag v-if="detail.pinned" size="small" type="warning" effect="plain">首页置顶</el-tag>
        </div>

        <template v-if="detail.summary">
          <h4 style="margin: 8px 0 4px">AI 摘要</h4>
          <p style="margin: 0 0 8px; line-height: 1.7">{{ detail.summary }}</p>
        </template>
        <div v-if="detail.keywords?.length" style="margin-bottom: 12px">
          <el-tag v-for="k in detail.keywords" :key="k" size="small" effect="plain" style="margin: 0 6px 6px 0">
            {{ k }}
          </el-tag>
        </div>
        <el-alert
          v-if="detail.suggested_category && detail.suggested_category !== detail.category"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 12px"
          :title="`AI 建议分类为「${detail.suggested_category}」，管理员可考虑调整。`"
        />

        <h4 style="margin: 8px 0 4px">正文</h4>
        <p style="white-space: pre-wrap; line-height: 1.8; margin: 0 0 16px">{{ detail.content || '（无正文）' }}</p>

        <h4 style="margin: 8px 0 8px">附件（{{ detail.files.length }}）</h4>
        <div v-for="f in detail.files" :key="f.id" class="file-row">
          <span class="file-name">{{ f.original_name }}</span>
          <span class="muted">{{ fmtSize(f.size) }}</span>
          <el-button link type="primary" :icon="Download" @click="downloadKnowledgeFile(f.id, f.original_name)">下载</el-button>
        </div>
        <p v-if="!detail.files.length" class="muted" style="margin: 0">没有附件</p>

        <p v-if="detail.files.length" class="muted" style="margin-top: 8px">
          注：pdf / docx / txt / md 附件内容可被 AI 索引，其他类型仅供下载。
        </p>

        <div v-if="isAdmin" style="margin-top: 20px; display: flex; gap: 8px; flex-wrap: wrap">
          <el-button :icon="Edit" @click="openEdit(detail)">编辑</el-button>
          <el-button :icon="detail.pinned ? StarFilled : Star" @click="onPin(detail)">
            {{ detail.pinned ? '取消置顶' : '设为首页置顶' }}
          </el-button>
          <el-button :icon="RefreshRight" @click="onReindex(detail)">重建索引</el-button>
          <el-button type="danger" :icon="Delete" @click="onDelete(detail)">删除</el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 收集 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑知识' : '新增知识'"
      width="560px"
    >
      <el-form label-width="80px">
        <el-form-item label="标题" required>
          <el-input v-model="form.title" placeholder="一句话说清这是啥，如：千兆宽带融合新政" maxlength="200" />
        </el-form-item>
        <el-form-item label="分类" required>
          <el-select v-model="form.category" placeholder="请选择分类" style="width: 100%">
            <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="正文">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="6"
            placeholder="记录时间、数字与关键要点，内容越具体，检索与问答效果越好。"
          />
        </el-form-item>
        <el-form-item v-if="!editingId" label="附件">
          <el-upload
            v-model:file-list="fileList"
            drag
            multiple
            :auto-upload="false"
            :limit="5"
            :on-change="onFileChange"
            accept=".pdf,.docx,.xlsx,.xls,.pptx,.ppt,.txt,.md,.png,.jpg,.jpeg,.gif,.webp"
            style="width: 100%"
          >
            <el-icon :size="32" color="#2563eb"><Plus /></el-icon>
            <div class="el-upload__text">拖文件到这里，或<em>点击选择</em></div>
            <template #tip>
              <div class="el-upload__tip muted">
                最多 5 个、单个 10MB；pdf / docx / txt / md 会被 AI 读取建档，其他类型仅供下载
              </div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item v-else label="附件">
          <span class="muted">编辑模式暂不支持增删附件（共 {{ items.find((i) => i.id === editingId)?.files.length ?? 0 }} 个）</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">
          {{ editingId ? '保存' : '入库' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
/* 问答卡片：撑满可用高度，聊天区滚动 */
.knowledge-search {
  width: 240px;
}
.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 12px;
}
.knowledge-card {
  background: var(--app-surface);
  border: 1px solid var(--app-border);
  border-radius: 10px;
  padding: 14px;
  box-shadow: var(--app-shadow-sm);
  cursor: pointer;
}
.knowledge-card-top {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.knowledge-card-title {
  flex: 1;
  min-width: 0;
  color: var(--app-text);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.55;
  word-break: break-word;
}
.knowledge-card-summary {
  margin: 8px 0 0;
  color: var(--app-text-2);
  font-size: 12px;
  line-height: 1.65;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.knowledge-card-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-top: 10px;
  color: var(--app-muted);
  font-size: 11px;
}
.knowledge-pagination {
  justify-content: flex-end;
}
.ask-card :deep(.el-card__body) {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 190px);
}
.chat-area {
  flex: 1;
  overflow-y: auto;
  padding: 4px 4px 12px;
  display: flex;
  flex-direction: column;
}
.ask-empty {
  margin: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 24px;
}
.ask-empty-mark {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: var(--el-color-primary-light-9);
  color: var(--app-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 14px;
}
.ask-empty-title {
  margin: 0;
  color: var(--app-text);
  font-size: 15px;
  font-weight: 600;
}
.ask-empty-desc {
  margin: 6px 0 0;
  color: var(--app-muted);
  font-size: 12.5px;
}
.chat-msg {
  display: flex;
  margin-bottom: 12px;
}
.chat-msg.user {
  justify-content: flex-end;
}
.chat-msg .bubble {
  max-width: 78%;
  padding: 10px 14px;
  border-radius: 14px;
  line-height: 1.7;
  font-size: 14px;
}
.chat-msg.user .bubble {
  background: #2563eb;
  color: #fff;
  border-bottom-right-radius: 4px;
}
.chat-msg.ai .bubble {
  background: var(--app-surface-2);
  color: var(--app-text);
  border: 1px solid var(--app-border);
  border-bottom-left-radius: 4px;
}
.ref-chip {
  cursor: pointer;
  margin: 0 4px;
}
.ref-list {
  margin-top: 8px;
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.ask-bar {
  display: flex;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--app-border);
}
.file-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  background: var(--app-surface-2);
  border: 1px solid var(--app-border);
  border-radius: 8px;
  margin-bottom: 8px;
}
.file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
:deep(.el-table .el-table__row) {
  cursor: pointer;
}
@media (max-width: 768px) {
  .knowledge-search {
    width: 100%;
  }
  .knowledge-pagination {
    justify-content: center;
  }
}
</style>
