import axios from 'axios'
import { ElMessage } from 'element-plus'
import { clearAuth, getToken } from '../utils/auth'

const http = axios.create({
  baseURL: '/api',
  timeout: 120000
})

// 每个请求自动带 token。以前这里是写死的 X-User-Id: 'hr'，
// 那等于谁都能自称 hr，限流和审计都形同虚设。
http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body && body.code !== 0) {
      ElMessage.error(body.message || '请求失败')
      return Promise.reject(new Error(body.message || '请求失败'))
    }
    return body.data
  },
  (error) => {
    const status = error.response?.status
    const body = error.response?.data

    // token 过期或被改密钥踢下线：清掉本地登录态，整页跳登录。
    // 用整页跳转而不是 router.push，是为了把所有组件状态一起清干净。
    if (status === 401) {
      clearAuth()
      if (!window.location.pathname.startsWith('/login')) {
        const redirect = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.href = `/login?redirect=${redirect}`
      }
    }

    const msg = body?.message || error.message || '网络异常'
    ElMessage.error(msg)
    return Promise.reject(error)
  }
)

export const authApi = {
  login: (username, password) => http.post('/auth/login', { username, password }),
  me: () => http.get('/auth/me'),
  // 成功后会踢掉该用户所有已签发的 token（含当前这个），调用方必须回登录页
  changePassword: (oldPassword, newPassword) =>
    http.put('/auth/password', { oldPassword, newPassword })
}

export const jobApi = {
  list: (params) => http.get('/jobs', { params }),
  detail: (id) => http.get(`/jobs/${id}`),
  create: (data) => http.post('/jobs', data),
  update: (id, data) => http.put(`/jobs/${id}`, data),
  updateStatus: (id, status) => http.put(`/jobs/${id}/status`, { status }),
  board: (id, params) => http.get(`/jobs/${id}/applications`, { params }),
  top: (id, n = 20) => http.get(`/jobs/${id}/top`, { params: { n } })
}

export const resumeApi = {
  list: (params) => http.get('/resumes', { params }),
  detail: (id) => http.get(`/resumes/${id}`),
  status: (id) => http.get(`/resumes/${id}/status`),
  retry: (id) => http.post(`/resumes/${id}/retry`),
  /** 就这份简历的原文提问：后端走 RAG（切片检索 + 生成），一次几十秒也可能 */
  ask: (id, question) => http.post(`/resumes/${id}/ask`, { question }),
  upload: (file, onProgress) => {
    const form = new FormData()
    form.append('file', file)
    return http.post('/resumes', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress
    })
  },
  batchUpload: (files) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    return http.post('/resumes/batch', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  }
}

export const applicationApi = {
  apply: (jobId, resumeId) => http.post('/applications', { jobId, resumeId }),
  detail: (id) => http.get(`/applications/${id}`)
}

/** 自然语言查询：一次问句后端会跑 3-5 轮 LLM，慢是正常的，别把超时设短 */
export const agentApi = {
  query: (question, conversationId) =>
    http.post('/agent/query', { question, conversationId })
}

/** 求职者侧（官网投递），匿名接口。带不带 token 都不影响，后端放行 */
export const publicApi = {
  job: (jobId) => http.get(`/public/jobs/${jobId}`),
  apply: ({ jobId, name, phone, email, file }) => {
    const form = new FormData()
    form.append('jobId', jobId)
    if (name) form.append('name', name)
    if (phone) form.append('phone', phone)
    if (email) form.append('email', email)
    form.append('file', file)
    return http.post('/public/applications', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  }
}

export default http
