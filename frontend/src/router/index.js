import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from '../utils/auth'

const routes = [
  // 登录页：独立布局，无侧边栏
  {
    path: '/login',
    name: 'login',
    component: () => import('../views/Login.vue'),
    meta: { title: '登录', public: true }
  },

  // HR 后台：默认落在候选人看板，HR 打开就能看到分数排行
  { path: '/', redirect: '/board' },
  {
    path: '/board/:jobId?',
    name: 'board',
    component: () => import('../views/CandidateBoard.vue'),
    meta: { title: '候选人看板' }
  },
  {
    path: '/jobs',
    name: 'jobs',
    component: () => import('../views/JobList.vue'),
    meta: { title: '岗位管理' }
  },
  {
    path: '/resumes',
    name: 'resumes',
    component: () => import('../views/ResumeUpload.vue'),
    meta: { title: '简历库' }
  },
  {
    path: '/agent',
    name: 'agent',
    component: () => import('../views/AgentChat.vue'),
    meta: { title: 'AI 查询' }
  },
  {
    path: '/applications/:id',
    name: 'application',
    component: () => import('../views/ApplicationDetail.vue'),
    meta: { title: '匹配详情' }
  },

  // 求职者侧：独立布局，没有后台导航，也不需要登录
  {
    path: '/apply/:jobId',
    name: 'apply',
    component: () => import('../views/ApplyPage.vue'),
    meta: { title: '投递简历', public: true }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

/**
 * 全局守卫：非 public 页面必须有 token。
 *
 * 只做"有没有 token"的初筛，不做有效性校验——token 可能过期或被撤，
 * 真正的判定在后端。这里拦的是"压根没登录就去点后台链接"的情况，
 * 让用户直接看到登录页，而不是先看一屏报错。
 */
router.beforeEach((to) => {
  if (to.meta.public === true) {
    // 已登录还去登录页，直接送回后台
    if (to.path === '/login' && getToken()) {
      return { path: '/board' }
    }
    return true
  }
  if (!getToken()) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 简历智能筛选` : '简历智能筛选与岗位匹配系统'
})

export default router
