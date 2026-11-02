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
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: '战况速览' } },
        { path: 'tasks', name: 'tasks', component: () => import('@/views/TasksView.vue'), meta: { title: '任务猎场' } },
        { path: 'worklogs', name: 'worklogs', component: () => import('@/views/WorklogsView.vue'), meta: { title: '打卡日记' } },
        { path: 'analysis', name: 'analysis', component: () => import('@/views/AnalysisView.vue'), meta: { title: 'AI 诸葛亮' } },
        { path: 'kpi', name: 'kpi', component: () => import('@/views/KpiView.vue'), meta: { title: '效能排名', adminOnly: true } },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/KnowledgeView.vue'), meta: { title: '草原百宝箱' } },
        { path: 'users', name: 'users', component: () => import('@/views/UsersView.vue'), meta: { title: '草原名册', managerOnly: true } },
        { path: 'settings', name: 'settings', component: () => import('@/views/SettingsView.vue'), meta: { title: '后厨重地', adminOnly: true } },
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
