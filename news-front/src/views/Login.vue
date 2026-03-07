<template>
  <div class="login-container">
    <el-card class="login-card">
      <template #header>
        <div class="login-header">
          <h2>新闻推荐系统</h2>
          <p class="subtitle">管理员登录</p>
        </div>
      </template>
      <el-form :model="loginForm" size="large">
        <el-form-item>
          <el-input v-model="loginForm.username" placeholder="用户名 (admin)" prefix-icon="User" />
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
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router' // 引入路由钩子
import { ElMessage } from 'element-plus'

const router = useRouter()
const loading = ref(false)
const loginForm = reactive({ username: '', password: '' })

const handleLogin = async () => {
  if (loginForm.username !== 'admin' || loginForm.password !== '123456') {
    return ElMessage.error('账号或密码错误 (admin/123456)')
  }
  
  loading.value = true
  // 模拟请求延迟
  await new Promise(resolve => setTimeout(resolve, 500))
  
  ElMessage.success('登录成功')
  localStorage.setItem('auth_token', 'mock-token-123') // 存储 Token
  router.push('/') // 跳转到首页
  loading.value = false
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