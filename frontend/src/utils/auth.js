/**
 * 登录态只存两样：token 和用户信息。
 *
 * 放 localStorage 而不是内存：刷新页面不该把人踢出去。
 * 不放 Cookie：后端是无状态 Bearer 认证，不依赖 Cookie，也就没有 CSRF 问题。
 */

const TOKEN_KEY = 'rs_token'
const USER_KEY = 'rs_user'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setAuth(token, user) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  }
  localStorage.setItem(USER_KEY, JSON.stringify(user || null))
}

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function isLoggedIn() {
  return !!getToken()
}
