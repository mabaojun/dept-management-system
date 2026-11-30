<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getAiConfig, testAiConfig, updateAiConfig } from '@/api'
import type { AiConfigOut } from '@/api/types'

const config = ref<AiConfigOut | null>(null)
const loading = ref(false)
const saving = ref(false)
const testing = ref(false)

const form = ref({ base_url: '', model: '', api_key: '' })

async function reload() {
  loading.value = true
  try {
    config.value = await getAiConfig()
    form.value = {
      base_url: config.value.base_url,
      model: config.value.model,
      api_key: '',
    }
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!form.value.base_url.trim() || !form.value.model.trim()) {
    return ElMessage.warning('Base URL 和模型名称不能为空')
  }
  saving.value = true
  try {
    // api_key 留空 = 保持不变
    const body: Record<string, string> = {
      base_url: form.value.base_url.trim(),
      model: form.value.model.trim(),
    }
    if (form.value.api_key) body.api_key = form.value.api_key.trim()
    config.value = await updateAiConfig(body)
    ElMessage.success('配置已保存')
    form.value.api_key = ''
  } finally {
    saving.value = false
  }
}

async function test() {
  testing.value = true
  try {
    const r = await testAiConfig()
    ElMessage.success(`连接成功，模型回复：${r.reply}`)
  } finally {
    testing.value = false
  }
}

onMounted(reload)
</script>

<template>
  <div v-loading="loading">
    <el-row :gutter="16">
      <el-col :xs="24" :lg="16">
        <el-card shadow="never" class="page-card">
          <template #header>
            <div class="card-head">
              <span>AI 接口配置</span>
              <el-tag :type="config?.mock_mode ? 'info' : 'success'" effect="plain">
                {{ config?.mock_mode ? '演示模式（未配置密钥）' : `已连接 · 密钥尾号 ****${config?.api_key_tail}` }}
              </el-tag>
            </div>
          </template>

          <el-alert
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 18px"
            title="统一 AI 服务配置"
            description="兼容 OpenAI 协议的服务商（DeepSeek、通义千问、Kimi 等），系统配置优先于服务器 .env 默认值。"
          />

          <el-form label-width="90px" class="config-form">
            <el-form-item label="API 地址">
              <el-input v-model="form.base_url" placeholder="https://api.deepseek.com/v1" />
            </el-form-item>
            <el-form-item label="模型名称">
              <el-input v-model="form.model" placeholder="deepseek-chat" />
            </el-form-item>
            <el-form-item label="API Key">
              <el-input
                v-model="form.api_key"
                type="password"
                show-password
                :placeholder="config?.api_key_set ? `已配置（尾号 ****${config.api_key_tail}），留空保持不变` : '请输入密钥'"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
              <el-button :loading="testing" :disabled="config?.mock_mode" @click="test">测试连接</el-button>
            </el-form-item>
          </el-form>

          <p class="muted form-hint">
            未配置 API Key 时，AI 相关功能返回演示数据，系统其余功能不受影响。
          </p>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="8">
        <el-card shadow="never" class="page-card">
          <template #header>配置说明</template>

          <div class="status-grid">
            <div>
              <span>服务状态</span>
              <b>{{ config?.mock_mode ? '演示模式' : '已连接' }}</b>
            </div>
            <div>
              <span>密钥状态</span>
              <b>{{ config?.api_key_set ? '已配置' : '未配置' }}</b>
            </div>
          </div>

          <p class="note-label">生效顺序</p>
          <ul class="order-list">
            <li>
              <span class="order-no">1</span>
              <div><b>个人配置</b><p>成员自行绑定的地址、模型与密钥</p></div>
            </li>
            <li>
              <span class="order-no">2</span>
              <div><b>系统配置</b><p>本页保存的统一服务配置</p></div>
            </li>
            <li>
              <span class="order-no">3</span>
              <div><b>环境变量</b><p>服务器 .env 中的默认值</p></div>
            </li>
            <li>
              <span class="order-no">4</span>
              <div><b>演示数据</b><p>以上均无有效密钥时启用</p></div>
            </li>
          </ul>

          <p class="note-label">接入要求</p>
          <ul class="req-list">
            <li>兼容 OpenAI Chat Completions 协议</li>
            <li>API 地址填写至 <code>/v1</code> 为止</li>
            <li>模型名称需与服务商文档一致</li>
          </ul>

          <p class="muted note-foot">
            成员可在右上角「个人 AI 配置」中绑定个人密钥；未填写的字段自动沿用此处配置。
          </p>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.config-form {
  max-width: 620px;
}
.form-hint {
  margin: 4px 0 0;
  padding-left: 90px;
}
.status-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-bottom: 20px;
}
.status-grid > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: var(--app-surface-2);
}
.status-grid span {
  color: var(--app-muted);
  font-size: 11px;
}
.status-grid b {
  color: var(--app-text);
  font-size: 13px;
  font-weight: 600;
}
.note-label {
  margin: 0 0 10px;
  color: var(--app-text-2);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.order-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0 0 20px;
  padding: 0;
  list-style: none;
}
.order-list li {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.order-no {
  width: 18px;
  height: 18px;
  border-radius: 4px;
  background: var(--el-color-primary-light-9);
  color: var(--app-primary);
  font-size: 10.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}
.order-list b {
  display: block;
  color: var(--app-text);
  font-size: 12.5px;
  font-weight: 500;
}
.order-list p {
  margin: 2px 0 0;
  color: var(--app-muted);
  font-size: 11.5px;
  line-height: 1.5;
}
.req-list {
  margin: 0 0 18px;
  padding-left: 16px;
  color: var(--app-text-2);
  font-size: 12px;
  line-height: 1.9;
}
.req-list code {
  padding: 1px 4px;
  border-radius: 3px;
  background: var(--app-surface-2);
  border: 1px solid var(--app-border);
  font-size: 11px;
}
.note-foot {
  margin: 0;
  padding-top: 14px;
  border-top: 1px solid var(--app-border);
  line-height: 1.7;
}
</style>
