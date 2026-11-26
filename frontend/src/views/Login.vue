<template>
  <div class="login-shell">
    <aside class="login-brand">
      <div class="brand-row">
        <div class="brand-mark">筛</div>
        <span class="brand-name">简历智能筛选</span>
      </div>

      <h1>让 AI 做判断<br/>让人做决定</h1>
      <p class="tagline">
        规则分回答"够不够"，语义分回答"对不对"。<br/>
        两个分数分开算，加权后才是最终排名。
      </p>

      <ul class="feature-list">
        <li>LLM 结构化抽取 · 语义匹配打分</li>
        <li>RAG 校准 · Agent 自然语言查询</li>
        <li>JWT 无状态认证 · 按用户限流</li>
      </ul>

      <div class="stack">Spring Boot · Vue 3 · FastAPI · RocketMQ</div>
    </aside>

    <main class="login-main">
      <div class="login-card">
        <h2>登录 HR 后台</h2>
        <p class="sub">使用你的账号继续</p>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          @submit.prevent="submit"
        >
          <el-form-item label="用户名" prop="username">
            <el-input
              v-model="form.username"
              size="large"
              placeholder="请输入用户名"
              autocomplete="username"
              :prefix-icon="User"
            />
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              size="large"
              show-password
              placeholder="请输入密码"
              autocomplete="current-password"
              :prefix-icon="Lock"
              @keyup.enter="submit"
            />
          </el-form-item>

          <el-button
            type="primary"
            size="large"
            class="submit"
            :loading="loading"
            @click="submit"
          >
            登录
          </el-button>
        </el-form>

        <div class="hint">
          <div class="hint-title">演示账号</div>
          <div><code>hr</code> / <code>hr123456</code> · HR</div>
          <div><code>admin</code> / <code>admin123</code> · 管理员</div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { authApi } from '../api'
import { setAuth } from '../utils/auth'

const router = useRouter()
const route = useRoute()

const formRef = ref()
const loading = ref(false)
const form = reactive({ username: '', password: '' })

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

async function submit() {
  if (loading.value) {
    return
  }
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  loading.value = true
  try {
    const data = await authApi.login(form.username, form.password)
    setAuth(data.token, data.user)
    ElMessage.success(`欢迎，${data.user.displayName || data.user.username}`)

    // 只接受站内路径，避免 ?redirect=https://evil.com 这种开放重定向
    const raw = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const target = raw.startsWith('/') && !raw.startsWith('//') ? raw : '/board'
    router.replace(target)
  } catch {
    // 错误提示由 axios 拦截器统一弹出，这里只负责停下 loading
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-shell {
  display: flex;
  height: 100%;
  background: var(--app-bg);
}

.login-brand {
  width: 46%;
  max-width: 560px;
  background: var(--sidebar-bg);
  color: #cbd5e1;
  padding: 56px 52px;
  display: flex;
  flex-direction: column;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 56px;
}

.brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #2f6bff, #6f9bff);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: 700;
}

.brand-name {
  color: #fff;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.login-brand h1 {
  color: #fff;
  font-size: 30px;
  line-height: 1.4;
  margin: 0 0 18px;
  font-weight: 600;
}

.tagline {
  color: #94a3b8;
  line-height: 1.9;
  margin: 0 0 36px;
  font-size: 14px;
}

.feature-list {
  list-style: none;
  padding: 0;
  margin: 0 0 auto;
}

.feature-list li {
  position: relative;
  padding-left: 18px;
  margin-bottom: 12px;
  font-size: 13px;
  color: #cbd5e1;
}

.feature-list li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 7px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #2f6bff;
}

.stack {
  margin-top: 40px;
  font-size: 12px;
  color: #64748b;
  letter-spacing: 0.4px;
}

.login-main {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px;
}

.login-card {
  width: 100%;
  max-width: 380px;
  background: var(--panel-bg);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 36px 34px 28px;
}

.login-card h2 {
  margin: 0 0 6px;
  font-size: 20px;
  font-weight: 600;
}

.login-card .sub {
  margin: 0 0 26px;
  color: var(--text-sub);
  font-size: 13px;
}

.submit {
  width: 100%;
  margin-top: 4px;
}

.hint {
  margin-top: 24px;
  padding: 12px 14px;
  background: #f8fafc;
  border: 1px dashed var(--border);
  border-radius: 8px;
  font-size: 12px;
  color: var(--text-sub);
  line-height: 1.9;
}

.hint-title {
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 2px;
}

.hint code {
  background: #eef2f7;
  padding: 1px 5px;
  border-radius: 4px;
  font-family: ui-monospace, Consolas, monospace;
  color: #334155;
}

@media (max-width: 860px) {
  .login-brand {
    display: none;
  }
}
</style>
