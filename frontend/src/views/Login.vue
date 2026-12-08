<template>
  <div class="login-container">
    <el-card class="login-card" shadow="always">
      <template #header>
        <div class="login-header">
          <h2>用户登录</h2>
        </div>
      </template>

      <el-form
        ref="loginFormRef"
        :model="loginForm"
        :rules="loginRules"
        label-position="top"
        @keyup.enter="handleLogin"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="loginForm.username"
            placeholder="请输入用户名"
            :prefix-icon="User"
            size="large"
          />
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="请输入密码"
            :prefix-icon="Lock"
            size="large"
            show-password
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="large"
            class="login-button"
            :loading="loading"
            @click="handleLogin"
          >
            登录
          </el-button>
        </el-form-item>

        <div class="login-footer">
          <span>还没有账号？</span>
          <el-link type="primary" @click="goRegister">去注册</el-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useUserStore } from '../stores/user.js'

const router = useRouter()
const userStore = useUserStore()
const loginFormRef = ref(null)
const loading = ref(false)

const loginForm = reactive({
  username: '',
  password: ''
})

const loginRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 20, message: '用户名长度应为2-20位', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 2, max: 20, message: '密码长度应为2-20位', trigger: 'blur' }
  ]
}

const handleLogin = async () => {
  if (!loginFormRef.value) return

  try {
    await loginFormRef.value.validate()
    loading.value = true

    await userStore.login(loginForm)
    ElMessage.success('登录成功')
    router.push('/')
  } catch (error) {
    if (!error) return
    // 表单校验错误
    if (error?.message && error?.response === undefined && error?.config === undefined) {
      // 这是 el-form validate 的拒绝，不需要显示错误消息（表单已有红色提示）
      return
    }
    // 从后端返回的具体错误消息
    if (error?.response?.data?.message) {
      ElMessage.error(error.response.data.message)
    } else if (error?.message && error.message !== 'cancel') {
      ElMessage.error(error.message)
    } else if (error?.response?.status) {
      // 网络/服务器异常
      if (error.response.status >= 500) {
        ElMessage.error('服务器异常，请稍后重试')
      } else {
        ElMessage.error('登录失败，请检查网络连接')
      }
    } else if (error?.code === 'ERR_NETWORK' || error?.message?.includes('Network Error')) {
      ElMessage.error('无法连接到服务器，请检查网络连接')
    } else if (error?.code === 'ECONNABORTED' || error?.message?.includes('timeout')) {
      ElMessage.error('请求超时，请稍后重试')
    } else {
      ElMessage.error('登录失败，请稍后重试')
    }
  } finally {
    loading.value = false
  }
}

const goRegister = () => {
  router.push('/register')
}
</script>

<style scoped>
.login-container {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #10b981 0%, #059669 50%, #047857 100%);
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 420px;
  border-radius: 16px;
}

.login-header {
  text-align: center;
  color: #059669;
}

.login-header h2 {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
}

.login-button {
  width: 100%;
  background: linear-gradient(135deg, #10b981, #059669);
  border: none;
  font-size: 16px;
  font-weight: 500;
}

.login-button:hover {
  background: linear-gradient(135deg, #34d399, #10b981);
}

.login-footer {
  text-align: center;
  margin-top: 16px;
  color: #6b7280;
  font-size: 14px;
}
</style>
