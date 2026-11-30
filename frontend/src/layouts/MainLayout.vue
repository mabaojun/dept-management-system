<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowDown,
  Collection,
  DataAnalysis,
  Document,
  Lock,
  MagicStick,
  Odometer,
  Setting,
  SwitchButton,
  Tickets,
  TrendCharts,
  User,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { changePassword } from '@/api'
import { useIsMobile } from '@/composables/useIsMobile'
import AiSettingsDialog from '@/components/AiSettingsDialog.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const { isMobile } = useIsMobile()

// 手机端侧边栏抽屉
const drawerVisible = ref(false)

const menuItems = [
  { index: '/dashboard', title: '数据总览', icon: Odometer },
  { index: '/tasks', title: '任务管理', icon: Tickets },
  { index: '/worklogs', title: '工作日志', icon: Document },
  { index: '/analysis', title: '绩效分析', icon: DataAnalysis },
  { index: '/kpi', title: '效能 KPI', icon: TrendCharts, adminOnly: true },
  { index: '/knowledge', title: '知识库', icon: Collection },
  { index: '/users', title: '成员管理', icon: User, managerOnly: true },
  { index: '/settings', title: '系统设置', icon: Setting, adminOnly: true },
]

const visibleItems = menuItems.filter(
  (i) =>
    (!i.managerOnly || auth.isManager) &&
    (!i.adminOnly || auth.user?.role === 'admin'),
)

const roleLabel: Record<string, string> = {
  admin: '系统管理员',
  manager: '部门管理者',
  staff: '部门成员',
}

const pageTitle = computed(() => String(route.meta.title ?? ''))
const pageSubtitle = computed(() => String(route.meta.subtitle ?? ''))
const todayLabel = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  weekday: 'short',
}).format(new Date()).replace('周', ' 周')

// ── 修改密码 ──
const pwdVisible = ref(false)
const pwdForm = ref({ old_password: '', new_password: '', confirm: '' })
const pwdLoading = ref(false)

// ── 个人 AI 配置 ──
const aiVisible = ref(false)

function openPwdDialog() {
  pwdForm.value = { old_password: '', new_password: '', confirm: '' }
  pwdVisible.value = true
}

async function submitPwd() {
  const f = pwdForm.value
  if (!f.old_password || !f.new_password) return ElMessage.warning('请填写完整')
  if (f.new_password.length < 6) return ElMessage.warning('新密码至少 6 位')
  if (f.new_password !== f.confirm) return ElMessage.warning('两次输入的新密码不一致')
  pwdLoading.value = true
  try {
    await changePassword({ old_password: f.old_password, new_password: f.new_password })
    ElMessage.success('密码修改成功')
    pwdVisible.value = false
  } finally {
    pwdLoading.value = false
  }
}

function onCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'password') {
    openPwdDialog()
  } else if (cmd === 'ai') {
    aiVisible.value = true
  }
}

function onMenuSelect() {
  if (isMobile.value) drawerVisible.value = false
}
</script>

<template>
  <el-container class="app-shell">
    <!-- 桌面端固定侧边栏 -->
    <el-aside v-if="!isMobile" width="236px" class="sidebar">
      <div class="brand">
        <img class="brand-mark" src="/brand/avatar-128.png" alt="协同效能平台" />
        <div class="brand-text">
          <span class="brand-name">协同效能平台</span>
          <span class="brand-sub">中国联通 · 平阴分公司</span>
        </div>
      </div>

      <div class="nav-label">工作台</div>
      <el-menu
        :default-active="route.path"
        router
        class="sidebar-menu"
        @select="onMenuSelect"
      >
        <el-menu-item v-for="item in visibleItems" :key="item.index" :index="item.index">
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.title }}</span>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-foot">
        <div class="status-line"><span class="status-dot" />内部系统 · v0.7.1</div>
        <div class="foot-note">部门协同与效能管理</div>
      </div>
    </el-aside>

    <!-- 手机端抽屉侧边栏 -->
    <el-drawer v-if="isMobile" v-model="drawerVisible" direction="ltr" size="236px" :with-header="false">
      <div class="sidebar sidebar-mobile">
        <div class="brand">
          <img class="brand-mark" src="/brand/avatar-128.png" alt="协同效能平台" />
          <div class="brand-text">
            <span class="brand-name">协同效能平台</span>
            <span class="brand-sub">中国联通 · 平阴分公司</span>
          </div>
        </div>
        <div class="nav-label">工作台</div>
        <el-menu
          :default-active="route.path"
          router
          class="sidebar-menu"
          @select="onMenuSelect"
        >
          <el-menu-item v-for="item in visibleItems" :key="item.index" :index="item.index">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </el-menu-item>
        </el-menu>
        <div class="sidebar-foot">
          <div class="status-line"><span class="status-dot" />内部系统 · v0.7.1</div>
        </div>
      </div>
    </el-drawer>

    <el-container class="content-shell">
      <el-header height="60px" class="topbar">
        <div class="header-left">
          <button v-if="isMobile" class="burger" aria-label="打开导航" @click="drawerVisible = true">
            <span /><span /><span />
          </button>
          <div class="page-heading">
            <span class="page-title">{{ pageTitle }}</span>
            <span v-if="pageSubtitle" class="page-subtitle">{{ pageSubtitle }}</span>
          </div>
        </div>

        <div class="header-right">
          <span class="header-date">{{ todayLabel }}</span>
          <el-dropdown trigger="click" @command="onCommand">
            <span class="user-chip">
              <span class="avatar">{{ auth.user?.name?.slice(0, 1) }}</span>
              <span class="user-meta">
                <span class="user-name">{{ auth.user?.name }}</span>
                <span v-if="roleLabel[auth.user?.role ?? ''] !== auth.user?.name" class="user-role">
                  {{ roleLabel[auth.user?.role ?? ''] }}
                </span>
              </span>
              <el-icon class="chevron"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="ai" :icon="MagicStick">个人 AI 配置</el-dropdown-item>
                <el-dropdown-item command="password" :icon="Lock">修改密码</el-dropdown-item>
                <el-dropdown-item command="logout" :icon="SwitchButton" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>

    <el-dialog v-model="pwdVisible" title="修改密码" width="420px">
      <el-form label-width="80px">
        <el-form-item label="原密码">
          <el-input v-model="pwdForm.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="pwdForm.confirm" type="password" show-password @keyup.enter="submitPwd" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdVisible = false">取消</el-button>
        <el-button type="primary" :loading="pwdLoading" @click="submitPwd">确定</el-button>
      </template>
    </el-dialog>

    <!-- 个人 AI 配置（全员） -->
    <AiSettingsDialog v-model:visible="aiVisible" />
  </el-container>
