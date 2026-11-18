window.__ModuleLoader__.load({
  id: '@local/dept-system-connector',
  factory(require) {
    const React = require('react');
    const h = React.createElement;
    const { useEffect, useState, useCallback } = React;

    const P = '/api/dept-system';
    const WEB = 'http://43.142.109.125:8080';
    const MODEL_KEY = 'dept-system:analysis-model';
    const ROLE = { admin: '管理员', manager: '管理者', staff: '成员' };
    const STATUS = { todo: '待开始', in_progress: '进行中', done: '已完成', blocked: '阻塞' };
    const STATUS_TONE = { todo: 'idle', in_progress: 'brand', done: 'success', blocked: 'error' };
    const PRIORITY = { urgent: '紧急', high: '高', mid: '中', low: '低' };
    const FIELD = {
      title: '标题', description: '任务详情', progress: '进展', assignee_id: '负责人',
      priority: '优先级', status: '状态', due_date: '截止日期',
      difficulty_process: '流程复杂度', difficulty_cross_dept: '跨部门协作', difficulty_client: '客户协调难度',
    };

    async function api(path, opts) {
      const r = await fetch(P + path, opts);
      const t = await r.text();
      let j = null;
      if (t) { try { j = JSON.parse(t); } catch { j = t; } }
      if (!r.ok) throw new Error((j && j.detail) || ('HTTP ' + r.status));
      return j;
    }
    const post = (p, b) => api(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b || {}) });
    const patch = (p, b) => api(p, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b || {}) });

    const btn = {
      background: 'var(--dsw-alias-bg-layer-2)', color: 'var(--dsw-alias-label-primary)',
      border: '1px solid var(--dsw-alias-border-l2)', borderRadius: 8, padding: '6px 12px',
      fontSize: 12, cursor: 'pointer', lineHeight: 1.4, fontFamily: 'inherit',
    };
    const btnPrimary = { ...btn, background: 'var(--dsw-alias-label-primary)', color: 'var(--dsw-alias-bg-base)', borderColor: 'var(--dsw-alias-label-primary)' };
    const btnSm = { ...btn, padding: '3px 9px', fontSize: 11 };
    const input = {
      width: '100%', boxSizing: 'border-box', background: 'var(--dsw-alias-bg-base)',
      border: '1px solid var(--dsw-alias-border-l1)', color: 'var(--dsw-alias-label-primary)',
      borderRadius: 7, padding: '6px 9px', fontSize: 12, outline: 'none', fontFamily: 'inherit',
    };
    const card = { background: 'var(--dsw-alias-bg-layer-1)', border: '1px solid var(--dsw-alias-border-l1)', borderRadius: 10 };
    const overlay = {
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.35)', zIndex: 1000,
      display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20,
    };
    const sheet = { ...card, width: 680, maxWidth: '94vw', maxHeight: '86vh', overflow: 'auto', padding: 18, boxSizing: 'border-box' };
    const label = { fontSize: 11, color: 'var(--dsw-alias-label-secondary)', marginBottom: 4, display: 'block' };
    const rowGap = { display: 'flex', flexDirection: 'column', gap: 10 };

    function toneColor(tone) {
      if (tone === 'success') return 'var(--dsw-alias-state-success-primary)';
      if (tone === 'error') return 'var(--dsw-alias-state-error-primary)';
      if (tone === 'brand') return 'var(--dsw-alias-brand-primary)';
      return 'var(--dsw-alias-label-secondary)';
    }
    function Tag(props) {
      return h('span', {
        style: {
          display: 'inline-flex', alignItems: 'center', padding: '1px 8px', borderRadius: 999,
          border: '1px solid var(--dsw-alias-border-l1)', fontSize: 11,
          color: props.tone ? toneColor(props.tone) : 'var(--dsw-alias-label-secondary)',
          whiteSpace: 'nowrap',
        },
      }, props.children);
    }

    function StatusIcon(props) {
      const size = props.size || 15;
      const color = toneColor(STATUS_TONE[props.status] || 'idle');
      const common = {
        viewBox: '0 0 16 16', width: size, height: size, 'aria-hidden': true,
        style: { display: 'block', flex: 'none', color },
      };
      if (props.status === 'done') {
        return h('svg', common,
          h('circle', { cx: 8, cy: 8, r: 6.5, fill: 'none', stroke: 'currentColor', strokeWidth: 1.5 }),
          h('path', { d: 'M5 8.2 L7.2 10.4 L11 6.2', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round', strokeLinejoin: 'round' }));
      }
      if (props.status === 'blocked') {
        return h('svg', common,
          h('circle', { cx: 8, cy: 8, r: 6.5, fill: 'none', stroke: 'currentColor', strokeWidth: 1.5 }),
          h('path', { d: 'M5.2 5.2 L10.8 10.8 M10.8 5.2 L5.2 10.8', stroke: 'currentColor', strokeWidth: 1.6, strokeLinecap: 'round' }));
      }
      if (props.status === 'in_progress') {
        return h('svg', common,
          h('circle', { cx: 8, cy: 8, r: 6.5, fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, opacity: 0.4 }),
          h('path', { d: 'M8 1.5 A6.5 6.5 0 0 1 8 14.5', fill: 'none', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round' }));
      }
      return h('svg', common,
        h('circle', { cx: 8, cy: 8, r: 6.5, fill: 'none', stroke: 'currentColor', strokeWidth: 1.4, strokeDasharray: '2.2 2.4' }));
    }

    function SidebarIcon(props) {
      const size = (props && props.size) || 20;
      const active = !!(props && props.active);
      return h('svg', {
        viewBox: '0 0 24 24', width: size, height: size, 'aria-hidden': true,
        style: { display: 'block' },
      },
        h('path', {
          d: 'M3.5 18 L12 6.5 L20.5 18 Z', fill: 'none', stroke: 'currentColor',
          strokeWidth: 1.8, strokeLinejoin: 'round', strokeLinecap: 'round', opacity: active ? 1 : 0.9,
        }),
        h('circle', { cx: 12, cy: 14, r: 1.9, fill: active ? '#fff' : 'currentColor' }),
        h('rect', { x: 6, y: 20, width: 12, height: 1.6, rx: 0.8, fill: 'currentColor', opacity: 0.7 })
      );
    }

    function Stat(props) {
      return h('div', { style: { ...card, padding: '10px 14px', minWidth: 0 } },
        h('div', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 11, marginBottom: 6 } }, props.label),
        h('div', { style: { fontSize: 20, fontWeight: 600 } }, props.value));
    }

    function buildTeam(users, tasks, currentUser) {
      const list = users && users.length ? users.slice() : (currentUser ? [currentUser] : []);
      const byId = new Map();
      for (const u of list) {
        byId.set(u.id, { user: u, total: 0, todo: 0, in_progress: 0, done: 0, blocked: 0 });
      }
      for (const t of tasks || []) {
        let g = byId.get(t.assignee_id);
        if (!g) {
          g = { user: { id: t.assignee_id, name: '成员 #' + t.assignee_id, role: '' }, total: 0, todo: 0, in_progress: 0, done: 0, blocked: 0 };
          byId.set(t.assignee_id, g);
        }
        g.total += 1;
        if (g[t.status] !== undefined) g[t.status] += 1;
      }
      return Array.from(byId.values()).sort((a, b) => b.total - a.total);
    }

    function TeamRow(props) {
      const g = props.g;
      const pct = g.total ? Math.round((g.done / g.total) * 100) : 0;
      return h('div', { style: { padding: '10px 14px', borderBottom: '1px solid var(--dsw-alias-border-l1)' } },
        h('div', { style: { display: 'flex', alignItems: 'center', gap: 8 } },
          h('span', { style: { fontWeight: 500, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, g.user.name),
          h(Tag, { tone: 'idle' }, ROLE[g.user.role] || g.user.role || '成员'),
          h('span', { style: { fontSize: 11, color: 'var(--dsw-alias-label-secondary)', flex: 'none' } }, g.total + ' 项')
        ),
        h('div', { style: { marginTop: 6, height: 5, background: 'var(--dsw-alias-border-l1)', borderRadius: 3, overflow: 'hidden' } },
          h('i', { style: { display: 'block', height: '100%', width: pct + '%', background: 'var(--dsw-alias-state-success-primary)', borderRadius: 3 } })
        ),
        h('div', { style: { display: 'flex', gap: 10, fontSize: 11, color: 'var(--dsw-alias-label-secondary)', marginTop: 4, flexWrap: 'wrap' } },
          h('span', null, '待开始 ' + g.todo),
          h('span', null, '进行中 ' + g.in_progress),
          h('span', null, '已完成 ' + g.done),
          h('span', null, '阻塞 ' + g.blocked)
        )
      );
    }

    function Panel() {
      const [data, setData] = useState(null);
      const [error, setError] = useState('');
      const [loading, setLoading] = useState(true);
      const [tab, setTab] = useState('tasks');
      const [filter, setFilter] = useState('');
      const [users, setUsers] = useState([]);
      const [detail, setDetail] = useState(null);
      const [ann, setAnn] = useState(null);
      const [createOpen, setCreateOpen] = useState(false);
      const [busy, setBusy] = useState(false);
      const [msg, setMsg] = useState('');
      const [analysisModels, setAnalysisModels] = useState({ providers: [], models: [] });
      const [analysisLatest, setAnalysisLatest] = useState(null);
      const [analysisSchedule, setAnalysisSchedule] = useState({ enabled: false, intervalHours: 6, provider: '', model: '' });
      const [selModel, setSelModel] = useState(() => {
        try { return localStorage.getItem(MODEL_KEY) || ''; } catch { return ''; }
      });
      const [threshold, setThreshold] = useState(7);
      const [analyzing, setAnalyzing] = useState(false);
      const [analysisMsg, setAnalysisMsg] = useState('');

      const load = useCallback(async () => {
        setLoading(true);
        try {
          const j = await api('/overview');
          if (j && j.error) throw new Error(j.error);
          setData(j);
          setError('');
        } catch (e) {
          setError(String((e && e.message) || e));
        } finally {
          setLoading(false);
        }
      }, []);

      useEffect(() => { load(); }, [load]);
      useEffect(() => { api('/users').then(setUsers).catch(() => setUsers([])); }, []);
      useEffect(() => {
        api('/analysis/models').then((j) => {
          setAnalysisModels(j || { providers: [], models: [] });
          setAnalysisSchedule(j && j.schedule ? j.schedule : { enabled: false, intervalHours: 6, provider: '', model: '' });
          setAnalysisLatest(j && j.latest ? j.latest : null);
          const models = (j && j.models) || [];
          if (models.length) {
            const saved = (() => {
              try { return localStorage.getItem(MODEL_KEY) || ''; } catch { return ''; }
            })();
            const valid = saved && models.some((m) => m.provider + '|' + m.model === saved);
            setSelModel(valid ? saved : (models[0].provider + '|' + models[0].model));
          }
        }).catch(() => {});
      }, []);

      const user = data && data.user;
      const summary = data && data.summary;
      const stats = (summary && summary.task_stats) || {};
      const allTasks = (data && data.tasks) || [];
      const anns = (data && data.announcements) || { pinned: [], latest: [] };
      const tasks = filter ? allTasks.filter((t) => t.status === filter) : allTasks;
      const team = buildTeam(users, allTasks, user);

      function openDetail(task) {
        setDetail({ task, form: { status: task.status, progress: task.progress, description: task.description }, changes: [], loading: true });
        api('/tasks/' + task.id + '/changes').then((rows) => {
          setDetail((d) => (d && d.task.id === task.id ? { ...d, changes: rows || [], loading: false } : d));
        }).catch(() => {
          setDetail((d) => (d && d.task.id === task.id ? { ...d, loading: false } : d));
        });
      }

      async function saveDetail() {
        if (!detail) return;
        setBusy(true);
        try {
          await patch('/tasks/' + detail.task.id, {
            status: detail.form.status,
            progress: detail.form.progress,
            description: detail.form.description,
          });
          setMsg('已保存，改动已记录为节点');
          setDetail(null);
          await load();
        } catch (e) {
          setMsg('保存失败：' + ((e && e.message) || e));
        } finally {
          setBusy(false);
        }
      }

      async function createTask(form) {
        setBusy(true);
        try {
          const body = {
            title: form.title, description: form.description,
            priority: form.priority || 'mid',
            assignee_id: form.assignee_id || (user && user.id),
          };
          if (form.due_date) body.due_date = form.due_date;
          await post('/tasks', body);
          setMsg('任务已创建');
          setCreateOpen(false);
          await load();
        } catch (e) {
          setMsg('创建失败：' + ((e && e.message) || e));
        } finally {
          setBusy(false);
        }
      }

      function splitModel() {
        const parts = String(selModel || '|').split('|');
        return { provider: parts[0] || '', model: parts[1] || '' };
      }

      async function runAnalysis() {
        const picked = splitModel();
        setAnalyzing(true);
        setAnalysisMsg('');
        try {
          const r = await post('/analysis/run', {
            provider: picked.provider,
            model: picked.model,
            thresholdDays: Number(threshold) || 7,
          });
          setAnalysisLatest(r);
          setAnalysisMsg('分析完成');
        } catch (e) {
          setAnalysisMsg('分析失败：' + ((e && e.message) || e));
        } finally {
          setAnalyzing(false);
        }
      }

      async function saveSchedule(next) {
        try {
          const picked = splitModel();
          const r = await post('/analysis/schedule', { ...next, provider: picked.provider, model: picked.model });
          setAnalysisSchedule(r || next);
          setAnalysisMsg('定时分析已保存');
        } catch (e) {
          setAnalysisMsg('保存失败：' + ((e && e.message) || e));
        }
      }

      function setDetailForm(key, value) {
        setDetail((d) => (d ? { ...d, form: { ...d.form, [key]: value } } : d));
      }

      const statusOptions = Object.keys(STATUS);
      const annItems = (anns.pinned || []).concat(anns.latest || []);

      function tabButton(key, text) {
        const on = tab === key;
        return h('button', {
          onClick: () => setTab(key),
          style: {
            ...btn,
            ...(on ? { background: 'var(--dsw-alias-label-primary)', color: 'var(--dsw-alias-bg-base)', borderColor: 'var(--dsw-alias-label-primary)' } : {}),
          },
        }, text);
      }

      return h('div', {
        style: { padding: '20px 24px', maxWidth: 1120, margin: '0 auto', fontSize: 13, color: 'var(--dsw-alias-label-primary)', boxSizing: 'border-box' },
      },
        h('div', { style: { display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14, flexWrap: 'wrap' } },
          h('h2', { style: { margin: 0, fontSize: 17, fontWeight: 600 } }, '青青草原牛马管理系统'),
          h('span', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 12 } },
            user ? user.name + ' · ' + (ROLE[user.role] || user.role) : '未登录'),
          h('span', { style: { flex: 1 } }),
          h('button', { onClick: () => setCreateOpen(true), style: btnPrimary, disabled: !user }, '＋ 新建任务'),
          h('button', { onClick: load, style: btn }, loading ? '刷新中…' : '刷新'),
          h('button', { onClick: () => window.open(WEB, '_blank'), style: btn }, '打开完整系统')
        ),
        msg ? h('div', {
          style: { padding: '8px 12px', marginBottom: 12, borderRadius: 8, background: 'var(--dsw-alias-bg-layer-1)', border: '1px solid var(--dsw-alias-border-l1)', color: 'var(--dsw-alias-state-success-primary)', fontSize: 12 },
        }, msg) : null,
        error ? h('div', {
          style: { ...card, padding: '14px 16px', marginBottom: 16, color: 'var(--dsw-alias-state-error-primary)', lineHeight: 1.7 },
        }, error, h('div', { style: { marginTop: 8, color: 'var(--dsw-alias-label-secondary)' } },
          '请在对话中调用 dept_setup 保存账号密码后，这里会自动登录。')) : null,

        // 公告栏
        !error ? h('div', { style: { ...card, padding: '12px 14px', marginBottom: 14 } },
          h('div', { style: { display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 } },
            h('span', { style: { fontWeight: 600 } }, '草原公告栏'),
            h('span', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 11 } }, '点标题查看详情')
          ),
          annItems.length
            ? h('div', { style: { display: 'flex', flexDirection: 'column', maxHeight: '28vh', overflowY: 'auto' } },
                (anns.pinned || []).map((it) => h(AnnRow, { key: 'p' + it.id, item: it, pinned: true, onOpen: () => setAnn(it) })),
                (anns.latest || []).map((it) => h(AnnRow, { key: 'l' + it.id, item: it, pinned: false, onOpen: () => setAnn(it) }))
              )
            : h('div', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 12 } }, '公告栏还空着')
        ) : null,

        // 统计
        !error && summary ? h('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginBottom: 14 } },
          h(Stat, { label: '任务总数', value: summary.task_total }),
          h(Stat, { label: '已完成', value: summary.task_done }),
          h(Stat, { label: '进行中', value: stats.in_progress || 0 }),
          h(Stat, { label: '阻塞', value: stats.blocked || 0 })
        ) : null,

        // 标签页切换
        !error ? h('div', { style: { display: 'flex', gap: 6, marginBottom: 12 } },
          tabButton('tasks', '任务清单'),
          tabButton('team', '员工进展'),
          tabButton('analysis', '项目分析')
        ) : null,

        // 任务清单
        !error && tab === 'tasks' ? h('div', { style: { ...card, overflow: 'hidden', display: 'flex', flexDirection: 'column' } },
          h('div', { style: { display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px', borderBottom: '1px solid var(--dsw-alias-border-l1)' } },
            h('span', { style: { fontWeight: 600 } }, '任务清单'),
            h('span', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 11 } }, tasks.length + ' 条'),
            h('span', { style: { flex: 1 } }),
            h('select', {
              style: { ...input, width: 'auto', padding: '4px 8px' },
              value: filter,
              onChange: (e) => setFilter(e.target.value),
            },
              h('option', { value: '' }, '全部状态'),
              statusOptions.map((s) => h('option', { key: s, value: s }, STATUS[s]))
            )
          ),
          h('div', { style: { maxHeight: '48vh', overflowY: 'auto' } },
            tasks.length
              ? tasks.map((t) => h('div', {
                  key: t.id,
                  style: { padding: '9px 14px', borderBottom: '1px solid var(--dsw-alias-border-l1)', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: 4 },
                  onClick: () => openDetail(t),
                },
                  h('div', { style: { display: 'flex', gap: 8, alignItems: 'center' } },
                    h(StatusIcon, { status: t.status, size: 15 }),
                    h('span', { style: { flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, t.title),
                    h(Tag, { tone: STATUS_TONE[t.status] || 'idle' }, STATUS[t.status] || t.status),
                    h(Tag, null, PRIORITY[t.priority] || t.priority)
                  ),
                  h('div', { style: { display: 'flex', gap: 10, color: 'var(--dsw-alias-label-secondary)', fontSize: 11, paddingLeft: 23 } },
                    h('span', null, '负责人 #' + t.assignee_id),
                    t.due_date ? h('span', null, '截止 ' + String(t.due_date).slice(0, 10)) : null,
                    h('span', { style: { flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, t.progress || '—')
                  )
                ))
              : h('div', { style: { padding: '20px 14px', textAlign: 'center', color: 'var(--dsw-alias-label-secondary)' } }, loading ? '加载中…' : '暂无任务')
          )
        ) : null,

        // 员工进展
        !error && tab === 'team' ? h('div', { style: { ...card, overflow: 'hidden', display: 'flex', flexDirection: 'column' } },
          h('div', { style: { display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px', borderBottom: '1px solid var(--dsw-alias-border-l1)' } },
            h('span', { style: { fontWeight: 600 } }, '员工任务进展'),
            h('span', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 11 } }, team.length + ' 人'),
            h('span', { style: { flex: 1 } }),
            h('span', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 11 } }, '按任务数排序')
          ),
          h('div', { style: { maxHeight: '58vh', overflowY: 'auto' } },
            team.length
              ? team.map((g) => h(TeamRow, { key: g.user.id, g }))
              : h('div', { style: { padding: '20px 14px', textAlign: 'center', color: 'var(--dsw-alias-label-secondary)' } }, '暂无成员任务数据')
          )
        ) : null,

        // 项目分析
        !error && tab === 'analysis' ? h('div', { style: { ...card, padding: 14, maxHeight: '72vh', overflowY: 'auto' } },
          h('div', { style: { fontWeight: 600, marginBottom: 10 } }, '项目进展分析'),
          h('div', { style: { display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'flex-end', marginBottom: 10 } },
            h('div', { style: { minWidth: 240, flex: '1 1 240px' } },
              h('label', { style: label }, '分析模型'),
              h('select', { style: input, value: selModel, onChange: (e) => { setSelModel(e.target.value); try { localStorage.setItem(MODEL_KEY, e.target.value); } catch {} } },
                (analysisModels.models || []).length
                  ? analysisModels.models.map((m) => h('option', { key: m.provider + '|' + m.model, value: m.provider + '|' + m.model }, m.providerName + ' / ' + m.name))
                  : h('option', { value: '' }, '（无可用模型）')
              )
            ),
            h('div', { style: { width: 120 } },
              h('label', { style: label }, '未更新天数'),
              h('input', { type: 'number', min: 1, max: 90, style: input, value: threshold, onChange: (e) => setThreshold(e.target.value) })
            ),
            h('button', { onClick: runAnalysis, style: btnPrimary, disabled: analyzing || !(analysisModels.models || []).length }, analyzing ? '分析中…' : '开始分析')
          ),
          h('div', { style: { display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap', marginBottom: 10 } },
            h('label', { style: { display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 } },
              h('input', { type: 'checkbox', checked: !!analysisSchedule.enabled, onChange: (e) => saveSchedule({ ...analysisSchedule, enabled: e.target.checked }) }),
              '自动定时分析'
            ),
            h('div', { style: { width: 120 } },
              h('label', { style: label }, '间隔（小时）'),
              h('input', { type: 'number', min: 0.5, max: 72, style: input, value: analysisSchedule.intervalHours, onChange: (e) => saveSchedule({ ...analysisSchedule, intervalHours: Number(e.target.value) || 6 }) })
            )
          ),
          analysisMsg ? h('div', { style: { fontSize: 12, color: 'var(--dsw-alias-label-secondary)', marginBottom: 8 } }, analysisMsg) : null,
          analysisLatest ? h('div', null,
            h('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, marginBottom: 10 } },
              h(Stat, { label: '在运行项目', value: analysisLatest.total }),
              h(Stat, { label: '长期未更新', value: analysisLatest.staleCount }),
              h(Stat, { label: '阈值(天)', value: analysisLatest.thresholdDays })
            ),
            h('div', { style: { fontWeight: 600, margin: '6px 0' } }, 'AI 分析报告'),
            h('div', { style: { whiteSpace: 'pre-wrap', lineHeight: 1.8, fontSize: 13, background: 'var(--dsw-alias-bg-base)', border: '1px solid var(--dsw-alias-border-l1)', borderRadius: 8, padding: '10px 12px' } },
              analysisLatest.report || '（无报告）'),
            (analysisLatest.staleTasks || []).length ? h('div', { style: { marginTop: 12 } },
              h('div', { style: { fontWeight: 600, marginBottom: 6 } }, '长期未更新项目'),
              h('div', null,
                analysisLatest.staleTasks.map((r) => h('div', { key: r.id, style: { display: 'flex', gap: 8, fontSize: 12, padding: '4px 0', borderBottom: '1px solid var(--dsw-alias-border-l1)' } },
                  h(StatusIcon, { status: r.status, size: 13 }),
                  h('span', { style: { flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, r.title),
                  h('span', { style: { color: 'var(--dsw-alias-label-secondary)', flex: 'none' } }, r.daysSince === null ? '无更新记录' : r.daysSince + ' 天未更新')
                ))
              )
            ) : null
          ) : h('div', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 12 } }, '尚未分析：选择模型后点「开始分析」，或勾选自动定时。')
        ) : null,

        // 任务详情弹层
        detail ? h('div', { style: overlay, onClick: () => setDetail(null) },
          h('div', { style: sheet, onClick: (e) => e.stopPropagation() },
            h('div', { style: { display: 'flex', gap: 8, alignItems: 'center', marginBottom: 12 } },
              h(StatusIcon, { status: detail.task.status, size: 18 }),
              h('div', { style: { flex: 1, fontWeight: 600 } }, detail.task.title),
              h(Tag, { tone: STATUS_TONE[detail.task.status] || 'idle' }, STATUS[detail.task.status] || detail.task.status),
              h('button', { onClick: () => setDetail(null), style: btnSm }, '关闭')
            ),
            h('div', { style: rowGap },
              h('label', { style: label }, '状态'),
              h('select', { style: input, value: detail.form.status, onChange: (e) => setDetailForm('status', e.target.value) },
                statusOptions.map((s) => h('option', { key: s, value: s }, STATUS[s]))),
              h('label', { style: label }, '进展叙述'),
              h('textarea', { style: { ...input, minHeight: 64, resize: 'vertical' }, value: detail.form.progress, onChange: (e) => setDetailForm('progress', e.target.value) }),
              h('label', { style: label }, '任务详情'),
              h('textarea', { style: { ...input, minHeight: 64, resize: 'vertical' }, value: detail.form.description, onChange: (e) => setDetailForm('description', e.target.value) }),
              h('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end' } },
                h('button', { onClick: () => setDetail(null), style: btn }, '取消'),
                h('button', { onClick: saveDetail, style: btnPrimary, disabled: busy }, busy ? '保存中…' : '保存')
              )
            ),
            h('div', { style: { marginTop: 16, borderTop: '1px solid var(--dsw-alias-border-l1)', paddingTop: 12 } },
              h('div', { style: { fontWeight: 600, marginBottom: 8 } }, '任务节点 / 改动记录'),
              detail.loading
                ? h('div', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 12 } }, '加载中…')
                : (detail.changes || []).length
                  ? h('div', { style: { maxHeight: '30vh', overflowY: 'auto' } },
                      detail.changes.map((c) => h('div', { key: c.id, style: { display: 'flex', gap: 8, fontSize: 12, padding: '5px 0', borderBottom: '1px solid var(--dsw-alias-border-l1)' } },
                        h('span', { style: { color: 'var(--dsw-alias-label-secondary)', flex: 'none' } }, String(c.created_at || '').slice(0, 16)),
                        h('span', { style: { flex: 'none', color: 'var(--dsw-alias-brand-primary)' } }, c.user_name || ''),
                        h('span', { style: { flex: 'none' } }, (FIELD[c.field] || c.field) + '：'),
                        h('span', { style: { flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, (c.old_value || '空') + ' → ' + (c.new_value || '空'))
                      ))
                    )
                  : h('div', { style: { color: 'var(--dsw-alias-label-secondary)', fontSize: 12 } }, '暂无改动记录')
            )
          )
        ) : null,

        // 公告详情弹层
        ann ? h('div', { style: overlay, onClick: () => setAnn(null) },
          h('div', { style: sheet, onClick: (e) => e.stopPropagation() },
            h('div', { style: { display: 'flex', gap: 8, alignItems: 'center', marginBottom: 10 } },
              h('div', { style: { flex: 1, fontWeight: 600, fontSize: 15 } }, ann.title),
              ann.pinned ? h(Tag, { tone: 'brand' }, '置顶') : null,
              h('button', { onClick: () => setAnn(null), style: btnSm }, '关闭')
            ),
            h('div', { style: { display: 'flex', gap: 12, color: 'var(--dsw-alias-label-secondary)', fontSize: 11, marginBottom: 12 } },
              ann.category ? h('span', null, '分类：' + ann.category) : null,
              ann.creator_name ? h('span', null, '收集：' + ann.creator_name) : null,
              ann.created_at ? h('span', null, String(ann.created_at).slice(0, 16)) : null
            ),
            h('div', {
              style: { whiteSpace: 'pre-wrap', lineHeight: 1.8, fontSize: 13, maxHeight: '60vh', overflowY: 'auto' },
            }, ann.content || ann.summary || '（无正文）')
          )
        ) : null,

        createOpen ? h(CreateDialog, { users, onClose: () => setCreateOpen(false), onSubmit: createTask, busy, defaultAssignee: user && user.id })
          : null
      );
    }

    function AnnRow(props) {
      return h('div', {
        style: { display: 'flex', gap: 8, alignItems: 'baseline', padding: '5px 4px', borderBottom: '1px solid var(--dsw-alias-border-l1)', cursor: 'pointer' },
        onClick: props.onOpen,
      },
        props.pinned ? h(Tag, { tone: 'brand' }, '置顶') : null,
        h('span', { style: { flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, props.item.title),
        h('span', { style: { fontSize: 11, color: 'var(--dsw-alias-label-secondary)', flex: 'none' } }, props.item.category || '')
      );
    }

    function CreateDialog(props) {
      const [form, setForm] = useState({ title: '', description: '', priority: 'mid', due_date: '', assignee_id: props.defaultAssignee });
      function set(key, value) {
        setForm((f) => ({ ...f, [key]: value }));
      }
      function submit() {
        if (!form.title.trim()) return;
        props.onSubmit(form);
      }
      return h('div', { style: overlay, onClick: props.onClose },
        h('div', { style: sheet, onClick: (e) => e.stopPropagation() },
          h('div', { style: { display: 'flex', alignItems: 'center', marginBottom: 12 } },
            h('div', { style: { flex: 1, fontWeight: 600 } }, '新建任务'),
            h('button', { onClick: props.onClose, style: btnSm }, '关闭')
          ),
          h('div', { style: rowGap },
            h('label', { style: label }, '标题'),
            h('input', { style: input, value: form.title, onChange: (e) => set('title', e.target.value), placeholder: '任务标题' }),
            h('label', { style: label }, '任务详情'),
            h('textarea', { style: { ...input, minHeight: 64, resize: 'vertical' }, value: form.description, onChange: (e) => set('description', e.target.value) }),
            h('div', { style: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 } },
              h('div', null,
                h('label', { style: label }, '优先级'),
                h('select', { style: input, value: form.priority, onChange: (e) => set('priority', e.target.value) },
                  Object.keys(PRIORITY).map((p) => h('option', { key: p, value: p }, PRIORITY[p])))
              ),
              h('div', null,
                h('label', { style: label }, '截止日期'),
                h('input', { type: 'date', style: input, value: form.due_date, onChange: (e) => set('due_date', e.target.value) })
              )
            ),
            props.users && props.users.length
              ? h('div', null,
                  h('label', { style: label }, '负责人'),
                  h('select', { style: input, value: form.assignee_id || '', onChange: (e) => set('assignee_id', Number(e.target.value)) },
                    props.users.map((u) => h('option', { key: u.id, value: u.id }, u.name + '（' + u.username + '）')))
                )
              : null,
            h('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 6 } },
              h('button', { onClick: props.onClose, style: btn }, '取消'),
              h('button', { onClick: submit, style: btnPrimary, disabled: props.busy || !form.title.trim() }, props.busy ? '创建中…' : '创建任务')
            )
          )
        )
      );
    }

    return {
      inject: ['slots'],
      apply(ctx) {
        ctx.slots.inject('sidebar.panellist', () => ctx.slots.register({
          name: 'sidebar.panellist', id: 'dept-system', order: 8, label: '部门系统',
        }, SidebarIcon));
        ctx.slots.inject('main', () => ctx.slots.register({
          name: 'main', key: 'dept-system',
        }, Panel));
      },
    };
  },
});
