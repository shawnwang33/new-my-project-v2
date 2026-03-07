<template>
  <div class="login-container">
    <el-card class="login-card">
      <template #header>
        <div class="login-header">
          <h2>新闻推荐系统</h2>
          <p class="subtitle">{{ roleLabel }}登录</p>
        </div>
      </template>
      <el-form :model="loginForm" size="large">
        <el-form-item>
          <el-radio-group v-model="loginForm.role" style="width: 100%">
            <el-radio-button label="user">用户</el-radio-button>
            <el-radio-button label="admin">管理员</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item>
          <el-input v-model="loginForm.username" :placeholder="`账号 (${accountConfig.accountExample})`" prefix-icon="User" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="loginForm.password" type="password" placeholder="密码 (123456)" prefix-icon="Lock" show-password />
        </el-form-item>
        <el-button type="primary" :loading="loading" style="width: 100%" @click="handleLogin">登录</el-button>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router' // 引入路由钩子
import { ElMessage } from 'element-plus'
import axios from 'axios'

const router = useRouter()
const loading = ref(false)
const loginForm = reactive({ role: 'user', username: '', password: '' })

const roleMap = {
  user: { roleName: '用户', accountExample: 'user' },
  admin: { roleName: '管理员', accountExample: 'admin' }
}

const accountConfig = computed(() => roleMap[loginForm.role])
const roleLabel = computed(() => accountConfig.value.roleName)

const handleLogin = async () => {
  if (!loginForm.username || !loginForm.password) {
    return ElMessage.error('请输入账号和密码')
  }

  loading.value = true
  try {
    const res = await axios.post('/api/user', {
      role: loginForm.role,
      account: loginForm.username,
      password: loginForm.password
    })

    if (res.data.code !== 1) {
      return ElMessage.error(res.data.msg || '登录失败')
    }

    const data = res.data.data || {}
    localStorage.setItem('auth_token', data.token || 'mock-token-123')
    localStorage.setItem('auth_role', data.role || loginForm.role)
    localStorage.setItem('auth_account', data.account || loginForm.username)
    ElMessage.success(`${roleLabel.value}登录成功`)
    router.push('/')
  } catch (error) {
    ElMessage.error('网络请求异常')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-container {
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background-color: #2b3649;
}
.login-card { width: 400px; }
.login-header { text-align: center; }
</style>
