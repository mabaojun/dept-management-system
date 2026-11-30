/**
 * 部门管理系统连接器 — Host 插件。
 *
 * 通过后端 REST API（默认 http://43.142.109.125:8080/api）操作任务、
 * 工作日志、看板与 AI 绩效分析。账号密码保存在 DSH credentials 记录中，
 * 首次用 dept_setup 设置后，后续工具调用会自动登录。
 *
 * 覆盖后端地址：设置环境变量 DSH_DEPT_BASE_URL，或在 cordis.patch.yml 的
 * config.baseUrl 中指定。
 */

export const inject = ['tools', 'credentials', 'webServer', 'llm']

// 凭据记录 key 必须是 "<scope>/<id>"（两段均为小写连字符标识）；
// 旧的 'dept-system:login' 会被 dsh-credentials 拒绝，导致整个凭据库无法加载、启动失败。
const RECORD_KEY = 'dept-system/login'
const DEFAULT_BASE_URL = 'http://43.142.109.125:8080'

function resolveBaseUrl(config) {
  const fromEnv = typeof process !== 'undefined' ? process.env?.DSH_DEPT_BASE_URL : undefined
  const configured = typeof config?.baseUrl === 'string' ? config.baseUrl : undefined
  return (fromEnv || configured || DEFAULT_BASE_URL).replace(/\/+$/, '')
}

function today() {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function qs(params) {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
  return parts.length ? `?${parts.join('&')}` : ''
}

async function readLogin(ctx) {
  const rec = await ctx.credentials.readRecord(RECORD_KEY)
  if (!rec || rec.kind !== 'grant') return null
  const payload = rec.payload
  if (!payload || typeof payload.username !== 'string' || typeof payload.password !== 'string') return null
  return payload
}

async function saveLogin(ctx, username, password) {
  await ctx.credentials.modifyRecord(RECORD_KEY, async () => ({
    kind: 'grant',
    payload: { username, password },
  }))
}

async function request(baseUrl, path, { method = 'GET', token, body } = {}) {
  const url = `${baseUrl}/api${path}`
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const text = await res.text()
  let data = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = text
    }
  }
  if (!res.ok) {
    const detail = data && typeof data === 'object' && data.detail ? data.detail : `HTTP ${res.status}`
    const err = new Error(String(detail))
    err.status = res.status
    throw err
  }
  return data
}

let session = { token: null, user: null, baseUrl: null }

async function login(baseUrl, username, password) {
  const data = await request(baseUrl, '/auth/login', {
    method: 'POST',
    body: { username, password },
  })
  session = { token: data.access_token, user: data.user, baseUrl }
  return session
}

async function ensureSession(ctx, config) {
  const baseUrl = resolveBaseUrl(config)
  if (session.token && session.baseUrl === baseUrl) return session
  const loginInfo = await readLogin(ctx)
  if (!loginInfo) {
    throw new Error('尚未保存部门系统账号。请先调用 dept_setup，传入用户名和密码（只需设置一次）。')
  }
  return login(baseUrl, loginInfo.username, loginInfo.password)
}

async function authed(ctx, config, path, opts = {}) {
  const baseUrl = resolveBaseUrl(config)
  let current = await ensureSession(ctx, config)
  try {
    return await request(baseUrl, path, { ...opts, token: current.token })
  } catch (err) {
    if (err.status === 401) {
      session = { token: null, user: null, baseUrl: null }
      current = await ensureSession(ctx, config)
      return await request(baseUrl, path, { ...opts, token: current.token })
    }
    throw err
  }
}

function textRender(_args, value) {
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2)
  return [{ type: 'text', text }]
}

function tool(name, description, parameters, execute) {
  return {
    name,
    description,
    parameters,
    output: { schema: {}, render: textRender },
    execute,
  }
}

