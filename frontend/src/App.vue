<template>
  <!-- 求职者投递页：独立布局，不带后台导航 -->
  <router-view v-if="isPublic"/>

  <!-- HR 后台 -->
  <div v-else class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">筛</div>
        <div class="brand-text">
          <b>简历智能筛选</b>
          <span>HR CONSOLE</span>
        </div>
      </div>

      <router-link
        v-for="item in navs"
        :key="item.path"
        :to="item.path"
        class="nav-item"
        :class="{ active: isActive(item) }"
      >
        <el-icon><component :is="item.icon"/></el-icon>
        <span>{{ item.label }}</span>
      </router-link>

      <div class="spacer"/>

      <el-dropdown v-if="user" trigger="click" class="user-dropdown" @command="onCommand">
        <div class="user-box">
          <div class="avatar">{{ initial }}</div>
          <div class="user-meta">
            <b>{{ user.displayName || user.username }}</b>
            <span>{{ roleLabel }}</span>
          </div>
          <el-icon class="more"><MoreFilled/></el-icon>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="password">
              <el-icon><Key/></el-icon>修改密码
            </el-dropdown-item>
            <el-dropdown-item command="logout" divided>
              <el-icon><SwitchButton/></el-icon>退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <div class="foot">
        <div>Spring Boot · 8080</div>
        <div>FastAPI · 8000</div>
        <div>RocketMQ · 9876</div>
      </div>
    </aside>

    <main class="main">
      <router-view/>
    </main>

    <ChangePasswordDialog v-model="pwdVisible" @changed="onPasswordChanged"/>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { clearAuth, getUser } from './utils/auth'
import ChangePasswordDialog from './components/ChangePasswordDialog.vue'

const route = useRoute()
const router = useRouter()

const navs = [
  { path: '/board', label: '候选人看板', icon: 'DataAnalysis' },
  { path: '/jobs', label: '岗位管理', icon: 'Briefcase' },
  { path: '/resumes', label: '简历库', icon: 'Files' },
  { path: '/agent', label: 'AI 查询', icon: 'ChatDotRound' }
]

const isPublic = computed(() => route.meta.public === true)
const current = computed(() => route.path)

const user = ref(getUser())
// 登录、换账号、退出都会走路由跳转，顺势刷新侧边栏显示
watch(() => route.fullPath, () => {
  user.value = getUser()
})

const roleLabel = computed(() => (user.value?.role === 'ADMIN' ? '管理员' : 'HR'))
const initial = computed(() => (user.value?.displayName || user.value?.username || '?').slice(0, 1))

const pwdVisible = ref(false)

function onCommand(cmd) {
  if (cmd === 'password') {
    pwdVisible.value = true
  } else if (cmd === 'logout') {
    logout()
  }
}

/**
 * 改密码成功后，服务端把 token_version +1，当前 token 已经作废。
 * 这里必须清掉本地登录态回登录页——继续留着只会让下一个请求吃 401。
 */
function onPasswordChanged() {
  pwdVisible.value = false
  clearAuth()
  ElMessage.success('密码已修改，请用新密码重新登录')
  router.replace('/login')
}

async function logout() {
  try {
    await ElMessageBox.confirm('退出后需要重新登录，确定吗？', '退出登录', {
      confirmButtonText: '退出',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  clearAuth()
  router.replace('/login')
}

function isActive(item) {
  if (item.path === '/board') {
    return current.value.startsWith('/board') || current.value.startsWith('/applications')
  }
  return current.value.startsWith(item.path)
}
</script>
