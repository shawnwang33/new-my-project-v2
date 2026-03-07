import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '../layout/MainLayout.vue'
import Login from '../views/Login.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: Login
    },
    {
      path: '/',
      component: MainLayout,
      // 嵌套路由：这些组件会渲染到 MainLayout 的 <router-view> 中
      children: [
        {
          path: '/home', // 默认子路由
          name: 'Home',
          component: () => import('../views/Home.vue')
        },
        {
          path: 'sys/staff',
          name: 'Staff',
          component: () => import('../views/Staff.vue')
        },
        {
          path: 'sys/dept',
          name: 'Dept',
          component: () => import('../views/Dept.vue')
        }
      ]
    }
  ]
})

// 路由守卫：检查登录状态
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('auth_token')
  if (to.path !== '/login' && !token) {
    next('/login') // 没 Token，强制去登录
  } else {
    next() // 放行
  }
})

export default router