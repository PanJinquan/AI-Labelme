<template>
  <div class="settings-view">
    <header class="settings-view-header">
      <div class="header-left">
        <el-button class="goback-button" @click="router.push('/')">
          <div style="font-size: 18px;padding-right: 4px"><</div>返回
        </el-button>
      </div>
      <div class="header-center">
        <span class="status-chip">
          <div style="font-size: 18px;">⚙</div>系统配置
        </span>
      </div>
      <div class="header-right"></div>
    </header>

    <div class="settings-view-body">
      <section class="panel-section">
        <div class="panel-section-title panel-collapse-title" @click="systemInfoExpanded = !systemInfoExpanded">
          <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': systemInfoExpanded }">
            <ArrowRight />
          </el-icon>
          &nbsp;🖥︎&nbsp;&nbsp;系统信息
        </div>
        <template v-if="systemInfoExpanded">
        <div class="panel-section-subtitle">当前系统信息</div>
        <div class="info-card">
          <div class="info-item">
            <span class="info-label">名称</span>
            <span class="info-value">AI-Labelme {{ version }}</span>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">
          <div class="info-item">
            <span class="info-label">时间</span>
            <span class="info-value">{{ buildTime }}</span>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">
          <div class="info-item" v-if="serverInfo">
            <span class="info-label">系统</span>
            <span class="info-value">{{ serverInfo.os.system }} {{ serverInfo.os.release }} , {{ serverInfo.os.machine }}</span>
          </div>
        </div>

        <div class="server-info-grid" v-if="serverInfo">
          <!-- CPU -->
          <div class="info-card">
            <div class="info-card-title">CPU</div>
            <div class="info-item">
              <span class="info-label">型号</span>
              <span class="info-value" :title="serverInfo.cpu.model">{{ serverInfo.cpu.model }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">使用率</span>
              <span class="info-value">
                <el-progress
                  :percentage="serverInfo.cpu.usage_percent"
                  :color="cpuProgressColor(serverInfo.cpu.usage_percent)"
                  :stroke-width="8"
                />
              </span>
            </div>
            <div class="info-item">
              <span class="info-label">逻辑核心</span>
              <span class="info-value">{{ serverInfo.cpu.logical_count }} 核</span>
            </div>
            <div class="info-item">
              <span class="info-label">物理核心</span>
              <span class="info-value">{{ serverInfo.cpu.physical_count }} 核</span>
            </div>
          </div>

          <!-- 内存 -->
          <div class="info-card">
            <div class="info-card-title">内存</div>
            <div class="info-item">
              <span class="info-label">型号</span>
              <span class="info-value">{{ serverInfo.memory.model }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">使用率</span>
              <span class="info-value">
                <el-progress
                  :percentage="serverInfo.memory.usage_percent"
                  :color="memoryProgressColor(serverInfo.memory.usage_percent)"
                  :stroke-width="8"
                />
              </span>
            </div>
            <div class="info-item">
              <span class="info-label">已用 / 总量</span>
              <span class="info-value">{{ serverInfo.memory.used }} / {{ serverInfo.memory.total }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">可用</span>
              <span class="info-value">{{ serverInfo.memory.free }}</span>
            </div>
          </div>

          <!-- 磁盘 -->
          <div class="info-card">
            <div class="info-card-title">存储</div>
            <div class="info-item">
              <span class="info-label">型号</span>
              <span class="info-value">{{ serverInfo.disk.model }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">使用率</span>
              <span class="info-value">
                <el-progress
                  :percentage="serverInfo.disk.usage_percent"
                  :color="diskProgressColor(serverInfo.disk.usage_percent)"
                  :stroke-width="8"
                />
              </span>
            </div>
            <div class="info-item">
              <span class="info-label">已用 / 总量</span>
              <span class="info-value">{{ serverInfo.disk.used }} / {{ serverInfo.disk.total }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">可用</span>
              <span class="info-value">{{ serverInfo.disk.free }}</span>
            </div>
          </div>

          <!-- GPU -->
          <div class="info-card">
            <div class="info-card-title">GPU</div>
            <div class="info-item">
              <span class="info-label">型号</span>
              <span class="info-value">{{ serverInfo.gpu.name }}</span>
            </div>
            <!-- <div class="info-item">
              <span class="info-label">利用率</span>
              <span class="info-value">
                <el-progress
                  :percentage="serverInfo.gpu.usage_percent"
                  :color="gpuProgressColor(serverInfo.gpu.usage_percent)"
                  :stroke-width="8"
                />
              </span>
            </div> -->
            <div class="info-item">
              <span class="info-label">使用率</span>
              <span class="info-value">
                <el-progress
                  :percentage="serverInfo.gpu.memory_usage_percent"
                  :color="gpuProgressColor(serverInfo.gpu.memory_usage_percent)"
                  :stroke-width="8"
                />
              </span>
            </div>
            <div class="info-item">
              <span class="info-label">已用 / 总量</span>
              <span class="info-value">{{ serverInfo.gpu.memory_used }} / {{ serverInfo.gpu.memory_total }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">可用</span>
              <span class="info-value">{{ serverInfo.gpu.memory_free }}</span>
            </div>
          </div>
        </div>
        <div v-else-if="serverInfoError" class="info-card" style="color: #f56c6c;">
          {{ serverInfoError }}
        </div>
        <div v-else class="info-card" style="color: #999;">
          正在加载服务器信息...
        </div>
        <div class="server-info-actions">
          <el-button size="small" :loading="loadingServerInfo" @click="fetchServerInfo">
            🔄 刷新
          </el-button>
        </div>
        </template>
      </section>

      <section class="panel-section copyright-section">
        <div class="panel-section-title panel-collapse-title" @click="copyrightExpanded = !copyrightExpanded">
          <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': copyrightExpanded }">
            <ArrowRight />
          </el-icon>
          📜 版权说明
        </div>
        <template v-if="copyrightExpanded">
        <div class="panel-section-subtitle">关于本软件的版权信息。</div>
        <div class="info-card">
          <div class="info-item">
            <span class="info-label">版权</span>
            <span class="info-value">&copy; 2026 PKing. All rights reserved.</span>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">
          <div class="info-item">
            <span class="info-label">邮箱</span>
            <span class="info-value">390737991@qq.com</span>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">
          <div class="info-item">
            <span class="info-label">咨询</span>
            <span class="info-value" style="color: #666; font-size: 13px;">如有数据标注、模型开发等商务需求，可直接邮箱沟通。</span>
          </div>
        </div>
        <div class="copyright-image">
          <img src="../assets/copyright.png" alt="copyright" />
        </div>
        </template>
      </section>

      <section class="panel-section account-section">
        <div class="panel-section-title panel-collapse-title" @click="accountExpanded = !accountExpanded">
          <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': accountExpanded }">
            <ArrowRight />
          </el-icon>
          👤 账户管理
        </div>
        <template v-if="accountExpanded">
        <div class="panel-section-subtitle">查看和管理当前登录账户信息。</div>
        <div class="info-card">
          <!-- 用户名：始终只读 -->
          <div class="info-item">
            <span class="info-label">用户</span>
            <span class="info-value">{{ userStore.userInfo?.username || '-' }}</span>
            <el-tag v-if="userStore.userInfo?.username" size="small" type="info" class="readonly-tag">不可修改</el-tag>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">

          <!-- 姓名：编辑模式下可修改 -->
          <div class="info-item">
            <span class="info-label">姓名</span>
            <template v-if="editingProfile">
              <el-input v-model="profileForm.name" size="small" style="width: 300px" maxlength="20" />
            </template>
            <template v-else>
              <span class="info-value">{{ userStore.userInfo?.name || '-' }}</span>
            </template>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">

          <!-- 邮箱：编辑模式下可修改 -->
          <div class="info-item">
            <span class="info-label">邮箱</span>
            <template v-if="editingProfile">
              <el-input v-model="profileForm.email" size="small" style="width: 300px" maxlength="100" />
            </template>
            <template v-else>
              <span class="info-value">{{ userStore.userInfo?.email || '-' }}</span>
            </template>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">

          <!-- 手机号：编辑模式下可修改 -->
          <div class="info-item">
            <span class="info-label">手机</span>
            <template v-if="editingProfile">
              <el-input v-model="profileForm.phone" size="small" style="width: 300px" maxlength="11" />
            </template>
            <template v-else>
              <span class="info-value">{{ userStore.userInfo?.phone || '-' }}</span>
            </template>
          </div>
          <hr style="width: 100%; border: none; height: 1px; background-color: #cccccc; margin: 0 auto;">

          <!-- 角色：始终只读 -->
          <div class="info-item">
            <span class="info-label">角色</span>
            <el-tag :type="userStore.userInfo?.role === 'admin' ? 'danger' : 'info'">
              {{ userStore.userInfo?.role === 'admin' ? '管理员' : '普通用户' }}
            </el-tag>
            <el-tag size="small" type="info" class="readonly-tag">不可修改</el-tag>
          </div>
        </div>
        <div class="account-actions">
          <template v-if="editingProfile">
            <el-button class="action-button" type="primary" :loading="savingProfile" @click="handleSaveProfile">
              <el-icon><Check /></el-icon>
              保存
            </el-button>
            <el-button class="action-button" @click="cancelEditProfile">
              取消
            </el-button>
          </template>
          <template v-else>
            <el-button
              v-if="userStore.userInfo?.role === 'admin'"
              class="action-button"
              type="info"
              @click="router.push('/user-management')"
            >
              <el-icon><UserFilled /></el-icon>
              用户管理
            </el-button>
            <el-button class="action-button" @click="startEditProfile">
              <el-icon><Edit /></el-icon>
              编辑资料
            </el-button>
          </template>
          <el-button class="action-button" @click="showChangePasswordDialog">
            🔒 修改密码
          </el-button>
          <el-button class="action-button" type="danger" @click="handleLogout">
            ⤴︎ 退出登录
          </el-button>
        </div>
        </template>
      </section>

      <!-- 修改密码对话框 -->
      <el-dialog
        v-model="passwordDialogVisible"
        title="修改密码"
        width="400px"
        :close-on-click-modal="false"
      >
        <el-form
          ref="passwordFormRef"
          :model="passwordForm"
          :rules="passwordRules"
          label-width="100px"
        >
          <el-form-item label="原密码" prop="oldPassword">
            <el-input
              v-model="passwordForm.oldPassword"
              type="password"
              placeholder="请输入原密码"
              show-password
            />
          </el-form-item>
          <el-form-item label="新密码" prop="newPassword">
            <el-input
              v-model="passwordForm.newPassword"
              type="password"
              placeholder="请输入新密码（2-20位）"
              show-password
            />
          </el-form-item>
          <el-form-item label="确认密码" prop="confirmPassword">
            <el-input
              v-model="passwordForm.confirmPassword"
              type="password"
              placeholder="请再次输入新密码"
              show-password
            />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="passwordDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handleChangePassword">确定</el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Edit, UserFilled, ArrowRight } from '@element-plus/icons-vue'
import request from '../utils/request.js'

const router = useRouter()
const userStore = useUserStore()

const version = '2.0.0'
const buildTime = '2026-07-09'

// 修改密码相关
const passwordDialogVisible = ref(false)
const passwordFormRef = ref(null)
const passwordForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: ''
})

// 编辑资料相关
const editingProfile = ref(false)
const savingProfile = ref(false)
const profileForm = reactive({
  name: '',
  email: '',
  phone: ''
})

const validateConfirmPassword = (rule, value, callback) => {
  if (value !== passwordForm.newPassword) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const passwordRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 2, max: 20, message: '密码长度必须为2-20位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

function showChangePasswordDialog() {
  passwordForm.oldPassword = ''
  passwordForm.newPassword = ''
  passwordForm.confirmPassword = ''
  passwordDialogVisible.value = true
}

// ---- 编辑资料 ----
function startEditProfile() {
  const info = userStore.userInfo
  profileForm.name = info?.name || ''
  profileForm.email = info?.email || ''
  profileForm.phone = info?.phone || ''
  editingProfile.value = true
}

function cancelEditProfile() {
  editingProfile.value = false
}

async function handleSaveProfile() {
  // 简单校验
  if (!profileForm.name || !profileForm.name.trim()) {
    ElMessage.warning('姓名不能为空')
    return
  }
  if (!profileForm.email || !profileForm.email.trim()) {
    ElMessage.warning('邮箱不能为空')
    return
  }
  if (!profileForm.phone || !profileForm.phone.trim()) {
    ElMessage.warning('手机号不能为空')
    return
  }

  savingProfile.value = true
  try {
    const payload = {
      name: profileForm.name.trim(),
      email: profileForm.email.trim(),
      phone: profileForm.phone.trim(),
    }
    const res = await request.put('/auth/profile', payload)
    const updated = res.data || res
    // 更新 store 中的用户信息
    userStore.setUserInfo(updated)
    ElMessage.success('资料更新成功')
    editingProfile.value = false
  } catch (e) {
    ElMessage.error(e?.message || '资料更新失败')
  } finally {
    savingProfile.value = false
  }
}

async function handleChangePassword() {
  if (!passwordFormRef.value) return
  
  await passwordFormRef.value.validate(async (valid) => {
    if (valid) {
      try {
        await request.post('/auth/change-password', {
          oldPassword: passwordForm.oldPassword,
          newPassword: passwordForm.newPassword
        })
        ElMessage.success('密码修改成功，请重新登录')
        passwordDialogVisible.value = false
        userStore.logout()
        router.push('/login')
      } catch (error) {
        // 后端返回的具体错误信息（request.js 拦截器已放入 error.message）
        if (error?.message && error.message !== 'cancel') {
          ElMessage.error(error.message)
        } else if (error?.response?.status >= 500) {
          ElMessage.error('服务器异常，请稍后重试')
        } else if (error?.code === 'ERR_NETWORK' || error?.message?.includes('Network Error')) {
          ElMessage.error('无法连接到服务器，请检查网络连接')
        } else if (error?.code === 'ECONNABORTED' || error?.message?.includes('timeout')) {
          ElMessage.error('请求超时，请稍后重试')
        } else {
          ElMessage.error('密码修改失败')
        }
      }
    }
  })
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    userStore.logout()
    ElMessage.success('已退出登录')
    router.push('/login')
  } catch {
    // 用户取消
  }
}

function isInputElement(target) {
  if (!target) return false
  const inputTypes = ['INPUT', 'TEXTAREA', 'SELECT']
  return inputTypes.includes(target.tagName) || target.isContentEditable
}

function onKeyDown(e) {
  if (passwordDialogVisible.value) {
    if (e.key === 'Enter') {
      e.preventDefault()
      handleChangePassword()
      return
    }
    if (e.key === 'Delete' && !isInputElement(e.target)) {
      e.preventDefault()
      passwordDialogVisible.value = false
      return
    }
  }
}

// ---- 服务器系统信息 ----
const serverInfo = ref(null)
const serverInfoError = ref('')
const loadingServerInfo = ref(false)
const systemInfoExpanded = ref(false)
const copyrightExpanded = ref(true)
const accountExpanded = ref(true)

function cpuProgressColor(percent) {
  if (percent >= 90) return '#f56c6c'
  if (percent >= 70) return '#e6a23c'
  return '#67c23a'
}

function memoryProgressColor(percent) {
  if (percent >= 90) return '#f56c6c'
  if (percent >= 70) return '#e6a23c'
  return '#67c23a'
}

function diskProgressColor(percent) {
  if (percent >= 90) return '#f56c6c'
  if (percent >= 70) return '#e6a23c'
  return '#67c23a'
}

function gpuProgressColor(percent) {
  if (percent >= 90) return '#f56c6c'
  if (percent >= 70) return '#e6a23c'
  return '#67c23a'
}

async function fetchServerInfo() {
  loadingServerInfo.value = true
  serverInfoError.value = ''
  try {
    const res = await request.get('/system/info')
    serverInfo.value = res.data || res
  } catch (e) {
    serverInfoError.value = e?.message || '获取服务器信息失败'
  } finally {
    loadingServerInfo.value = false
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
  fetchServerInfo()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
})
</script>

<style scoped>

:deep(.el-button:focus-visible),
:deep(.el-button:focus),
:deep(button:focus-visible),
button:focus-visible {
  outline: none;
  box-shadow: none;
}

/* 整体布局 - 参考 Settings.vue */
.settings-view {
  --panel-bg: rgba(255, 255, 255, 0.96);
  --panel-border: #dddddd;
  --panel-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
  --text-color: #111111;
  --green1: #4bb26b;
  --green2: #4bb240;
  --white: #f7fbf8;
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  padding: 0px;
  gap: 2px;
  box-sizing: border-box;
  background: var(--page-bg);
  color: var(--text-color);
}

/* 顶部导航栏 */
.settings-view-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px;
  background: var(--green1);
  border-radius: 5px;
  color: var(--white);
}

.header-left,
.header-right {
  display: flex;
  align-items: center;
  flex: 1;
}

.header-right {
  justify-content: flex-end;
}

.header-center {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
}

.goback-button {
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent; /* 改为透明 */
  height: 30px;
  font-size: 14px;
  font-weight: 500;
  color: whitesmoke;
}

.goback-button:hover {
  font-weight: 700;
  background: transparent; /* 改为透明 */
  color: #ffffff;
  transform: translateY(-1px);
}

.status-chip {
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent; /* 改为透明 */
  height: 30px;
  font-size: 14px;
  font-weight: 700;
  line-height: 1;
  color: whitesmoke;
}

/* 主体内容 */
.settings-view-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 0;
}

.panel-section {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: var(--panel-bg);
  border: 1px solid var(--panel-border);
  border-radius: 5px;
  box-shadow: var(--panel-shadow);
}

.panel-section-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color);
}

