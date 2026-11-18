// 与后端 schemas.py 对齐的类型定义
export interface UserOut {
  id: number
  username: string
  name: string
  role: 'admin' | 'manager' | 'staff' | string
}

export interface TokenOut {
  access_token: string
  token_type: string
  user: UserOut
}

export interface TaskOut {
  id: number
  title: string
  description: string
  progress: string
  assignee_id: number
  creator_id: number
  priority: 'low' | 'mid' | 'high' | 'urgent' | string
  status: 'todo' | 'in_progress' | 'done' | 'blocked' | string
  due_date: string | null
  created_at: string
  completed_at: string | null
  archived: boolean
  difficulty_process: number
  difficulty_cross_dept: number
  difficulty_client: number
  difficulty_scored_at: string | null
  difficulty_source: 'ai' | 'manual' | 'rule' | string
  difficulty_reason: string
}

export interface DifficultyScoreOut {
  id: number
  task_id: number
  difficulty_process: number
  difficulty_cross_dept: number
  difficulty_client: number
  reason: string
  source: 'ai' | 'manual' | 'rule' | string
  status: string
  progress_snapshot: string
  created_at: string
}

export interface TaskChangeLogOut {
  id: number
  task_id: number
  user_id: number
  user_name: string
  field: string
  old_value: string | null
  new_value: string | null
  created_at: string
}

export interface ParsedTask {
  title: string
  category: string | null
  duration_hours: number | null
  output: string | null
}

export interface WorkLogOut {
  id: number
  user_id: number
  log_date: string
  content: string
  parsed: { tasks?: ParsedTask[]; summary?: string } | null
  created_at: string
}

export interface ReviewTaskComment {
  title: string
  status: string
  progress_review: string
  update_frequency: string
  verdict: string
}

export interface ReviewContent {
  summary: string
  score_reference: string
  task_comments?: ReviewTaskComment[]
  strengths: string[]
  risks: string[]
  suggestions: string[]
}

export interface ReviewOut {
  id: number
  user_id: number
  month: string
  content: ReviewContent
  created_at: string
}

export interface KpiTaskDetail {
  id: number
  title: string
  status: string
  priority: string
  difficulty_avg: number
  weight: number
  outcome: number
  follow: number
  points: number
  updates: number
  progress_updates: number
  progress: string
  difficulty_source: string
  difficulty_reason: string
  difficulty_scored_at: string | null
  difficulty_score_count: number
}

export interface KpiMember {
  user_id: number
  name: string
  rank: number | null
  kpi_score: number | null
  tier: string
  raw_score: number
  weighted_output: number
  task_total: number
  task_done: number
  task_in_progress: number
  task_blocked: number
  task_todo: number
  updates: number
  progress_updates: number
  stale_tasks: number
  on_time_rate: number
  tasks: KpiTaskDetail[]
}

export interface KpiPeriod {
  type: string
  start: string
  end: string
  days: number
  label: string
}

export interface KpiSummary {
  member_count: number
  scored_count: number
  max_raw: number
  avg_kpi: number
  total_updates: number
  stale_tasks: number
  difficulty_scored: number
  difficulty_failed: number
  difficulty_pending: number
  difficulty_mode: string
  excluded_admin: boolean
}

export interface KpiOut {
  period: KpiPeriod
  summary: KpiSummary
  members: KpiMember[]
}

export interface KpiCommentaryOut {
  members: { name: string; comment: string; highlight: string; risk: string }[]
  dispatch_suggestions: string[]
}

export interface DifficultyEstimateOut {
  process: number
  cross_dept: number
  client: number
  reason: string
}

export interface DashboardSummary {
  task_total: number
  task_done: number
  completion_rate: number
  worklog_month_count: number
  task_stats: Record<string, number>
  completion_trend: { date: string; count: number }[]
  member_load: { user_id: number; name: string; total: number; done: number }[]
  recent_tasks: TaskOut[]
}

export interface PeriodReportTask {
  title: string
  assignee: string
  status: string
  progress: string
  due_date: string | null
}

export interface PeriodReportOut {
  id: number
  kind: 'weekly' | 'midweek' | string
  period_start: string
  period_end: string
  content: {
    summary: string
    highlights: string[]
    risks: string[]
    task_count: number
    change_count: number
    tasks: PeriodReportTask[]
  }
  created_at: string
}

export interface AiConfigOut {
  base_url: string
  model: string
  api_key_set: boolean
  api_key_tail: string
  mock_mode: boolean
}

// ── 个人 AI 配置 ──
export interface MyAiConfigOut {
  base_url: string
  model: string
  mock_mode: boolean
  using_personal: boolean
  personal_api_key_set: boolean
  personal_api_key_tail: string
  personal_base_url: string
  personal_model: string
}

// ── 知识库 ──
export interface KnowledgeFileOut {
  id: number
  original_name: string
  size: number
  created_at: string
}

export interface KnowledgeItemOut {
  id: number
  title: string
  category: string
  content: string
  creator_id: number
  creator_name: string
  summary: string
  keywords: string[] | null
  suggested_category: string | null
  index_kind: string
  pinned: boolean
  created_at: string
  updated_at: string
  files: KnowledgeFileOut[]
}

export interface KnowledgePageOut {
  total: number
  page: number
  page_size: number
  items: KnowledgeItemOut[]
}

export interface KnowledgeAskOut {
  answer: string
  references: { id: number; title: string }[]
}

// ── 天气 ──
export interface WeatherCurrentOut {
  text: string
  alert: boolean
  report_date: string | null
  fetched_at: string | null
}
