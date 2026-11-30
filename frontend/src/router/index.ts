import { createRouter, createWebHashHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      children: [
        { path: '', redirect: '/dashboard' },
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: '数据总览', subtitle: '部门任务与效能总览' } },
        { path: 'tasks', name: 'tasks', component: () => import('@/views/TasksView.vue'), meta: { title: '任务管理', subtitle: '任务全生命周期与过程留痕' } },
        { path: 'worklogs', name: 'worklogs', component: () => import('@/views/WorklogsView.vue'), meta: { title: '工作日志', subtitle: '工作记录、AI 解析与阶段总结' } },
        { path: 'analysis', name: 'analysis', component: () => import('@/views/AnalysisView.vue'), meta: { title: '绩效分析', subtitle: '月度绩效参考意见' } },
        { path: 'kpi', name: 'kpi', component: () => import('@/views/KpiView.vue'), meta: { title: '效能 KPI', subtitle: '周期效能排名与任务拆解', adminOnly: true } },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/KnowledgeView.vue'), meta: { title: '知识库', subtitle: '制度、方案与经验沉淀' } },
        { path: 'users', name: 'users', component: () => import('@/views/UsersView.vue'), meta: { title: '成员管理', subtitle: '成员账号与角色权限', managerOnly: true } },
        { path: 'settings', name: 'settings', component: () => import('@/views/SettingsView.vue'), meta: { title: '系统设置', subtitle: 'AI 服务与系统配置', adminOnly: true } },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.path !== '/login' && !auth.token) return '/login'
  if (to.meta.managerOnly && !auth.isManager) return '/dashboard'
  if (to.meta.adminOnly && auth.user?.role !== 'admin') return '/dashboard'
  return true
})

export default router