.panel-collapse-title {
  cursor: pointer;
  user-select: none;
  display: flex;
  align-items: center;
  gap: 6px;
  line-height: 1;
}

.collapse-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: #999;
  transition: transform 0.25s ease;
}

.collapse-arrow--open {
  transform: rotate(90deg);
}

.panel-section-subtitle {
  font-size: 13px;
  color: #666;
  margin-bottom: 4px;
}

/* 信息卡片 */
.info-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  background: #ffffff;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
}

.info-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.info-label {
  font-size: 13px;
  font-weight: 700;
  color: #333;
  min-width: 100px;
}

.info-value {
  font-size: 14px;
  color: var(--text-color);
  word-break: break-all;
}


/* 账户管理区域 */
.account-section {
  margin-top: 0px;
}

.account-actions {
  justify-content: center;
  display: flex;
  gap: 12px;
  margin-top: 8px;
}

.action-button {
  font-weight: 500;
}

.readonly-tag {
  margin-left: 8px;
}

/* 服务器信息区域 */
.server-info-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

.server-info-grid .info-card {
  padding: 10px 12px;
  gap: 6px;
}

.server-info-grid .info-card-title {
  font-size: 13px;
  font-weight: 700;
  color: #333;
  margin-bottom: 4px;
  padding-bottom: 6px;
  border-bottom: 1px solid #eeeeee;
}

.server-info-grid .info-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.server-info-grid .info-label {
  font-size: 12px;
  color: #888;
  min-width: 100px;
  font-weight: 400;
}

.server-info-grid .info-value {
  font-size: 13px;
  color: var(--text-color);
  flex: 1;
  min-width: 0;
}

.server-info-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
}

/* 版权说明 */
.copyright-image {
  display: flex;
  justify-content: center;
}

.copyright-image img {
  max-width: 100%;
  border-radius: 5px;
  width: 100px;
  height: 100px;
}
</style>
