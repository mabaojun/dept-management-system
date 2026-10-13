<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getMyAiConfig, testMyAiConfig, updateMyAiConfig } from '@/api'
import type { MyAiConfigOut } from '@/api/types'

const visible = defineModel<boolean>('visible', { default: false })

const config = ref<MyAiConfigOut | null>(null)
const loading = ref(false)
const saving = ref(false)
const testing = ref(false)
const form = ref({ base_url: '', model: '', api_key: '' })

async function reload() {
  loading.value = true
  try {
    config.value = await getMyAiConfig()
    form.value = {
      base_url: config.value.personal_base_url,
      model: config.value.personal_model,
      api_key: '',
    }
  } finally {
    loading.value = false
  }
}

watch(visible, (v) => {
  if (v) reload()
})

async function save() {
  saving.value = true
  try {
    // 留空 = 清除该项，回退统一配置
    config.value = await updateMyAiConfig({
      base_url: form.value.base_url.trim(),
      model: form.value.model.trim(),
      ...(form.value.api_key.trim() ? { api_key: form.value.api_key.trim() } : {}),
    })
    ElMessage.success('已保存，个人配置立即生效')
    form.value.api_key = ''
    await reload()
  } finally {
    saving.value = false
  }
}

async function test() {
  testing.value = true
  try {
    const r = await testMyAiConfig()
    ElMessage.success(`连接成功，模型回复：${r.reply}`)
  } finally {
    testing.value = false
  }
}

async function clearPersonal() {
  config.value = await updateMyAiConfig({ api_key: '' })
  ElMessage.success('已清除个人密钥，回退统一配置')
  form.value.api_key = ''
}
</script>

<template>
  <el-dialog v-model="visible" title="我的 AI 配置" width="480px">
    <div v-loading="loading">
      <div style="margin-bottom: 12px; display: flex; align-items: center; gap: 8px">
        <el-tag v-if="config?.mock_mode" type="info" effect="plain">演示模式（没有可用密钥）</el-tag>
        <el-tag v-else-if="config?.using_personal" effect="plain">
          正在使用个人密钥 ****{{ config?.personal_api_key_tail }}
        </el-tag>
        <el-tag v-else type="success" effect="plain">正在使用统一配置的模型</el-tag>
      </div>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
        title="绑定自己的 API Key 后，你触发的 AI 功能（智能索引、知识问答、日志解析、绩效分析）将优先使用个人密钥；留空的项自动跟随管理员设置的统一配置。"
      />

      <el-form label-width="90px">
        <el-form-item label="API 地址">
          <el-input v-model="form.base_url" placeholder="留空跟随统一配置，如 https://api.deepseek.com/v1" />
        </el-form-item>
        <el-form-item label="模型名称">
          <el-input v-model="form.model" placeholder="留空跟随统一配置，如 deepseek-chat" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            :placeholder="
              config?.personal_api_key_set
                ? `已绑定（尾号 ****${config.personal_api_key_tail}），留空保持不变`
                : '粘贴你自己的密钥，留空则使用统一配置'
            "
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="save">保存</el-button>
          <el-button :loading="testing" :disabled="config?.mock_mode" @click="test">测试连接</el-button>
        </el-form-item>
      </el-form>

      <p class="muted" style="margin: 0">
        小贴士：个人密钥与统一配置的服务商不同时，请同时填写 API 地址与模型名称。
        <el-button
          v-if="config?.personal_api_key_set"
          text
          type="danger"
          size="small"
          @click="clearPersonal"
        >
          清除个人密钥
        </el-button>
      </p>
    </div>
  </el-dialog>
</template>
