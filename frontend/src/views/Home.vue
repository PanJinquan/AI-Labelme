<template>
  <!-- 首页（主任务） -->
  <div class="page-container">
    <el-header class="page-header">
      <div class="view-header-left">
        <img src="../assets/logo.png" alt="Logo" class="header-logo"/>
      </div>
      <div class="view-header-center">
        AI-Labelme
      </div>
      <div class="view-header-right">
        <el-button class="control-button" @click="router.push('/system-config')">
          <div style="font-size: 18px;">⚙</div>
          系统配置
        </el-button>
        <el-button class="control-button" @click="router.push('/settings')">
          <div style="font-size: 18px;">⚙</div>
          标注设置
        </el-button>
      </div>
    </el-header>

    <el-main class="page-main">
      <el-card class="search-card surface-card">
        <el-form :model="searchForm" inline class="search-form">
          <el-form-item label="名称">
            <el-input
                v-model="searchForm.name"
                placeholder="请输入任务名称"
                clearable
                style="width: 200px"
            />
          </el-form-item>
          <el-form-item label="类型">
            <el-select
                v-model="searchForm.type"
                placeholder="请选择任务类型"
                clearable
                style="width: 160px"
            >
              <el-option
                  v-for="option in TASK_TYPE_OPTIONS"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button class="pill-btn pill-btn--soft" type="primary" @click="handleSearch">
              🔍︎查询
            </el-button>
            <el-button class="pill-btn pill-btn--soft" @click="handleReset">
              <el-icon>
                <refresh-right/>
              </el-icon>
              重置
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <el-card class="table-card surface-card">
        <template #header>
          <div class="table-header">
            <span>主任务列表</span>
            <el-button class="pill-btn" type="primary" @click="handleAdd">➕︎新增任务</el-button>
          </div>
        </template>

        <el-table
            v-loading="loading"
            :data="taskList"
            class="task-table"
            style="width: 100%"
            stripe
        >
          <el-table-column type="index" label="序号" width="80" align="center"/>
          <el-table-column prop="name" label="名称" min-width="200" align="center" show-overflow-tooltip/>
          <el-table-column prop="type" label="类型" width="200" align="center">
            <template #default="scope">
              <el-tag size="small">{{ getTypeLabel(scope.row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="进度" min-width="300" align="center">
            <template #default="scope">
              <div class="progress-cell">
                <el-progress
                    :percentage="scope.row.progress || calculateProgress(scope.row.annotatedCount, scope.row.totalCount)"
                    :stroke-width="8"
                    style="width: 300px;"
                />
                <span class="progress-text">({{ scope.row.annotatedCount || 0 }} / {{ scope.row.totalCount || 0 }})</span>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="时间" width="200" align="center">
            <template #default="scope">
              <span style="font-size: 14px;">{{ formatDateTime(scope.row.createdAt) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="580" fixed="right" align="center">
            <template #default="scope">
              <el-button link type="primary" size="small" @click="handleEdit(scope.row)">
                <el-icon><edit/></el-icon>
                编辑
              </el-button>
              <el-button link type="primary" size="small" @click="handleConfig(scope.row)">
                <el-icon><DocumentAdd/></el-icon>
                任务
              </el-button>
              <el-button link type="danger" size="small" @click="handleDelete(scope.row)">
                <el-icon><delete/></el-icon>
                删除
              </el-button>
              <el-button link type="info" size="small" @click="handleDetail(scope.row)">
                <el-icon><document/></el-icon>
                详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <el-pagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :total="total"
            :page-sizes="[20, 50, 100]"
            layout="total, sizes, prev, pager, next, jumper"
            class="pagination"
            @size-change="handleSizeChange"
            @current-change="handlePageChange"
        />
      </el-card>
    </el-main>

    <MainTaskForm
        v-model="formVisible"
        :is-edit="isEdit"
        :edit-data="editData"
        @success="handleSearch"
    />

    <MainTaskDetail
        v-model="detailVisible"
        :task-id="detailTaskId"
    />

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
import {ref, reactive, onMounted} from 'vue'
import {useRouter} from 'vue-router'
import {useUserStore} from '../stores/user.js'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  RefreshRight,
  Edit,
  Delete,
  Document,
  DocumentAdd
} from '@element-plus/icons-vue'
import {getMainTasks, deleteMainTask} from '../api/mainTask.js'
import MainTaskForm from '../components/MainTaskForm.vue'
import MainTaskDetail from '../components/MainTaskDetail.vue'
import { TASK_TYPE_OPTIONS, getTaskTypeLabel } from '../utils/taskTypes.js'

const router = useRouter()
const userStore = useUserStore()

const loading = ref(false)
const taskList = ref([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)

const searchForm = reactive({
  name: '',
  type: ''
})

const formVisible = ref(false)
const isEdit = ref(false)
const editData = ref(null)

const detailVisible = ref(false)
const detailTaskId = ref(null)

const getTypeLabel = (type) => {
  return getTaskTypeLabel(type)
}

const calculateProgress = (annotated, total) => {
  if (!total) return 0
  return Math.round((annotated / total) * 100)
}

const formatDateTime = (value) => {
  if (!value) return '-'

  const stringValue = String(value).trim()

  if (/^\d{8}-\d{6}$/.test(stringValue)) {
    return `${stringValue.slice(0, 4)}-${stringValue.slice(4, 6)}-${stringValue.slice(6, 8)} ${stringValue.slice(9, 11)}:${stringValue.slice(11, 13)}:${stringValue.slice(13, 15)}`
  }

  const normalizedValue = stringValue.replace('T', ' ').replace(/\.\d+Z?$/, '')
  const date = new Date(stringValue)

  if (!Number.isNaN(date.getTime())) {
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const day = String(date.getDate()).padStart(2, '0')
    const hours = String(date.getHours()).padStart(2, '0')
    const minutes = String(date.getMinutes()).padStart(2, '0')
    const seconds = String(date.getSeconds()).padStart(2, '0')
    return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`
  }

  return normalizedValue
}

const fetchTasks = async () => {
  loading.value = true
  try {
    const res = await getMainTasks({
      page: page.value,
      pageSize: pageSize.value,
      ...searchForm
    })
    const data = res.data || res
    taskList.value = data.items || data.list || []
    total.value = data.total || data.pagination?.total || 0
  } catch (error) {
    ElMessage.error(error.message || '获取主任务列表失败')
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  page.value = 1
  fetchTasks()
}

const handleReset = () => {
  searchForm.name = ''
  searchForm.type = ''
  handleSearch()
}

const handleSizeChange = (val) => {
  pageSize.value = val
  page.value = 1
  fetchTasks()
}

const handlePageChange = (val) => {
  page.value = val
  fetchTasks()
}

const handleAdd = () => {
  isEdit.value = false
  editData.value = null
  formVisible.value = true
}

const handleEdit = (row) => {
  isEdit.value = true
  editData.value = row
  formVisible.value = true
}

const handleConfig = (row) => {
  router.push(`/main-task/${row.id}/sub-tasks`)
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      '确定要删除该主任务吗？删除后该主任务下所有子任务及标注数据将被一并删除！',
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    await deleteMainTask(row.id)
    ElMessage.success('删除成功')
    fetchTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

const handleDetail = (row) => {
  detailTaskId.value = row.id
  detailVisible.value = true
}

onMounted(() => {
  if (!userStore.userInfo && userStore.token) {
    userStore.fetchUserInfo().catch(() => {
    })
  }
  fetchTasks()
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

.header-logo {
  height: 32px;
  width: auto;
  object-fit: contain;
}

.view-header-left {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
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

.search-card {
  margin-bottom: 20px;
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

.search-form {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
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

.control-button {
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

.control-button:hover {
  font-weight: 700;
  background: transparent;
  color: #ffffff;
  transform: translateY(-1px);
}

.control-button.is-active {
  background: #218a4a;
  color: #ffffff;
  border-color: #218a4a;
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

.progress-cell {
  display: flex;
  align-items: center;
  justify-content: left;
  gap: 0px;
  margin-left: 10px;
  padding: 0px;
  font-size: 14px !important;
}

.progress-cell :deep(.el-progress__text) {
  font-size: 14px !important;
}

.progress-text {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  color: #606266;
  white-space: nowrap;
  margin: 0px;
  padding: 0px;
}

.pagination {
  margin-top: 20px;
  justify-content: center;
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
</style>