</template>

<style scoped>
.app-shell {
  height: 100vh;
  background: var(--app-bg);
}

/* ── 侧边栏 ── */
.sidebar {
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #0b1220 0%, #0d1728 100%);
  border-right: 1px solid #16233a;
  overflow: hidden;
}
.sidebar-mobile {
  height: 100%;
  border-right: none;
}
.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  height: 72px;
  padding: 0 18px;
  flex-shrink: 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}
.brand-mark {
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 8px;
  object-fit: cover;
  background: #ffffff;
  box-shadow: 0 0 0 1px rgba(148, 163, 184, 0.28);
}
.brand-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.brand-name {
  color: #f1f5f9;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.brand-sub {
  color: #64748b;
  font-size: 10.5px;
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.nav-label {
  padding: 18px 20px 8px;
  color: #64748b;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  flex-shrink: 0;
}
.sidebar-menu {
  --el-menu-bg-color: transparent;
  --el-menu-text-color: #94a3b8;
  --el-menu-hover-bg-color: rgba(148, 163, 184, 0.08);
  --el-menu-active-color: #e2e8f0;
  border-right: none;
  padding: 0 10px;
  flex: 1;
  overflow-y: auto;
}
.sidebar-menu :deep(.el-menu-item) {
  position: relative;
  height: 42px;
  line-height: 42px;
  margin: 2px 0;
  padding: 0 12px !important;
  border-radius: 8px;
  color: #94a3b8;
  font-size: 13px;
}
.sidebar-menu :deep(.el-menu-item .el-icon) {
  color: #64748b;
  margin-right: 10px;
  font-size: 17px;
  transition: color 0.15s ease;
}
.sidebar-menu :deep(.el-menu-item:hover) {
  background: rgba(148, 163, 184, 0.08);
  color: #e2e8f0;
}
.sidebar-menu :deep(.el-menu-item:hover .el-icon) {
  color: #cbd5e1;
}
.sidebar-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(37, 99, 235, 0.22), rgba(37, 99, 235, 0.06));
  color: #f1f5f9;
  font-weight: 500;
}
.sidebar-menu :deep(.el-menu-item.is-active .el-icon) {
  color: #38bdf8;
}
.sidebar-menu :deep(.el-menu-item.is-active)::before {
  content: '';
  position: absolute;
  left: 0;
  top: 11px;
  bottom: 11px;
  width: 2px;
  border-radius: 2px;
  background: #38bdf8;
}
.sidebar-foot {
  padding: 14px 18px 18px;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
  flex-shrink: 0;
}
.status-line {
  display: flex;
  align-items: center;
  gap: 7px;
  color: #64748b;
  font-size: 11px;
  letter-spacing: 0.02em;
}
.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #38bdf8;
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}
.foot-note {
  margin-top: 6px;
  color: #5b6b82;
  font-size: 10.5px;
}

/* ── 右侧内容区 ── */
.content-shell {
  min-width: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
}
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 24px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--app-border);
  flex-shrink: 0;
  z-index: 10;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.burger {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  width: 32px;
  height: 32px;
  padding: 7px;
  border: none;
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  flex-shrink: 0;
}
.burger span {
  display: block;
  width: 100%;
  height: 1.5px;
  border-radius: 2px;
  background: var(--app-text-2);
}
.burger:hover {
  background: var(--app-surface-2);
}
.page-heading {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  padding-left: 10px;
  border-left: 2px solid var(--app-primary);
}
.page-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--app-text);
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.page-subtitle {
  font-size: 11px;
  color: var(--app-muted);
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
}
.header-date {
  color: var(--app-muted);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  padding-right: 16px;
  border-right: 1px solid var(--app-border);
}
.user-chip {
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  outline: none;
  padding: 4px 2px;
}
.avatar {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: #eff6ff;
  font-size: 13px;
  font-weight: 600;
  flex-shrink: 0;
}
.user-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  line-height: 1.2;
}
.user-name {
  color: var(--app-text);
  font-size: 12.5px;
  font-weight: 500;
}
.user-role {
  color: var(--app-muted);
  font-size: 10.5px;
}
.chevron {
  color: #94a3b8;
  font-size: 12px;
}
.main {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px 28px;
  background:
    radial-gradient(1200px 420px at 92% -8%, rgba(37, 99, 235, 0.05), transparent 62%),
    var(--app-bg);
}
:deep(.el-drawer__body) {
  padding: 0;
}

@media (max-width: 768px) {
  .topbar {
    padding: 0 14px;
  }
  .main {
    padding: 14px;
  }
  .header-date {
    display: none;
  }
  .page-subtitle {
    display: none;
  }
  .user-meta {
    display: none;
  }
  .page-heading {
    padding-left: 8px;
  }
}
</style>
