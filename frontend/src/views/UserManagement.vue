<template>
  <div class="page-container">
    <el-header class="page-header">
      <div class="view-header-left">
        <el-button class="goback-button" @click="router.push('/system-config')">
        <div style="font-size: 18px;padding-right: 4px"><</div>
          返回
      </el-button>
      </div>
      <div class="view-header-center">
        用户管理
      </div>
      <div class="view-header-right"></div>
    </el-header>

    <el-main class="page-main">
      <el-card class="table-card surface-card">
        <template #header>
          <div class="table-header">
            <span>用户列表</span>
            <div class="table-header-actions">
              <el-input
                v-model="searchKeyword"
                placeholder="搜索用户名、姓名、邮箱"
                clearable
                style="width: 260px"
                class="search-input"
                @clear="handleSearch"
                @keyup.enter="handleSearch"
              />
              <el-button class="pill-btn" type="primary" @click="handleSearch">🔍︎查询</el-button>
            </div>
          </div>
        </template>

        <el-table
          v-loading="loading"
          :data="userList"
          class="task-table"
          style="width: 100%"
          stripe
        >
          <el-table-column type="index" label="序号" width="60" align="center" />
          <el-table-column prop="username" label="用户名" width="150" align="center" />
          <el-table-column prop="name" label="姓名" width="150" align="center" />
          <el-table-column prop="email" label="邮箱" width="300" align="center" show-overflow-tooltip />
          <el-table-column prop="phone" label="手机" width="300" align="center" />
          <el-table-column label="角色" width="200" align="center">
            <template #default="scope">
              <el-tag :type="scope.row.role === 'admin' ? 'danger' : 'info'" size="small">
                {{ scope.row.role === 'admin' ? '管理员' : '普通用户' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="200" align="center">
            <template #default="scope">
              {{ formatDateTime(scope.row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" min-width="250" fixed="right" align="center">
            <template #default="scope">
              <el-button link type="primary" size="small" @click="openEditDialog(scope.row)">
                <el-icon><Edit /></el-icon>
                编辑
              </el-button>
              <el-button link type="warning" size="small" @click="handleResetPassword(scope.row)">
                <el-icon><Key /></el-icon>
                重置密码
              </el-button>
              <el-button link type="danger" size="small" @click="handleDeleteUser(scope.row)">
                <el-icon><Delete /></el-icon>
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </el-main>

    <!-- 编辑用户对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      :title="'编辑用户 - ' + editForm.username"
      width="460px"
      :close-on-click-modal="false"
    >
      <el-form :model="editForm" label-width="80px">
        <el-form-item label="用户名">
          <el-input v-model="editForm.username" placeholder="用户名" maxlength="20" :disabled="isEditingAdmin" />
          <span v-if="isEditingAdmin" class="form-hint">admin 用户名不可修改</span>
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="editForm.name" placeholder="姓名" maxlength="20" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="editForm.email" placeholder="邮箱" maxlength="100" />
        </el-form-item>
        <el-form-item label="手机">
          <el-input v-model="editForm.phone" placeholder="手机号" maxlength="11" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="editForm.role" style="width: 100%" :disabled="isEditingAdmin">
            <el-option label="管理员" value="admin" />
            <el-option label="普通用户" value="user" />
          </el-select>
          <span v-if="isEditingAdmin" class="form-hint">admin 角色不可修改</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingEdit" @click="handleSaveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-footer class="page-footer">
      <div class="footer-content">
        <span>E-Mail: 390737991@qq.com</span>
        <span class="footer-separator">|</span>
        <span>Author: PKing</span>
      </div>
    </el-footer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Edit, Delete, Key } from '@element-plus/icons-vue'
import request from '../utils/request.js'

const router = useRouter()

const loading = ref(false)
const userList = ref([])
const searchKeyword = ref('')

const editDialogVisible = ref(false)
const savingEdit = ref(false)
const editForm = ref({
  id: null,
  username: '',
  name: '',
  email: '',
  phone: '',
  role: 'user'
})

const isEditingAdmin = computed(() => editForm.value.username === 'admin')

function formatDateTime(value) {
  if (!value) return '-'
  const str = String(value)
  return str.slice(0, 19).replace('T', ' ')
}

async function fetchUsers() {
  loading.value = true
  try {
    const res = await request.get('/auth/users', {
      params: { search: searchKeyword.value }
    })
    userList.value = res.data || []
  } catch (e) {
    ElMessage.error(e?.message || '获取用户列表失败')
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  fetchUsers()
}

function openEditDialog(row) {
  editForm.value = {
    id: row.id,
    username: row.username || '',
    name: row.name || '',
    email: row.email || '',
    phone: row.phone || '',
    role: row.role || 'user'
  }
  editDialogVisible.value = true
}

async function handleSaveEdit() {
  const form = editForm.value
  if (!form.username || !form.name || !form.email || !form.phone) {
    ElMessage.warning('请填写所有字段')
    return
  }
  savingEdit.value = true
  try {
    const payload = {
      name: form.name.trim(),
      email: form.email.trim(),
      phone: form.phone.trim(),
    }
    // admin 用户不允许修改用户名和角色
    if (!isEditingAdmin.value) {
      payload.username = form.username.trim()
      payload.role = form.role
    }
    await request.put(`/auth/users/${form.id}`, payload)
    ElMessage.success('用户信息更新成功')
    editDialogVisible.value = false
    fetchUsers()
  } catch (e) {
    ElMessage.error(e?.message || '更新失败')
  } finally {
    savingEdit.value = false
  }
}

async function handleResetPassword(row) {
  try {
    await ElMessageBox.confirm(
      `确定要重置用户「${row.username}」的密码为 123456 吗？`,
      '重置密码',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await request.post(`/auth/users/${row.id}/reset-password`)
    ElMessage.success(`用户「${row.username}」密码已重置为 123456`)
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e?.message || '重置密码失败')
    }
  }
}

async function handleDeleteUser(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除用户「${row.username}」吗？删除后该用户将无法登录系统。`,
      '删除用户',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await request.delete(`/auth/users/${row.id}`)
    ElMessage.success('用户已删除')
    fetchUsers()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e?.message || '删除失败')
    }
  }
}

onMounted(() => {
  fetchUsers()
})
</script>

<style scoped>
.page-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
  --pill-text: #555555;
  --pill-text-strong: #333333;
  --pill-bg: linear-gradient(135deg, #ffffff, #f0fdf4);
  --pill-bg-hover: linear-gradient(135deg, #ecfdf5, #dcfce7);
  --pill-shadow: 0 8px 18px rgba(16, 185, 129, 0.08);
  --panel-bg: rgba(255, 255, 255, 0.88);
  --panel-border: 1px solid rgba(16, 185, 129, 0.12);
  --panel-blur: blur(10px);
  --card-radius: 18px;
  --card-shadow: 0 12px 24px rgba(15, 23, 42, 0.06);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #4bb26b;
  color: white;
  margin: 1px;
  border-radius: 5px;
  height: 40px;
  padding: 15px;
}

.page-main {
  flex: 1;
  padding: 1px;
}

.view-header-left {
  margin: 0;
  font-size: 16px;
  font-weight: 500;
  flex: 1;
  display: flex;
  align-items: center;
}

.view-header-center {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
  font-size: 18px;
  font-weight: 600;
}

.view-header-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 16px;
  flex: 1;
}

.goback-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent;
  height: 30px;
  font-size: 14px;
  font-weight: 500;
  color: whitesmoke;
}

.goback-button:hover {
  font-weight: 700;
  background: transparent;
  color: #ffffff;
  transform: translateY(-1px);
}

.surface-card {
  border-radius: var(--card-radius);
  border: var(--panel-border);
  background: var(--panel-bg);
}

.surface-card :deep(.el-card__body),
.surface-card :deep(.el-card__header) {
  background: transparent;
}

.table-card {
  margin-bottom: 20px;
}

:deep(.task-table .el-table__header-wrapper th) {
  font-size: 15px;
  font-weight: 700;
}

:deep(.task-table .el-table__body-wrapper td) {
  font-size: 15px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.table-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-input :deep(.el-input__wrapper) {
  background: var(--pill-bg);
  border: 0;
  box-shadow: none;
}

.pill-btn {
  padding: 10px 18px;
  font-weight: 400;
  background: var(--pill-bg);
  border: 0px;
  color: var(--pill-text);
}

.pill-btn:hover {
  font-weight: 600;
  transform: translateY(-1px);
}

.page-footer {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 16px 0;
  margin-top: 20px;
}

.footer-content {
  font-size: 14px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 8px;
}

.footer-separator {
  color: #c0c4cc;
}

.form-hint {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
</style>