export function apply(ctx, config) {
  // 默认 staff：只注册普通成员可用的工具。管理员通过插件配置 mode: admin
  // 启用 KPI 排名等管理侧工具，避免把管理功能分发给普通员工。
  const mode = config?.mode === 'admin' ? 'admin' : 'staff'
  const deptSetup = tool(
    'dept_setup',
    '保存部门管理系统的登录账号并立即验证。只需成功调用一次，之后所有部门工具都会自动登录，无需重复输入密码。',
    {
      type: 'object',
      properties: {
        username: { type: 'string', description: '部门系统登录用户名' },
        password: { type: 'string', description: '部门系统登录密码' },
      },
      required: ['username', 'password'],
      additionalProperties: false,
    },
    async (args) => {
      const baseUrl = resolveBaseUrl(config)
      const username = String(args.username ?? '').trim()
      const password = String(args.password ?? '')
      if (!username || !password) throw new Error('用户名和密码不能为空')
      // 先验证登录，确认无误后再保存，避免把错误密码记成凭据。
      const account = await login(baseUrl, username, password)
      await saveLogin(ctx, username, password)
      return {
        ok: true,
        user: account.user,
        message: '登录成功，账号已记住；后续部门工具会自动登录。',
      }
    },
  )

  const deptDashboard = tool(
    'dept_dashboard',
    '获取部门管理系统看板摘要：任务总数、完成率、当月日志数、状态分布、近 14 天完工趋势、成员负载（管理侧）与最近更新的任务。',
    { type: 'object', properties: {}, additionalProperties: false },
    async () => authed(ctx, config, '/dashboard/summary'),
  )

  const deptTasks = tool(
    'dept_tasks',
    '列出当前用户可见的任务。成员只看得到分配给自己的任务，管理侧可见全部。',
    {
      type: 'object',
      properties: {
        status: {
          type: 'string',
          enum: ['todo', 'in_progress', 'done', 'blocked'],
          description: '按状态筛选：todo 待开始、in_progress 进行中、done 已完成、blocked 阻塞',
        },
        archived: { type: 'boolean', description: 'true 查看存档任务，默认 false 看进行中清单' },
      },
      additionalProperties: false,
    },
    async (args) =>
      authed(ctx, config, '/tasks' + qs({ status: args.status, archived: args.archived === true ? 'true' : undefined })),
  )

  const deptTaskUpdate = tool(
    'dept_task_update',
    '更新一条任务的字段。普通成员只能修改状态、任务详情与进展叙述；优先级等字段仅管理侧可改。',
    {
      type: 'object',
      properties: {
        task_id: { type: 'integer', description: '任务 ID' },
        status: {
          type: 'string',
          enum: ['todo', 'in_progress', 'done', 'blocked'],
          description: '新状态',
        },
        progress: { type: 'string', description: '当前进展叙述' },
        description: { type: 'string', description: '任务详情' },
        priority: {
          type: 'string',
          enum: ['low', 'mid', 'high', 'urgent'],
          description: '优先级（仅管理侧）',
        },
      },
      required: ['task_id'],
      additionalProperties: false,
    },
    async (args) => {
      const body = {}
      for (const key of ['status', 'progress', 'description', 'priority']) {
        if (args[key] !== undefined) body[key] = args[key]
      }
      if (Object.keys(body).length === 0) {
        throw new Error('至少提供一个要修改的字段：status / progress / description / priority')
      }
      return authed(ctx, config, `/tasks/${args.task_id}`, { method: 'PATCH', body })
    },
  )

  const deptTaskCreate = tool(
    'dept_task_create',
    '创建一条任务。普通成员只能给自己建任务；管理侧可指定负责人和协作人。',
    {
      type: 'object',
      properties: {
        title: { type: 'string', description: '任务标题' },
        description: { type: 'string', description: '任务详情' },
        assignee_id: { type: 'integer', description: '负责人用户 ID；不传则默认当前登录人' },
        priority: {
          type: 'string',
          enum: ['low', 'mid', 'high', 'urgent'],
          description: '优先级，默认 mid',
        },
        due_date: { type: 'string', description: '截止日期 YYYY-MM-DD' },
        collaborator_ids: {
          type: 'array',
          items: { type: 'integer' },
          description: '协作人用户 ID 列表',
        },
      },
      required: ['title'],
      additionalProperties: false,
    },
    async (args) => {
      const current = await ensureSession(ctx, config)
      const body = {
        title: String(args.title ?? '').trim(),
        description: args.description ?? '',
        assignee_id: args.assignee_id ?? current.user.id,
        priority: args.priority ?? 'mid',
      }
      if (!body.title) throw new Error('任务标题不能为空')
      if (args.due_date) body.due_date = args.due_date
      if (Array.isArray(args.collaborator_ids)) body.collaborator_ids = args.collaborator_ids
      return authed(ctx, config, '/tasks', { method: 'POST', body })
    },
  )

  const deptWorklogAdd = tool(
    'dept_worklog_add',
    '提交一条工作日志。默认日期为今天。',
    {
      type: 'object',
      properties: {
        content: { type: 'string', description: '工作日志正文' },
        log_date: { type: 'string', description: '日志日期 YYYY-MM-DD，默认今天' },
      },
      required: ['content'],
      additionalProperties: false,
    },
    async (args) => {
      const content = String(args.content ?? '').trim()
      if (!content) throw new Error('日志内容不能为空')
      return authed(ctx, config, '/worklogs', {
        method: 'POST',
        body: { content, log_date: args.log_date || today() },
      })
    },
  )

  const deptWorklogs = tool(
    'dept_worklogs',
    '列出工作日志。成员只看自己的，管理侧可指定成员。',
    {
      type: 'object',
      properties: {
        month: { type: 'string', description: '月份 YYYY-MM' },
        user_id: { type: 'integer', description: '成员用户 ID（仅管理侧）' },
      },
      additionalProperties: false,
    },
    async (args) => authed(ctx, config, '/worklogs' + qs({ month: args.month, user_id: args.user_id })),
  )

  const deptWorklogParse = tool(
    'dept_worklog_parse',
    '用 AI 解析一条工作日志，提取结构化任务与耗时。',
    {
      type: 'object',
      properties: {
        log_id: { type: 'integer', description: '日志 ID' },
      },
      required: ['log_id'],
      additionalProperties: false,
    },
    async (args) => authed(ctx, config, `/worklogs/${args.log_id}/parse`, { method: 'POST' }),
  )

  const deptMonthlyReview = tool(
    'dept_monthly_review',
    '基于成员当月任务逐项进展与更新频率，生成 AI 月度绩效分析（管理员或本人）。',
    {
      type: 'object',
      properties: {
        month: { type: 'string', description: '月份 YYYY-MM' },
        user_id: { type: 'integer', description: '成员用户 ID；不传默认本人（管理员可指定）' },
      },
      required: ['month'],
      additionalProperties: false,
    },
    async (args) => {
      const body = { month: args.month }
      if (args.user_id !== undefined) body.user_id = args.user_id
      return authed(ctx, config, '/analysis/monthly-review', { method: 'POST', body })
    },
  )

  const deptKpi = tool(
    'dept_kpi',
    '按周期计算全员 KPI 与排名（仅管理员）。',
    {
      type: 'object',
      properties: {
        period_type: {
          type: 'string',
          enum: ['month', 'quarter', 'year'],
          description: '周期类型，默认 month',
        },
        period: { type: 'string', description: '周期值，例如 2026-11（月）或 2026-Q4（季度）' },
      },
      additionalProperties: false,
    },
    async (args) =>
      authed(ctx, config, '/analysis/kpi' + qs({ period_type: args.period_type ?? 'month', period: args.period })),
  )

  const tools = [
    deptSetup,
    deptDashboard,
    deptTasks,
    deptTaskUpdate,
    deptTaskCreate,
    deptWorklogAdd,
    deptWorklogs,
    deptWorklogParse,
    deptMonthlyReview,
  ]
  // KPI 排名仅管理员可用；普通成员分发版不注册该工具。
  if (mode === 'admin') tools.push(deptKpi)

  for (const item of tools) {
    ctx.effect(() => ctx.tools.register(item))
  }

  // 侧边栏面板数据接口：
  //   /api/dept-system/overview → 聚合看板 + 任务 + 公告
  //   /api/dept-system/<rest>   → 透传到部门系统 /api/<rest>，自动带上登录 token
  // 浏览器同源访问，Host 用已保存凭据代为登录，无跨域、无重复登录。
  // ── 项目进展分析 ──
  const ANALYSIS_STATUS = { todo: '待开始', in_progress: '进行中', blocked: '阻塞' }
  const analysisSchedule = { enabled: false, intervalHours: 6, provider: '', model: '' }
  let analysisLatest = null
  let analysisTimer = null

  async function listAnalysisModels() {
    const llm = ctx.llm
    if (!llm) return { providers: [], models: [] }
    const providers = llm.listProviders()
    const models = []
    for (const p of providers) {
      try {
        const list = await llm.listModels(p.id)
        for (const m of list) {
          models.push({ provider: p.id, providerName: p.name, model: m.id, name: m.name })
        }
      } catch {
        // 单个提供者不可用时忽略
      }
    }
    return { providers, models }
  }

  async function collectRunningTasks() {
    const tasks = await authed(ctx, config, '/tasks')
    const list = Array.isArray(tasks) ? tasks.filter((t) => t.status !== 'done') : []
    const now = Date.now()
    return list.map((t) => {
      const last = t.updated_at || t.completed_at || t.created_at
      const daysSince = last ? Math.floor((now - new Date(last).getTime()) / 86400000) : null
      return {
        id: t.id,
        title: t.title,
        status: t.status,
        priority: t.priority,
        assignee_id: t.assignee_id,
        progress: t.progress || '',
        due_date: t.due_date || null,
        daysSince,
        lastUpdate: last || null,
      }
    })
  }

  async function runAnalysis({ provider, model, thresholdDays } = {}) {
    const llm = ctx.llm
    const rows = await collectRunningTasks()
    const threshold = Number(thresholdDays) > 0 ? Number(thresholdDays) : 7
    const staleTasks = rows.filter((r) => r.daysSince === null || r.daysSince >= threshold)
    const lines = rows.map(
      (r) =>
        `- [${ANALYSIS_STATUS[r.status] || r.status}] ${r.title}｜负责人#${r.assignee_id}｜` +
        `${r.daysSince === null ? '无更新记录' : '距上次更新 ' + r.daysSince + ' 天'}｜进展：${r.progress || '无'}`,
    )
    const staleLines = staleTasks.map((r) => `- ${r.title}（${r.daysSince === null ? '无更新记录' : r.daysSince + ' 天未更新'}）`)

    let report = ''
    if (llm && provider && model) {
      const system =
        '你是部门项目管理分析助手。只依据给出的任务清单做判断，不要编造数据。' +
        '输出简洁中文报告：1) 总体进展概览；2) 长期未更新/阻塞项目的风险；3) 建议的下一步动作。'
      const prompt =
        `当前未完成项目共 ${rows.length} 项，长期未更新（≥${threshold} 天或无更新记录）共 ${staleTasks.length} 项。\n\n` +
        `== 全部在运行项目 ==\n${lines.join('\n') || '（无）'}\n\n` +
        `== 长期未更新项目 ==\n${staleLines.join('\n') || '（无）'}`
      const chunks = []
      for await (const chunk of llm.stream({
        provider,
        model,
        system,
        messages: [{ role: 'user', content: [{ type: 'text', text: prompt }] }],
        temperature: 0.3,
        maxTokens: 1800,
      })) {
        if (chunk.type === 'text-delta') chunks.push(chunk.text)
      }
      report = chunks.join('')
    }
    if (!report) {
      report =
        `（未调用模型，以下为本地统计）在运行项目 ${rows.length} 项，` +
        `长期未更新 ${staleTasks.length} 项。请选择模型后重新分析以获得 AI 建议。`
    }

    const result = {
      at: new Date().toISOString(),
      provider: provider || '',
      model: model || '',
      thresholdDays: threshold,
      total: rows.length,
      staleCount: staleTasks.length,
      running: rows,
      staleTasks,
      report,
    }
    analysisLatest = result
    return result
  }

  function applySchedule() {
    if (analysisTimer) {
      clearInterval(analysisTimer)
      analysisTimer = null
    }
    if (!analysisSchedule.enabled) return
    const ms = Math.max(0.1, Number(analysisSchedule.intervalHours) || 6) * 3600000
    analysisTimer = setInterval(() => {
      runAnalysis({
        provider: analysisSchedule.provider,
        model: analysisSchedule.model,
      }).catch(() => {})
    }, ms)
  }

  const readBody = (req) =>
    new Promise((resolve) => {
      let data = ''
      req.on('data', (chunk) => {
        data += chunk
      })
      req.on('end', () => resolve(data))
    })

  const handler = async (req, res) => {
    const sendJson = (status, data) => {
      res.writeHead(status, { 'content-type': 'application/json; charset=utf-8' })
      res.end(JSON.stringify(data))
    }
    try {
      const url = new URL(req.url, 'http://local')
      const rest = url.pathname.replace(/^\/api\/dept-system/, '') || '/'
      if (rest === '/analysis/models') {
        const data = await listAnalysisModels()
        return sendJson(200, { ...data, schedule: analysisSchedule, latest: analysisLatest })
      }
      if (rest === '/analysis/latest') {
        return sendJson(200, analysisLatest || {})
      }
      if (rest === '/analysis/run' && req.method === 'POST') {
        let body = {}
        try { body = JSON.parse((await readBody(req)) || '{}') } catch { body = {} }
        const result = await runAnalysis(body)
        return sendJson(200, result)
      }
      if (rest === '/analysis/schedule') {
        if (req.method === 'POST') {
          let body = {}
          try { body = JSON.parse((await readBody(req)) || '{}') } catch { body = {} }
          if (body.enabled !== undefined) analysisSchedule.enabled = !!body.enabled
          if (body.intervalHours !== undefined) analysisSchedule.intervalHours = Number(body.intervalHours) || 6
          if (body.provider !== undefined) analysisSchedule.provider = String(body.provider || '')
          if (body.model !== undefined) analysisSchedule.model = String(body.model || '')
          applySchedule()
        }
        return sendJson(200, analysisSchedule)
      }
      if (rest === '/overview') {
        const current = await ensureSession(ctx, config)
        const [summary, tasks, announcements] = await Promise.all([
          authed(ctx, config, '/dashboard/summary'),
          authed(ctx, config, '/tasks'),
          authed(ctx, config, '/knowledge/announcements').catch(() => ({ pinned: [], latest: [] })),
        ])
        return sendJson(200, {
          user: current.user,
          summary,
          tasks: Array.isArray(tasks) ? tasks : [],
          announcements,
        })
      }
      const session = await ensureSession(ctx, config)
      const target = `${resolveBaseUrl(config)}/api${rest}${url.search}`
      const init = {
        method: req.method || 'GET',
        headers: {
          'content-type': req.headers['content-type'] || 'application/json',
          Authorization: `Bearer ${session.token}`,
        },
      }
      if (init.method !== 'GET' && init.method !== 'HEAD') init.body = await readBody(req)
      const upstream = await fetch(target, init)
      const text = await upstream.text()
      res.writeHead(upstream.status, {
        'content-type': upstream.headers.get('content-type') || 'application/json; charset=utf-8',
      })
      res.end(text)
    } catch (err) {
      sendJson(500, { error: String(err?.message || err) })
    }
  }
  ctx.effect(() => ctx.webServer.register({ kind: 'prefix', path: '/api/dept-system', handler }))
  ctx.effect(() => () => {
    if (analysisTimer) clearInterval(analysisTimer)
  })
}
