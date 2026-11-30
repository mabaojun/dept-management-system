<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const form = ref({ username: '', password: '' })
const loading = ref(false)

async function submit() {
  if (!form.value.username || !form.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.login(form.value.username, form.value.password)
    router.push('/dashboard')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="grid-overlay" aria-hidden="true" />
    <div class="ambient ambient-a" aria-hidden="true" />
    <div class="ambient ambient-b" aria-hidden="true" />

    <div class="login-shell">
      <section class="brand-panel">
        <div class="brand-top">
          <img class="brand-mark" src="/brand/avatar-128.png" alt="协同效能平台" />
          <div class="brand-id">
            <span class="brand-org">中国联通 · 平阴分公司</span>
            <span class="brand-dept">部门协同效能管理平台</span>
          </div>
        </div>

        <div class="brand-copy">
          <p class="eyebrow">DEPARTMENT COLLABORATION &amp; PERFORMANCE</p>
          <h1>以过程数据<br />支撑部门管理</h1>
          <p class="lede">
            覆盖任务、日志、绩效与知识沉淀，形成可追溯、可复核的部门协同工作台。
          </p>
        </div>

        <ul class="capability-list">
          <li>
            <span class="cap-no">01</span>
            <div>
              <b>任务全生命周期</b>
              <p>指派、协作、进展与归档统一管理</p>
            </div>
          </li>
          <li>
            <span class="cap-no">02</span>
            <div>
              <b>过程数据留痕</b>
              <p>字段级变更与难度核算历史可回溯</p>
            </div>
          </li>
          <li>
            <span class="cap-no">03</span>
            <div>
              <b>效能与知识</b>
              <p>KPI 度量、绩效参考与知识沉淀</p>
            </div>
          </li>
        </ul>

        <div class="brand-foot">
          <span>内部管理系统 · v0.7.1</span>
          <span>数据仅限部门内部使用</span>
        </div>
      </section>

      <section class="form-panel">
        <div class="form-head">
          <p class="eyebrow">SECURE ACCESS</p>
          <h2>登录</h2>
          <p class="form-sub">使用部门账号进入工作台</p>
        </div>

        <el-form @submit.prevent="submit">
          <el-form-item>
            <el-input
              v-model="form.username"
              placeholder="用户名"
              size="large"
              :prefix-icon="User"
              autocomplete="username"
              aria-label="用户名"
              autofocus
            />
          </el-form-item>
          <el-form-item>
            <el-input
              v-model="form.password"
              type="password"
              placeholder="密码"
              size="large"
              :prefix-icon="Lock"
              show-password
              autocomplete="current-password"
              aria-label="密码"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-button class="login-btn" size="large" :loading="loading" native-type="submit">
            登 录
          </el-button>
        </el-form>

        <div class="form-foot">
          <span>账号由部门管理员统一分配</span>
          <span class="form-version">v0.7.1</span>
        </div>
      </section>
    </div>

    <p class="copyright">中国联通平阴分公司 · 部门协同效能管理平台</p>
  </div>
</template>

<style scoped>
.login-page {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  min-height: 100dvh;
  padding: 40px 32px;
  overflow: hidden;
  background: #070c17;
}

/* 细网格背景，低对比，不抢内容 */
.grid-overlay {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.055) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(ellipse at 50% 45%, #000 0%, transparent 78%);
  -webkit-mask-image: radial-gradient(ellipse at 50% 45%, #000 0%, transparent 78%);
  pointer-events: none;
}
.ambient {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  pointer-events: none;
}
.ambient-a {
  top: -160px;
  right: 4%;
  width: 520px;
  height: 520px;
  background: rgba(37, 99, 235, 0.18);
}
.ambient-b {
  bottom: -220px;
  left: 6%;
  width: 520px;
  height: 520px;
  background: rgba(8, 145, 178, 0.12);
}

.login-shell {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(380px, 0.9fr);
  align-items: center;
  gap: 64px;
  width: 100%;
  max-width: 1120px;
}

/* ── 左侧品牌区 ── */
.brand-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  color: #e2e8f0;
}
.brand-top {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 64px;
}
.brand-mark {
  width: 42px;
  height: 42px;
  flex-shrink: 0;
  border-radius: 10px;
  object-fit: cover;
  background: #ffffff;
  box-shadow: 0 0 0 1px rgba(148, 163, 184, 0.24);
}
.brand-id {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.brand-org {
  color: #94a3b8;
  font-size: 11.5px;
  letter-spacing: 0.08em;
}
.brand-dept {
  color: #e2e8f0;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.eyebrow {
  margin: 0;
  color: #64748b;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}
.brand-copy h1 {
  margin: 14px 0 18px;
  color: #f8fafc;
  font-size: 40px;
  line-height: 1.34;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.lede {
  max-width: 460px;
  margin: 0;
  color: #94a3b8;
  font-size: 14px;
  line-height: 1.9;
}
.capability-list {
  display: grid;
  gap: 18px;
  margin: 48px 0 0;
  padding: 0;
  list-style: none;
}
.capability-list li {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}
.cap-no {
  padding-top: 1px;
  color: #38bdf8;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.08em;
}
.capability-list b {
  display: block;
  color: #cbd5e1;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 4px;
}
.capability-list p {
  margin: 0;
  color: #94a3b8;
  font-size: 12px;
  line-height: 1.6;
}
.brand-foot {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-top: 72px;
  padding-top: 18px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  color: #64748b;
  font-size: 11px;
}

/* ── 右侧登录卡 ── */
.form-panel {
  background: #ffffff;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 16px;
  padding: 40px 40px 28px;
  box-shadow: 0 24px 80px rgba(2, 6, 23, 0.45);
}
.form-head {
  margin-bottom: 28px;
}
.form-head .eyebrow {
  color: #2563eb;
}
.form-head h2 {
  margin: 10px 0 6px;
  color: #0f172a;
  font-size: 26px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.form-sub {
  margin: 0;
  color: #64748b;
  font-size: 13px;
}
.form-panel :deep(.el-form-item) {
  margin-bottom: 18px;
}
.form-panel :deep(.el-input__wrapper) {
  padding: 2px 14px;
  background: #f8fafc;
  box-shadow: 0 0 0 1px #e2e8f0 inset;
}
.form-panel :deep(.el-input__wrapper.is-focus) {
  background: #ffffff;
  box-shadow: 0 0 0 1px #2563eb inset;
}
.form-panel :deep(.el-input__inner) {
  height: 42px;
  color: #0f172a;
}
.form-panel :deep(.el-input__prefix) {
  color: #94a3b8;
}
.login-btn {
  width: 100%;
  height: 44px;
  margin-top: 6px;
  border: none;
  border-radius: 8px;
  background: #2563eb;
  color: #ffffff;
  font-size: 14px;
  font-weight: 500;
  letter-spacing: 0.12em;
  transition: background 0.15s ease;
}
.login-btn:hover,
.login-btn:focus {
  background: #1d4ed8;
  color: #ffffff;
}
.form-foot {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 26px;
  padding-top: 16px;
  border-top: 1px solid #eef2f7;
  color: #64748b;
  font-size: 11px;
}
.form-version {
  font-variant-numeric: tabular-nums;
}
.copyright {
  position: absolute;
  bottom: 18px;
  left: 0;
  right: 0;
  z-index: 1;
  margin: 0;
  text-align: center;
  color: #64748b;
  font-size: 10.5px;
  letter-spacing: 0.02em;
}

/* ── 窄屏 ── */
@media (max-width: 960px) {
  .login-shell {
    grid-template-columns: minmax(0, 1fr);
    gap: 26px;
    max-width: 460px;
  }
  .brand-panel {
    align-items: flex-start;
  }
  .brand-top {
    margin-bottom: 0;
  }
  .brand-copy,
  .capability-list,
  .brand-foot {
    display: none;
  }
  .form-panel {
    padding: 32px 26px 24px;
  }
  .copyright {
    display: none;
  }
}
@media (max-width: 480px) {
  .login-page {
    padding: 24px 16px;
  }
  .brand-mark {
    width: 34px;
    height: 34px;
  }
  .brand-dept {
    font-size: 13px;
  }
  .form-panel {
    padding: 26px 20px 20px;
  }
  .form-head h2 {
    font-size: 23px;
  }
}
</style>
