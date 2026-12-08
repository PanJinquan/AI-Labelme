<template>
  <!-- 子任务配置页面 -->
  <div class="page-container">
    <el-header class="page-header">
      <div class="view-header-left">
        <el-button class="goback-button" @click="router.push('/')">
        <div style="font-size: 18px;padding-right: 4px"><</div>
          返回
      </el-button>
      </div>
      <div class="view-header-center">
        {{ mainTaskInfo?.name || '' }}-子任务配置
      </div>
      <div class="view-header-right">
        <el-button class="control-button" @click="goToSettings">
          <div style="font-size: 18px;">⚙</div>
          标注设置
        </el-button>
      </div>
    </el-header>

    <el-main class="page-main">
      <el-card class="table-card surface-card">
        <template #header>
          <div class="table-header">
            <span>子任务列表</span>
            <div class="table-header-actions">
              <el-button class="pill-btn" type="primary" @click="handleAdd">➕︎新增任务</el-button>
              <el-button
                class="pill-btn"
                type="warning"
                @click="openBatchExportDialog"
              >
                📤批量导出
                <template v-if="selectedRows.length > 0"> ({{ selectedRows.length }})</template>
              </el-button>
              <el-button
                class="pill-btn"
                type="danger"
                :disabled="selectedRows.length === 0"
                @click="handleBatchDelete"
              >
                🗑批量删除
                <template v-if="selectedRows.length > 0"> ({{ selectedRows.length }})</template>
              </el-button>
            </div>
          </div>
        </template>

        <el-table
            ref="taskTableRef"
            v-loading="loading"
            :data="subTaskList"
            class="task-table"
            style="width: 100%"
            stripe
            highlight-current-row
            @selection-change="handleSelectionChange"
            @row-click="handleRowClick"
        >
          <el-table-column type="selection" width="30" />
          <el-table-column type="index" label="序号" width="60" align="center"/>
          <el-table-column label="ID" width="80" align="center">
            <template #default="scope">
              <el-tag size="small" type="info">{{ scope.row.seq_id }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="名称" min-width="200" align="center">
            <template #default="scope">
              <div class="editable-name-cell" @dblclick="startEditName(scope.row)">
                <el-input
                  v-if="editingNameId === scope.row.id"
                  v-model="scope.row._editingName"
                  size="small"
                  style="width: 160px"
                  @blur="confirmEditName(scope.row)"
                  @keyup.enter="confirmEditName(scope.row)"
                />
                <span v-else class="name-text" title="双击修改名称">{{ scope.row.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="type" label="类型" width="120" align="center">
            <template #default="scope">
              <el-tag size="small">{{ getTypeLabel(scope.row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="进度" min-width="250" align="center">
            <template #default="scope">
              <div class="progress-cell">
                <el-progress
                    :percentage="scope.row.progress || calculateProgress(scope.row.annotatedCount, scope.row.totalCount)"
                    :stroke-width="8"
                    style="width: 180px;"
                />
                <span class="progress-text">({{ scope.row.annotatedCount || 0 }} / {{ scope.row.totalCount || 0 }})</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="成员" width="200" align="center">
            <template #default="scope">
              <el-popover
                trigger="manual"
                :width="320"
                placement="bottom"
                :visible="editingMemberTaskId === scope.row.id"
              >
                <template #reference>
                  <div class="member-cell" @click="openMemberEdit(scope.row)">
                    <template v-if="scope.row.members && scope.row.members.length > 0">
                      <el-tag
                        v-for="member in scope.row.members"
                        :key="member.id"
                        size="small"
                        class="member-tag"
                        closable
                        @close.stop="handleRemoveMember(scope.row, member)"
                      >
                        @{{ member.username }}
                      </el-tag>
                    </template>
                    <span v-else class="member-placeholder">点击分配成员</span>
                  </div>
                </template>
                <div class="member-popover" @click.stop>
                  <div class="member-popover-title">选择成员</div>
                  <el-select
                    v-model="editingMemberIds"
                    multiple
                    filterable
                    placeholder="输入@用户名搜索"
                    style="width: 100%"
                    reserve-keyword
                  >
                    <el-option
                      v-for="user in userList"
                      :key="user.id"
                      :label="`@${user.username}`"
                      :value="user.id"
                    />
                  </el-select>
                  <div class="member-popover-actions">
                    <el-button size="small" @click="editingMemberTaskId = null">取消</el-button>
                    <el-button size="small" type="primary" @click="handleUpdateMembers">确定</el-button>
                  </div>
                </div>
              </el-popover>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="160" align="center">
            <template #default="scope">
              <span style="font-size: 14px;">{{ formatDateTime(scope.row.createdAt) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="修改时间" width="160" align="center">
            <template #default="scope">
              <span style="font-size: 14px;">{{ formatDateTime(scope.row.updatedAt) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="550" fixed="right" align="center">
            <template #default="scope">
              <el-button link type="primary" size="small" @click="handleAnnotate(scope.row)">
                <el-icon><edit-pen/></el-icon>
                标注
              </el-button>
              <el-button link type="warning" size="small" @click="handleEdit(scope.row)">
                <el-icon><edit/></el-icon>
                编辑
              </el-button>
              <el-button link type="success" size="small" @click="handleImport(scope.row)">
                <el-icon><upload/></el-icon>
                导入
              </el-button>
              <el-button link type="primary" size="small" @click="handleExport(scope.row)">
                <el-icon><download/></el-icon>
                导出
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

    <SubTaskForm
        v-model="formVisible"
        :main-task-id="mainTaskId"
        :main-task-type="mainTaskInfo?.type || ''"
        :edit-task-id="editTaskId"
        :edit-task-name="editTaskName"
        @success="handleFormSuccess"
    />

    <TaskDetail
        v-model="detailVisible"
        :task-id="detailTaskId"
    />

    <el-dialog
      v-model="batchExportVisible"
      title="📦 批量导出"
      width="520px"
      :close-on-click-modal="false"
    >
      <div class="batch-export-panel">
        <div class="batch-export-subtitle">选择导出格式和内容，点击开始导出。</div>

        <div class="batch-export-card">
          <div class="batch-info-item">
            <span class="batch-info-label">导出格式</span>
            <el-select v-model="batchExportFormat" placeholder="请选择导出格式" style="width: 190px" :disabled="batchExporting">
              <el-option v-if="batchIsJevOnly" label="JEV格式" value="jev" />
              <template v-else>
                <el-option label="VQA格式" value="vqa" />
                <el-option v-if="!batchIsVideoSegOnly" label="Labelme" value="labelme" />
              </template>
            </el-select>
          </div>
          <hr class="batch-divider">
          <div class="batch-info-item">
            <span class="batch-info-label">导出内容</span>
            <el-checkbox-group v-model="batchExportContent" :disabled="batchExporting">
              <el-checkbox label="annotations">标注数据</el-checkbox>
              <el-checkbox label="images">{{ batchExportMediaLabel }}</el-checkbox>
              <el-checkbox v-if="batchIsVideoSegOnly" label="video_segments">分割视频</el-checkbox>
            </el-checkbox-group>
          </div>
          <div v-if="showBatchGroupByCategory" class="batch-info-item">
            <span class="batch-info-label">导出方式</span>
            <el-checkbox v-model="batchGroupByCategory" :disabled="batchExporting">按类分组</el-checkbox>
          </div>
        </div>

        <div v-if="batchExporting" class="batch-progress-area">
          <div class="batch-progress-label">{{ batchProgressLabel }}</div>
          <el-progress :percentage="batchProgressPercent" :stroke-width="12" :color="batchProgressColor" />
        </div>

        <div class="batch-export-actions">
          <el-button
            class="batch-action-btn"
            type="primary"
            :loading="batchExporting"
            :disabled="batchExportContent.length === 0 || batchExporting"
            @click="handleBatchExport"
          >
            {{ batchExporting ? '导出中...' : '📤 开始批量导出' }}
          </el-button>
        </div>
      </div>
    </el-dialog>

    <el-dialog
      v-model="exportVisible"
      :title="`📤 导出 - ${exportTaskName}`"
      width="520px"
      :close-on-click-modal="false"
    >
      <div class="batch-export-panel">
        <div class="batch-export-subtitle">选择导出格式和内容，点击开始导出。</div>

        <div class="batch-export-card">
          <div class="batch-info-item">
            <span class="batch-info-label">导出格式</span>
            <el-select v-model="exportFormat" placeholder="请选择导出格式" style="width: 190px" :disabled="exporting">
              <el-option v-if="isJevExportTask" label="JEV格式" value="jev" />
              <template v-else>
                <el-option label="VQA格式" value="vqa" />
                <el-option v-if="!isVideoSegExportTask" label="Labelme" value="labelme" />
              </template>
            </el-select>
          </div>
          <hr class="batch-divider">
          <div class="batch-info-item">
            <span class="batch-info-label">导出内容</span>
            <el-checkbox-group v-model="exportContent" :disabled="exporting">
              <el-checkbox label="annotations">标注数据</el-checkbox>
              <el-checkbox label="images">{{ exportMediaLabel }}</el-checkbox>
              <el-checkbox v-if="isVideoSegExportTask" label="video_segments">分割视频</el-checkbox>
            </el-checkbox-group>
          </div>
          <div v-if="showExportGroupByCategory" class="batch-info-item">
            <span class="batch-info-label">导出方式</span>
            <el-checkbox v-model="exportGroupByCategory" :disabled="exporting">按类分组</el-checkbox>
          </div>
        </div>

        <div v-if="exporting" class="batch-progress-area">
          <div class="batch-progress-label">{{ exportProgressLabel }}</div>
          <el-progress :percentage="exportProgressPercent" :stroke-width="12" :color="exportProgressColor" />
        </div>

        <div class="batch-export-actions">
          <el-button
            class="batch-action-btn"
            type="primary"
            :loading="exporting"
            :disabled="exportContent.length === 0 || exporting"
            @click="handleSingleExport"
          >
            {{ exporting ? '导出中...' : '📤 开始导出' }}
          </el-button>
        </div>
      </div>
    </el-dialog>

    <el-dialog
      v-model="importVisible"
      :title="`📥 导入 - ${importTaskName}`"
      width="560px"
      :close-on-click-modal="false"
      class="import-dialog"
    >
      <div class="batch-export-panel">
        <div class="batch-export-subtitle">选择导入格式并上传文件，系统将自动解析并恢复标注数据。</div>

        <div class="batch-export-card">
          <div class="batch-info-item">
            <span class="batch-info-label">导入格式</span>
            <el-select v-model="importFormat" placeholder="请选择导入格式" style="width:400px；" :disabled="importing">
              <el-option v-if="isJevImportTask" label="JEV格式" value="jev" />
              <template v-else>
                <el-option label="VQA格式" value="vqa" />
                <el-option v-if="!isVideoSegTask(importTaskType)" label="Labelme" value="labelme" />
              </template>
            </el-select>
          </div>
          <hr class="batch-divider">
          <div class="batch-info-item import-info-item">
            <span class="batch-info-label">选择文件</span>
            <el-upload
              ref="importUploadRef"
              drag
              action="#"
              :auto-upload="false"
              :on-change="handleImportFileChange"
              :on-remove="handleImportFileRemove"
              :file-list="importFileList"
              accept=".json"
              multiple
              :disabled="importing"
              class="import-dialog-uploader"
            >
              <el-icon class="el-icon--upload"><upload-filled /></el-icon>
              <div class="el-upload__text">
                将文件拖到此处，或 <em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持上传多个 JSON 格式文件
                </div>
              </template>
            </el-upload>
          </div>
        </div>

        <div v-if="importing" class="batch-progress-area">
          <div class="batch-progress-label">{{ importProgressLabel }}</div>
          <el-progress :percentage="importProgressPercent" :stroke-width="12" :color="importProgressColor" />
        </div>

        <div v-if="importShowResult" class="import-result-area">
          <el-alert
            :title="`导入完成：成功 ${importResultSuccess} 个，失败 ${importResultFailed} 个`"
            :type="importResultFailed === 0 ? 'success' : 'warning'"
            :closable="false"
            show-icon
          />
          <div v-if="importResultErrors.length > 0" class="import-result-errors">
            <div v-for="(err, idx) in importResultErrors" :key="idx" class="import-result-error-item">
              <span class="import-result-error-file">{{ err.file }}</span>
              <span class="import-result-error-reason">{{ err.reason }}</span>
            </div>
          </div>
        </div>

        <div class="batch-export-actions">
          <el-button
            class="batch-action-btn"
            type="primary"
            :loading="importing"
            :disabled="importFileList.length === 0 || importing"
            @click="handleSingleImport"
          >
            {{ importing ? '导入中...' : '📥 开始导入' }}
          </el-button>
        </div>
      </div>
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
import {ref, reactive, onMounted, computed, nextTick} from 'vue'
import {useRouter, useRoute} from 'vue-router'
import {useUserStore} from '../stores/user.js'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  ArrowLeft,
  EditPen,
  Edit,
  Download,
  Upload,
  Delete,
  Document,
  UploadFilled
} from '@element-plus/icons-vue'
import {getTasks, getUsers, updateTask, deleteTask} from '../api/task.js'
import {getTaskItems, saveAnnotation, getAnnotation} from '../api/annotation.js'
import {getMainTask} from '../api/mainTask.js'
import SubTaskForm from '../components/SubTaskForm.vue'
import TaskDetail from '../components/TaskDetail.vue'
import JSZip from 'jszip'
import {colorPool} from '../utils/constants.js'
import { getTaskTypeLabel } from '../utils/taskTypes.js'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const mainTaskId = ref(Number(route.params.mainTaskId))
const mainTaskInfo = ref(null)

const loading = ref(false)
const subTaskList = ref([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)

const formVisible = ref(false)
const detailVisible = ref(false)
const detailTaskId = ref(null)

// 编辑相关
const editTaskId = ref(null)
const editTaskName = ref('')

const userList = ref([])
const editingMemberTaskId = ref(null)
const editingMemberIds = ref([])

// 名称编辑
const editingNameId = ref(null)

const startEditName = (row) => {
  row._editingName = row.name
  editingNameId.value = row.id
  nextTick(() => {
    // auto-focus the input that just appeared
    const input = document.querySelector('.editable-name-cell input')
    if (input) input.focus()
  })
}

const confirmEditName = async (row) => {
  const newName = (row._editingName || '').trim()
  if (!newName || newName === row.name) {
    editingNameId.value = null
    return
  }
  // 检查名称是否重复
  const duplicate = subTaskList.value.find(
    t => t.id !== row.id && t.name === newName
  )
  if (duplicate) {
    ElMessage.warning(`子任务名称「${newName}」已存在，请使用其他名称`)
    editingNameId.value = null
    return
  }
  try {
    await updateTask(row.id, { name: newName })
    row.name = newName
    ElMessage.success('名称已更新')
  } catch (error) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    editingNameId.value = null
  }
}

const taskTableRef = ref(null)

const selectedRows = ref([])

const batchExportVisible = ref(false)
const batchExportFormat = ref('vqa')
const batchExportContent = ref(['annotations'])
const batchGroupByCategory = ref(false)
const batchExporting = ref(false)
const batchProgressPercent = ref(0)
const batchProgressLabel = ref('')

const batchProgressColor = computed(() => {
  if (batchProgressPercent.value >= 100) return '#4bb26b'
  if (batchProgressPercent.value >= 50) return '#409eff'
  return '#e6a23c'
})

const exportVisible = ref(false)
const exportTaskId = ref(null)
const exportTaskName = ref('')
const exportTaskType = ref('')
const exportFormat = ref('vqa')
const exportContent = ref(['annotations'])
const exportGroupByCategory = ref(false)
const exporting = ref(false)
const exportProgressPercent = ref(0)
const exportProgressLabel = ref('')

const exportProgressColor = computed(() => {
  if (exportProgressPercent.value >= 100) return '#4bb26b'
  if (exportProgressPercent.value >= 50) return '#409eff'
  return '#e6a23c'
})

const isVideoTask = (type) => {
  return type === 'video_det' || type === 'video_vqa' || type === 'video_jev' || type === 'video_seg_jev'
}

const isVideoSegTask = (type) => {
  return type === 'video_seg' || type === 'video_seg_jev'
}

const isJevTaskType = (type) => {
  return type === 'image_jev' || type === 'video_jev' || type === 'video_seg_jev'
}

const isVideoSegExportTask = computed(() => isVideoSegTask(exportTaskType.value))
const isJevExportTask = computed(() => isJevTaskType(exportTaskType.value))
const isJevImportTask = computed(() => isJevTaskType(importTaskType.value))
const batchIsJevOnly = computed(() => (
  selectedRows.value.length > 0 && selectedRows.value.every(task => isJevTaskType(task.type))
))
const batchHasJevTask = computed(() => selectedRows.value.some(task => isJevTaskType(task.type)))
const batchIsVideoSegOnly = computed(() => (
  selectedRows.value.length > 0 && selectedRows.value.every(task => isVideoSegTask(task.type))
))

const exportMediaLabel = computed(() => {
  if (isVideoSegExportTask.value) return '原始视频'
  if (isVideoTask(exportTaskType.value) && (exportFormat.value === 'vqa' || exportFormat.value === 'jev')) {
    return '原始视频'
  }
  return '原始图片'
})

const batchExportMediaLabel = computed(() => {
  if (batchIsVideoSegOnly.value) return '原始视频'
  if ((batchExportFormat.value === 'vqa' || batchExportFormat.value === 'jev') && selectedRows.value.length > 0 && selectedRows.value.every(t => isVideoTask(t.type))) {
    return '原始视频'
  }
  return '原始图片'
})

// 单任务导出是否显示「按类分组」：仅 image_cls 且勾选了原始图片
const showExportGroupByCategory = computed(() => {
  return exportTaskType.value === 'image_cls' && exportContent.value.includes('images')
})

// 批量导出是否显示「按类分组」：仅当所有选中任务都是 image_cls 且勾选了原始图片
const showBatchGroupByCategory = computed(() => {
  return selectedRows.value.length > 0 &&
    selectedRows.value.every(t => t.type === 'image_cls') &&
    batchExportContent.value.includes('images')
})

const importVisible = ref(false)
const importTaskId = ref(null)
const importTaskName = ref('')
const importTaskType = ref('')
const importFormat = ref('vqa')
const importFileList = ref([])
const importUploadRef = ref(null)
const importing = ref(false)
const importProgressPercent = ref(0)
const importProgressLabel = ref('')
const importShowResult = ref(false)
const importResultSuccess = ref(0)
const importResultFailed = ref(0)
const importResultErrors = ref([])

const importProgressColor = computed(() => {
  if (importProgressPercent.value >= 100) return '#4bb26b'
  if (importProgressPercent.value >= 50) return '#409eff'
  return '#e6a23c'
})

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

const fetchMainTaskInfo = async () => {
  try {
    const res = await getMainTask(mainTaskId.value)
    mainTaskInfo.value = res.data || res
  } catch (error) {
    console.error('获取主任务信息失败', error)
  }
}

const fetchSubTasks = async () => {
  loading.value = true
  try {
    const res = await getTasks({
      parent_task_id: mainTaskId.value,
      page: page.value,
      pageSize: pageSize.value
    })
    const data = res.data || res
    subTaskList.value = data.items || data.list || []
    total.value = data.total || data.pagination?.total || 0
  } catch (error) {
    ElMessage.error(error.message || '获取子任务列表失败')
  } finally {
    loading.value = false
  }
}

const handleSizeChange = (val) => {
  pageSize.value = val
  page.value = 1
  fetchSubTasks()
}

const handlePageChange = (val) => {
  page.value = val
  fetchSubTasks()
}

const handleAdd = () => {
  editTaskId.value = null
  editTaskName.value = ''
  formVisible.value = true
}

const handleEdit = (row) => {
  editTaskId.value = row.id
  editTaskName.value = row.name
  formVisible.value = true
}

const handleFormSuccess = () => {
  page.value = 1
  fetchSubTasks()
  fetchMainTaskInfo()
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      '确定要删除该子任务吗？该子任务下的所有标注数据将被一并删除！',
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    await deleteTask(row.id)
    ElMessage.success('删除成功')
    fetchSubTasks()
    fetchMainTaskInfo()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

const handleBatchDelete = async () => {
  if (selectedRows.value.length === 0) {
    ElMessage.warning('请先选择要删除的子任务')
    return
  }
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedRows.value.length} 个子任务吗？这些子任务下的所有标注数据将被一并删除！`,
      '批量删除',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    for (const row of selectedRows.value) {
      await deleteTask(row.id)
    }
    ElMessage.success(`成功删除 ${selectedRows.value.length} 个子任务`)
    fetchSubTasks()
    fetchMainTaskInfo()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '批量删除失败')
    }
  }
}

const handleDetail = (row) => {
  detailTaskId.value = row.id
  detailVisible.value = true
}

const handleAnnotate = (row) => {
  const routeData = router.resolve(`/annotation/${row.id}`)
  window.open(routeData.href, '_blank')
}

const handleExport = (row) => {
  exportTaskId.value = row.id
  exportTaskName.value =row.name
  exportTaskType.value = row.type || ''
  exportFormat.value = isJevTaskType(row.type) ? 'jev' : 'vqa'
  exportContent.value = ['annotations']
  exportGroupByCategory.value = false
  exportProgressPercent.value = 0
  exportProgressLabel.value = ''
  exportVisible.value = true
}

const handleImport = (row) => {
  importTaskId.value = row.id
  importTaskName.value = row.name
  importTaskType.value = row.type || ''
  importFormat.value = isJevTaskType(row.type) ? 'jev' : 'vqa'
  importFileList.value = []
  importShowResult.value = false
  importResultSuccess.value = 0
  importResultFailed.value = 0
  importResultErrors.value = []
  importVisible.value = true
}

const goToSettings = () => {
  router.push('/settings')
}

const fetchUsers = async () => {
  try {
    const res = await getUsers()
    userList.value = (res.data || res || [])
  } catch (error) {
    console.error('获取用户列表失败', error)
  }
}

const openMemberEdit = (row) => {
  editingMemberTaskId.value = row.id
  editingMemberIds.value = (row.members || []).map(m => m.id)
}

const handleUpdateMembers = async () => {
  const taskId = editingMemberTaskId.value
  if (!taskId) return
  try {
    await updateTask(taskId, { members: editingMemberIds.value })
    ElMessage.success('成员更新成功')
    editingMemberTaskId.value = null
    fetchSubTasks()
  } catch (error) {
    ElMessage.error(error.message || '成员更新失败')
  }
}

const handleRemoveMember = async (row, member) => {
  const newMembers = (row.members || []).filter(m => m.id !== member.id)
  try {
    await updateTask(row.id, { members: newMembers.map(m => m.id) })
    row.members = newMembers
  } catch (error) {
    ElMessage.error(error.message || '移除成员失败')
  }
}

const handleSelectionChange = (rows) => {
  selectedRows.value = rows
}

const handleRowClick = (row) => {
  taskTableRef.value?.setCurrentRow(row)
}

const openBatchExportDialog = () => {
  if (selectedRows.value.length === 0) {
    ElMessage.warning('请先选择要导出的子任务')
    return
  }
  if (batchHasJevTask.value && !batchIsJevOnly.value) {
    ElMessage.warning('JEV任务不支持与其他类型任务混合导出，请单独选择JEV任务')
    return
  }
  batchGroupByCategory.value = false
  batchExportFormat.value = batchIsJevOnly.value ? 'jev' : 'vqa'
  if (!batchIsVideoSegOnly.value) {
    batchExportContent.value = batchExportContent.value.filter(v => v !== 'video_segments')
  }
  batchExportVisible.value = true
}

function sanitizeFileName(name) {
  return String(name || '').replace(/[\\/:*?"<>|]/g, '_').trim()
}

function getFileExtension(fileName) {
  const parts = String(fileName || '').split('.')
  return parts.length > 1 ? parts.pop() : 'jpg'
}

function getBaseFileName(fileName) {
  const parts = String(fileName || '').split('.')
  if (parts.length > 1) parts.pop()
  return parts.join('.')
}

// 导出 JSON 的 file_name 取文件路径中的文件名（不含父目录）
function getExportFileName(item) {
  const raw = item?.file_path || item?.file_name || item?.name || ''
  const parts = String(raw).replace(/\\/g, '/').split('/')
  return parts[parts.length - 1] || ''
}

// 导出 JSON 的 file_type 仅取 video / image
function getExportFileType(item) {
  return item?.file_type === 'video' ? 'video' : 'image'
}

// 导出 JSON 的 fps 取视频原始帧率
function getExportFps(item) {
  const value = Number(item?.fps)
  return Number.isFinite(value) && value > 0 ? value : 0
}

function getItemCategory(item) {
  const annotation = item.annotation || {}
  if (Array.isArray(annotation.regions) && annotation.regions.length > 0) {
    return (annotation.regions[0].category || '').trim() || '未分类'
  }
  if (Array.isArray(annotation.categories) && annotation.categories.length > 0) {
    const firstCat = annotation.categories[0]
    return (typeof firstCat === 'string' ? firstCat : (firstCat.name || '')).trim() || '未分类'
  }
  return '未分类'
}

function getToken() {
  return localStorage.getItem('token') || ''
}

const exportDimensionsCache = new Map()

async function fetchFileAsBlob(url) {
  const response = await fetch(url, {
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  })
  if (!response.ok) {
    throw new Error(`文件请求失败: ${url}`)
  }
  return response.blob()
}

async function fetchImageAsBlob(url) {
  return fetchFileAsBlob(url)
}

async function loadMediaDimensionsFromBlob(blob, fileType) {
  const objectUrl = URL.createObjectURL(blob)
  try {
    if (fileType === 'video') {
      return await new Promise((resolve, reject) => {
        const video = document.createElement('video')
        video.preload = 'metadata'
        video.onloadedmetadata = () => {
          resolve({
            width: video.videoWidth || 0,
            height: video.videoHeight || 0
          })
        }
        video.onerror = () => reject(new Error('视频分辨率读取失败'))
        video.src = objectUrl
      })
    }

    return await new Promise((resolve, reject) => {
      const image = new Image()
      image.onload = () => {
        resolve({
          width: image.naturalWidth || image.width || 0,
          height: image.naturalHeight || image.height || 0
        })
      }
      image.onerror = () => reject(new Error('图片尺寸读取失败'))
      image.src = objectUrl
    })
  } finally {
    URL.revokeObjectURL(objectUrl)
  }
}

async function resolveExportDimensions(item) {
  const annotation = item.annotation || {}
  const fallback = {
    width: Number(annotation.image_width) || 0,
    height: Number(annotation.image_height) || 0
  }
  const mediaUrl = item.url || item.file_path || ''
  if (!mediaUrl) return fallback

  const cacheKey = `${item.file_type || 'image'}:${mediaUrl}`
  if (exportDimensionsCache.has(cacheKey)) {
    return exportDimensionsCache.get(cacheKey)
  }

  try {
    const blob = await fetchFileAsBlob(mediaUrl)
    const dimensions = await loadMediaDimensionsFromBlob(blob, item.file_type || 'image')
    const normalized = {
      width: Number(dimensions.width) || fallback.width,
      height: Number(dimensions.height) || fallback.height
    }
    exportDimensionsCache.set(cacheKey, normalized)
    return normalized
  } catch (error) {
    console.warn(`读取媒体尺寸失败: ${mediaUrl}`, error.message)
    exportDimensionsCache.set(cacheKey, fallback)
    return fallback
  }
}

function parseJsonIfNeeded(value) {
  if (typeof value === 'string') {
    try {
      return JSON.parse(value)
    } catch {
      return value
    }
  }
  return value || []
}

function setBatchProgress(percent, label) {
  batchProgressPercent.value = percent
  batchProgressLabel.value = label
}

function buildVqaJson(item, dimensions = {}) {
  const annotation = item.annotation || {}
  const isVideo = getExportFileType(item) === 'video'
  return {
    file_name: getExportFileName(item),
    file_type: getExportFileType(item),
    image_width: dimensions.width || annotation.image_width || 0,
    image_height: dimensions.height || annotation.image_height || 0,
    ...(isVideo ? { fps: getExportFps(item) } : {}),
    regions: annotation.regions || [],
    messages: annotation.messages || [],
    categories: annotation.categories || [],
    frames: annotation.frames || []
  }
}

function createEmptyJev() {
  return { state: { task: '' }, question: [] }
}

function convertRegionToJev(region) {
  if (!region || typeof region !== 'object') return region
  const next = { ...region }
  delete next.messages
  return {
    ...next,
    jev: region.jev || createEmptyJev()
  }
}

function convertRegionsToJev(regions) {
  if (Array.isArray(regions)) {
    return regions.map(convertRegionToJev)
  }
  if (regions && typeof regions === 'object') {
    const next = {}
    Object.entries(regions).forEach(([frame, frameRegions]) => {
      next[frame] = Array.isArray(frameRegions) ? frameRegions.map(convertRegionToJev) : frameRegions
    })
    return next
  }
  return regions || []
}

function buildJevJson(item, dimensions = {}) {
  const annotation = item.annotation || {}
  const isVideo = getExportFileType(item) === 'video'
  return {
    file_name: getExportFileName(item),
    file_type: getExportFileType(item),
    image_width: dimensions.width || annotation.image_width || 0,
    image_height: dimensions.height || annotation.image_height || 0,
    ...(isVideo ? { fps: getExportFps(item) } : {}),
    regions: convertRegionsToJev(annotation.regions || []),
    jev: annotation.jev || createEmptyJev(),
    categories: annotation.categories || [],
    frames: annotation.frames || []
  }
}

function convertRegionsToLabelmeShapes(regions) {
  if (!Array.isArray(regions)) return []
  return regions.map(region => {
    const shapeType = region.type || 'polygon'
    let points
    if (shapeType === 'rectangle' && region.points && region.points.length === 2) {
      const [p1, p2] = region.points
      const x1 = Math.min(p1.x, p2.x)
      const y1 = Math.min(p1.y, p2.y)
      const x2 = Math.max(p1.x, p2.x)
      const y2 = Math.max(p1.y, p2.y)
      points = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
    } else {
      points = (region.points || []).map(p => [p.x, p.y])
    }
    return {
      label: region.category || '',
      points,
      shape_type: shapeType,
      group_id: null,
      description: '',
      difficult: false,
      messages: region.messages || []
    }
  })
}

function buildLabelmeJson(item, dimensions = {}) {
  const annotation = item.annotation || {}
  const fileName = item.file_name || item.name || ''
  const shapes = convertRegionsToLabelmeShapes(annotation.regions || [])
  return {
    version: '3.3.4',
    flags: {},
    shapes,
    messages: annotation.messages || [],
    imagePath: fileName,
    imageData: null,
    imageHeight: dimensions.height || annotation.image_height || 0,
    imageWidth: dimensions.width || annotation.image_width || 0,
    description: ''
  }
}

function buildLabelmeJsonForFrame(item, frameNumber, frameRegions, dimensions = {}) {
  const annotation = item.annotation || {}
  const fileName = item.file_name || item.name || ''
  const baseName = getBaseFileName(fileName)
  const shapes = convertRegionsToLabelmeShapes(frameRegions || [])
  return {
    version: '3.3.4',
    flags: {},
    shapes,
    messages: annotation.messages || [],
    imagePath: `${baseName}_frame_${frameNumber}.jpg`,
    imageData: null,
    imageHeight: dimensions.height || annotation.image_height || 0,
    imageWidth: dimensions.width || annotation.image_width || 0,
    description: ''
  }
}

async function extractVideoFrames(videoUrl, frameNumbers) {
  const response = await fetch(videoUrl, {
    headers: { Authorization: `Bearer ${getToken()}` }
  })
  if (!response.ok) {
    throw new Error(`视频加载失败: ${videoUrl}`)
  }
  const videoBlob = await response.blob()
  const blobUrl = URL.createObjectURL(videoBlob)

  const FPS = 30
  const results = []

  try {
    for (const frameNumber of frameNumbers) {
      const targetTime = frameNumber / FPS
      const blob = await new Promise((resolve, reject) => {
        const video = document.createElement('video')
        video.crossOrigin = 'anonymous'
        video.muted = true
        video.preload = 'auto'

        const canvas = document.createElement('canvas')
        const ctx = canvas.getContext('2d')

        video.onloadedmetadata = () => {
          if (targetTime >= video.duration) {
            reject(new Error(`帧 ${frameNumber} 超出视频时长`))
            return
          }
          video.currentTime = targetTime
        }

        video.onseeked = () => {
          canvas.width = video.videoWidth
          canvas.height = video.videoHeight
          ctx.drawImage(video, 0, 0)
          canvas.toBlob((b) => {
            if (b) resolve(b)
            else reject(new Error('帧提取失败'))
          }, 'image/jpeg', 0.95)
        }

        video.onerror = () => reject(new Error('视频加载错误'))
        video.src = blobUrl
      })
      results.push({ frameNumber, blob })
    }
  } finally {
    URL.revokeObjectURL(blobUrl)
  }

  return results
}

function resolveSegmentMimeType() {
  const mp4Types = [
    'video/mp4;codecs=avc1.42E01E',
    'video/mp4;codecs=avc1',
    'video/mp4;codecs=h264',
    'video/mp4'
  ]
  for (const t of mp4Types) {
    if (MediaRecorder.isTypeSupported(t)) return { mimeType: t, ext: 'mp4' }
  }
  const webmTypes = [
    'video/webm;codecs=vp9',
    'video/webm;codecs=vp8',
    'video/webm'
  ]
  for (const t of webmTypes) {
    if (MediaRecorder.isTypeSupported(t)) return { mimeType: t, ext: 'webm' }
  }
  return { mimeType: 'video/webm', ext: 'webm' }
}

async function extractVideoSegment(videoBlob, startTime, endTime, fps = 30) {
  const duration = endTime - startTime
  if (duration <= 0) throw new Error('分段时长无效')

  return new Promise((resolve, reject) => {
    const video = document.createElement('video')
    video.muted = true
    video.preload = 'auto'
    const blobUrl = URL.createObjectURL(videoBlob)
    video.src = blobUrl

    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')

    let mediaRecorder = null
    const chunks = []
    let rafId = null

    video.onloadedmetadata = () => {
      canvas.width = video.videoWidth || 640
      canvas.height = video.videoHeight || 480
      const stream = canvas.captureStream(fps)
      const { mimeType, ext } = resolveSegmentMimeType()

      mediaRecorder = new MediaRecorder(stream, { mimeType })

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data)
      }

      mediaRecorder.onstop = () => {
        URL.revokeObjectURL(blobUrl)
        if (rafId) cancelAnimationFrame(rafId)
        const blob = new Blob(chunks, { type: mimeType })
        resolve({ blob, ext })
      }

      mediaRecorder.onerror = () => {
        URL.revokeObjectURL(blobUrl)
        if (rafId) cancelAnimationFrame(rafId)
        reject(new Error('录制失败'))
      }

      video.currentTime = Math.max(0, startTime)
    }

    video.onseeked = () => {
      mediaRecorder.start()
      video.play().catch(() => {})

      const drawLoop = () => {
        if (video.currentTime >= endTime || video.ended || video.paused) {
          try { mediaRecorder.stop() } catch {}
          return
        }
        if (ctx && canvas) {
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
        }
        rafId = requestAnimationFrame(drawLoop)
      }
      rafId = requestAnimationFrame(drawLoop)
    }

    video.onerror = () => {
      URL.revokeObjectURL(blobUrl)
      reject(new Error('视频加载错误'))
    }
  })
}

const handleBatchExport = async () => {
  if (batchExportContent.value.length === 0) {
    ElMessage.warning('请至少选择一项导出内容')
    return
  }

  batchExporting.value = true
  setBatchProgress(0, '正在加载数据...')

  try {
    const selectedTasks = selectedRows.value
    const includeAnnotations = batchExportContent.value.includes('annotations')
    const includeImages = batchExportContent.value.includes('images')
    const includeVideoSegments = batchExportContent.value.includes('video_segments')
    const isLabelme = batchExportFormat.value === 'labelme'
    const isJev = batchExportFormat.value === 'jev'
    const batchGroupByCat = batchGroupByCategory.value
    const formatLabels = { vqa: 'VQA', labelme: 'Labelme', jev: 'JEV' }
    const formatSuffix = formatLabels[batchExportFormat.value] || batchExportFormat.value.toUpperCase()

    const allTaskData = []

    for (let i = 0; i < selectedTasks.length; i++) {
      const task = selectedTasks[i]
      setBatchProgress(
        Math.floor((i / selectedTasks.length) * 30),
        `正在加载子任务数据 (${i + 1}/${selectedTasks.length}): ${task.name}`
      )
      const res = await getTaskItems(task.id, { pageSize: 99999 })
      const data = res.data || res
      const items = data.items || data || []

      let subDirName = task.name
      const firstFilePath = items.length > 0 ? (items[0].file_path || items[0].filePath || '') : ''
      if (firstFilePath && !subDirName) {
        const parts = firstFilePath.replace(/\\/g, '/').split('/')
        if (parts.length >= 2) subDirName = parts[1]
      }

      allTaskData.push({
        task,
        items,
        subDirName: sanitizeFileName(subDirName)
      })
    }

    const totalItems = allTaskData.reduce((sum, d) => sum + d.items.length, 0)
    if (totalItems === 0) {
      ElMessage.warning('选中的子任务中没有数据可导出')
      batchExporting.value = false
      return
    }

    const zip = new JSZip()

    // Pre-calculate total steps for progress
    let totalSteps = 0
    for (const { task, items } of allTaskData) {
      for (const item of items) {
        if (isVideoSegTask(task.type) && includeVideoSegments) {
          if (includeAnnotations) totalSteps++
          if (includeImages) totalSteps++
          const regions = (item.annotation || {}).regions || []
          if (Array.isArray(regions)) {
            totalSteps += regions.filter(r => r.type === 'video_segment').length
          }
        } else if (isLabelme && item.file_type === 'video') {
          const annotation = item.annotation || {}
          const regions = annotation.regions || {}
          let frameCount = 0
          if (typeof regions === 'object' && !Array.isArray(regions)) {
            frameCount = Object.keys(regions).filter(k => {
              const regs = regions[k]
              return Array.isArray(regs) && regs.length > 0
            }).length
          }
          if (includeAnnotations) totalSteps += frameCount
          if (includeImages) totalSteps += frameCount
        } else {
          if (includeAnnotations) totalSteps++
          if (includeImages) totalSteps++
        }
      }
    }
    if (totalSteps === 0) totalSteps = 1
    let completedSteps = 0

    for (let ti = 0; ti < allTaskData.length; ti++) {
      const { task, items, subDirName } = allTaskData[ti]
      const taskFolderName = subDirName || sanitizeFileName(task.name) || `task_${task.id}`
      const taskFolder = zip.folder(taskFolderName)

      setBatchProgress(
        30 + Math.floor((completedSteps / totalSteps) * 62),
        `正在导出 (${ti + 1}/${allTaskData.length}): ${taskFolderName}`
      )

      const taskInfo = {
        task_id: task.id,
        task_name: task.name,
        task_type: task.type || '',
        categories: parseJsonIfNeeded(task.categories),
        members: (task.members || []).map(m => ({
          id: m.id,
          username: m.username,
          name: m.name,
          email: m.email,
          role: m.role
        })),
        storage_path: taskFolderName,
        total_items: items.length,
        image_count: items.filter(item => (item.file_type || 'image') === 'image').length,
        video_count: items.filter(item => item.file_type === 'video').length,
        export_format: batchExportFormat.value,
        export_time: new Date().toISOString(),
        export_content: batchExportContent.value,
        group_by_category: batchGroupByCat || undefined
      }
      taskFolder.file('task-info.json', JSON.stringify(taskInfo, null, 2))

      const datasetFolder = batchGroupByCat ? null : taskFolder.folder('dataset')
      const categoryFolderMap = new Map()

      function getItemFolder(item) {
        if (!batchGroupByCat) return datasetFolder
        const cat = getItemCategory(item)
        const catKey = sanitizeFileName(cat)
        if (!categoryFolderMap.has(catKey)) {
          categoryFolderMap.set(catKey, taskFolder.folder(catKey))
        }
        return categoryFolderMap.get(catKey)
      }

      for (let i = 0; i < items.length; i++) {
        const item = items[i]
        const fileName = item.file_name || item.name || `item_${i + 1}`
        const baseName = getBaseFileName(fileName)
        const ext = getFileExtension(fileName)

        // 视频分段任务 + 勾选分割视频：按分段裁剪视频并输出每段 JSON
        if (isVideoSegTask(task.type) && includeVideoSegments) {
          const annotation = item.annotation || {}
          const regions = annotation.regions || []
          const segRegions = Array.isArray(regions)
            ? regions.filter(r => r.type === 'video_segment')
            : []

          let videoBlob = null
          const videoUrl = item.url || item.file_path || ''
          if (videoUrl && (includeAnnotations || includeImages || segRegions.length > 0)) {
            try {
              setBatchProgress(
                30 + Math.floor((completedSteps / totalSteps) * 62),
                `正在下载视频 (${ti + 1}/${allTaskData.length}): ${taskFolderName}/${fileName}`
              )
              videoBlob = await fetchFileAsBlob(videoUrl)
            } catch (err) {
              console.warn(`视频下载失败: ${videoUrl}`, err.message)
            }
          }

          // 视频分辨率：优先从下载的视频读取，读取失败则回退到标注中记录的值
          let videoDimensions = null
          if (videoBlob) {
            videoDimensions = await loadMediaDimensionsFromBlob(videoBlob, 'video').catch(() => null)
          }

          if (includeAnnotations) {
            setBatchProgress(
              30 + Math.floor((completedSteps / totalSteps) * 62),
              `正在写入标注 (${ti + 1}/${allTaskData.length}): ${taskFolderName}/${fileName}`
            )
            const dimensions = videoDimensions || await resolveExportDimensions(item)
            const jsonData = isJev ? buildJevJson(item, dimensions) : buildVqaJson(item, dimensions)
            getItemFolder(item).file(`${baseName}.json`, JSON.stringify(jsonData, null, 2))
            completedSteps++
          }

          if (includeImages && videoBlob) {
            getItemFolder(item).file(`${baseName}.${ext}`, videoBlob)
            completedSteps++
          }

          if (videoBlob) {
            const segWidth = videoDimensions?.width || Number(annotation.image_width) || 0
            const segHeight = videoDimensions?.height || Number(annotation.image_height) || 0
            const segFps = getExportFps(item)
            for (let si = 0; si < segRegions.length; si++) {
              const seg = segRegions[si]
              const segIndex = String(si).padStart(3, '0')
              setBatchProgress(
                30 + Math.floor((completedSteps / totalSteps) * 62),
                `正在分割视频 (${ti + 1}/${allTaskData.length}): ${taskFolderName}/${fileName} ${segIndex}`
              )
              try {
                const { blob: segBlob, ext: segExt } = await extractVideoSegment(videoBlob, seg.startTime, seg.endTime)
                const segFileName = `${baseName}_${segIndex}.${segExt}`
                getItemFolder(item).file(`video_seg/${segFileName}`, segBlob)
                const segData = {
                  file_name: segFileName,
                  file_type: 'video',
                  image_width: segWidth,
                  image_height: segHeight,
                  fps: segFps,
                  category: seg.category || '',
                  startTime: seg.startTime,
                  endTime: seg.endTime,
                  startFrame: seg.startFrame,
                  endFrame: seg.endFrame,
                  ...(isJev
                    ? { jev: seg.jev || createEmptyJev() }
                    : { messages: seg.messages || [] }),
                  video_file: `video_seg/${segFileName}`
                }
                getItemFolder(item).file(`video_seg/${baseName}_${segIndex}.json`, JSON.stringify(segData, null, 2))
              } catch (err) {
                console.warn(`分段提取失败: ${fileName} ${segIndex}`, err.message)
              }
              completedSteps++
            }
          }
          continue
        }

        // Video + Labelme: extract frames as images + per-frame labelme JSONs
        if (isLabelme && item.file_type === 'video') {
          const annotation = item.annotation || {}
          const regions = annotation.regions || {}
          const frameNumbers = []
          const dimensions = includeAnnotations ? await resolveExportDimensions(item) : null
          if (typeof regions === 'object' && !Array.isArray(regions)) {
            Object.keys(regions).forEach(k => {
              const regs = regions[k]
              if (Array.isArray(regs) && regs.length > 0) {
                frameNumbers.push(Number(k))
              }
            })
            frameNumbers.sort((a, b) => a - b)
          }

          if (includeAnnotations) {
            for (const frameNum of frameNumbers) {
              const frameRegions = regions[frameNum]
              const jsonData = buildLabelmeJsonForFrame(item, frameNum, frameRegions, dimensions || {})
              getItemFolder(item).file(`${baseName}_frame_${frameNum}.json`, JSON.stringify(jsonData, null, 2))
              completedSteps++
            }
          }

          if (includeImages && frameNumbers.length > 0) {
            const videoUrl = item.url || item.file_path || ''
            if (videoUrl) {
              try {
                setBatchProgress(
                  30 + Math.floor((completedSteps / totalSteps) * 62),
                  `正在提取视频帧 (${ti + 1}/${allTaskData.length}): ${taskFolderName}/${fileName}`
                )
                const frames = await extractVideoFrames(videoUrl, frameNumbers)
                for (const { frameNumber, blob } of frames) {
                  getItemFolder(item).file(`${baseName}_frame_${frameNumber}.jpg`, blob)
                  completedSteps++
                }
              } catch (err) {
                console.warn(`视频帧提取失败: ${videoUrl}`, err.message)
                completedSteps += frameNumbers.length
              }
            }
          }
          continue
        }

        if (includeAnnotations) {
          const dimensions = await resolveExportDimensions(item)
          const jsonData = isJev
            ? buildJevJson(item, dimensions)
            : (isLabelme ? buildLabelmeJson(item, dimensions) : buildVqaJson(item, dimensions))
          getItemFolder(item).file(`${baseName}.json`, JSON.stringify(jsonData, null, 2))
          completedSteps++
        }

        if (includeImages) {
          const imageUrl = item.url || item.file_path || ''
          if (imageUrl) {
            try {
              const blob = await fetchImageAsBlob(imageUrl)
              getItemFolder(item).file(`${baseName}.${ext}`, blob)
            } catch (err) {
              console.warn(`下载失败: ${imageUrl}`, err.message)
            }
          }
          completedSteps++
        }
      }
    }

    setBatchProgress(95, '正在打包 ZIP...')
    const zipBlob = await zip.generateAsync({ type: 'blob' })

    const now = new Date()
    const timestamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}-${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}${String(now.getSeconds()).padStart(2, '0')}`
    const batchType = selectedRows.value[0]?.type || exportTaskType.value || 'batch'
    const zipFileName = `batch-${batchType}-${timestamp}-${formatSuffix}.zip`

    setBatchProgress(98, '正在下载...')
    const url = window.URL.createObjectURL(zipBlob)
    const link = document.createElement('a')
    link.href = url
    link.download = zipFileName
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    setBatchProgress(100, '导出完成')
    ElMessage.success(`批量导出成功，共 ${allTaskData.length} 个子任务，${totalItems} 个文件`)
    batchExportVisible.value = false
  } catch (err) {
    ElMessage.error(err.message || '批量导出失败')
  } finally {
    batchExporting.value = false
    setTimeout(() => {
      batchProgressPercent.value = 0
      batchProgressLabel.value = ''
    }, 1200)
  }
}

function setExportProgress(percent, label) {
  exportProgressPercent.value = percent
  exportProgressLabel.value = label
}

const handleSingleExport = async () => {
  if (exportContent.value.length === 0) {
    ElMessage.warning('请至少选择一项导出内容')
    return
  }

  exporting.value = true
  setExportProgress(0, '正在加载数据...')
  try {
    const res = await getTaskItems(exportTaskId.value, { pageSize: 99999 })
    const data = res.data || res
    const items = data.items || data || []

    if (items.length === 0) {
      ElMessage.warning('任务中没有数据可导出')
      exporting.value = false
      return
    }

    const zip = new JSZip()
    const includeAnnotations = exportContent.value.includes('annotations')
    const includeImages = exportContent.value.includes('images')
    const includeVideoSegments = exportContent.value.includes('video_segments')
    const isLabelme = exportFormat.value === 'labelme'
    const isJev = exportFormat.value === 'jev'
    const isVideoSeg = isVideoSegTask(exportTaskType.value)
    const groupByCategory = exportGroupByCategory.value && exportTaskType.value === 'image_cls'

    let subDirName = exportTaskName.value
    const firstFilePath = items[0].file_path || items[0].filePath || ''
    if (firstFilePath) {
      const parts = firstFilePath.replace(/\\/g, '/').split('/')
      if (parts.length >= 2) subDirName = parts[1]
    }

    setExportProgress(2, '正在写入任务信息...')
    const taskInfo = {
      task_id: exportTaskId.value,
      task_name: exportTaskName.value,
      total_items: items.length,
      export_format: exportFormat.value,
      export_time: new Date().toISOString(),
      export_content: exportContent.value,
      group_by_category: groupByCategory || undefined
    }
    zip.file('task-info.json', JSON.stringify(taskInfo, null, 2))

    const datasetFolder = groupByCategory ? null : zip.folder('dataset')
    const categoryFolderMap = new Map()

    function getItemFolder(item) {
      if (!groupByCategory) return datasetFolder
      const cat = getItemCategory(item)
      const catKey = sanitizeFileName(cat)
      if (!categoryFolderMap.has(catKey)) {
        categoryFolderMap.set(catKey, zip.folder(catKey))
      }
      return categoryFolderMap.get(catKey)
    }
    // Pre-calculate total steps for progress
    let totalSteps = 0
    for (let i = 0; i < items.length; i++) {
      const item = items[i]
      if (isLabelme && item.file_type === 'video') {
        const annotation = item.annotation || {}
        const regions = annotation.regions || {}
        let frameCount = 0
        if (typeof regions === 'object' && !Array.isArray(regions)) {
          frameCount = Object.keys(regions).filter(k => {
            const regs = regions[k]
            return Array.isArray(regs) && regs.length > 0
          }).length
        }
        if (includeAnnotations) totalSteps += frameCount
        if (includeImages) totalSteps += frameCount
      } else if (isVideoSeg && includeVideoSegments) {
        if (includeAnnotations) totalSteps++
        if (includeImages) totalSteps++
        const annotation = item.annotation || {}
        const regions = annotation.regions || []
        if (Array.isArray(regions)) {
          totalSteps += regions.filter(r => r.type === 'video_segment').length
        }
      } else {
        if (includeAnnotations) totalSteps++
        if (includeImages) totalSteps++
      }
    }
    if (totalSteps === 0) totalSteps = 1

    let completedSteps = 0

    setExportProgress(3, `共 ${items.length} 个文件，开始导出...`)

    for (let i = 0; i < items.length; i++) {
      const item = items[i]
      const fileName = item.file_name || item.name || `item_${i + 1}`
      const baseName = getBaseFileName(fileName)
      const ext = getFileExtension(fileName)

      // === video_seg with video_segments: extract per-segment videos + JSONs ===
      if (isVideoSeg && includeVideoSegments) {
        const annotation = item.annotation || {}
        const regions = annotation.regions || []
        const segRegions = Array.isArray(regions)
          ? regions.filter(r => r.type === 'video_segment')
          : []

        // Download video once for raw video + segment extraction + resolution
        let videoBlob = null
        const videoUrl = item.url || item.file_path || ''
        if (videoUrl && (includeAnnotations || includeImages || segRegions.length > 0)) {
          try {
            setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在下载视频 (${i + 1}/${items.length}): ${fileName}`)
            videoBlob = await fetchFileAsBlob(videoUrl)
          } catch (err) {
            console.warn(`视频下载失败: ${videoUrl}`, err.message)
          }
        }

        // 视频分辨率：优先从下载的视频读取，读取失败则回退到标注中记录的值
        let videoDimensions = null
        if (videoBlob) {
          videoDimensions = await loadMediaDimensionsFromBlob(videoBlob, 'video').catch(() => null)
        }

        // Write main annotation JSON
        if (includeAnnotations) {
          setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在写入标注 (${i + 1}/${items.length}): ${fileName}`)
          const dimensions = videoDimensions || await resolveExportDimensions(item)
          const jsonData = isJev ? buildJevJson(item, dimensions) : buildVqaJson(item, dimensions)
          getItemFolder(item).file(`${baseName}.json`, JSON.stringify(jsonData, null, 2))
          completedSteps++
        }

        // Save raw video to zip
        if (includeImages && videoBlob) {
          getItemFolder(item).file(`${baseName}.${ext}`, videoBlob)
          completedSteps++
        }

        // Extract video segments + write per-segment JSONs (after extraction to get correct extension)
        if (videoBlob) {
          const segWidth = videoDimensions?.width || Number(annotation.image_width) || 0
          const segHeight = videoDimensions?.height || Number(annotation.image_height) || 0
          const segFps = getExportFps(item)
          for (let si = 0; si < segRegions.length; si++) {
            const seg = segRegions[si]
            const segIndex = String(si).padStart(3, '0')
            setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在分割视频 (${i + 1}/${items.length}): ${fileName} ${segIndex}`)
            try {
              const { blob: segBlob, ext: segExt } = await extractVideoSegment(videoBlob, seg.startTime, seg.endTime)
              const segFileName = `${baseName}_${segIndex}.${segExt}`
              getItemFolder(item).file(`video_seg/${segFileName}`, segBlob)
              const segData = {
                file_name: segFileName,
                file_type: 'video',
                image_width: segWidth,
                image_height: segHeight,
                fps: segFps,
                category: seg.category || '',
                startTime: seg.startTime,
                endTime: seg.endTime,
                startFrame: seg.startFrame,
                endFrame: seg.endFrame,
                ...(isJev
                  ? { jev: seg.jev || createEmptyJev() }
                  : { messages: seg.messages || [] }),
                video_file: `video_seg/${segFileName}`
              }
              getItemFolder(item).file(`video_seg/${baseName}_${segIndex}.json`, JSON.stringify(segData, null, 2))
            } catch (err) {
              console.warn(`分段提取失败: ${fileName} ${segIndex}`, err.message)
            }
            completedSteps++
          }
        }
        continue
      }

      // Video + Labelme: extract frames as images + per-frame labelme JSONs
      if (isLabelme && item.file_type === 'video') {
        const annotation = item.annotation || {}
        const regions = annotation.regions || {}
        const frameNumbers = []
        const dimensions = includeAnnotations ? await resolveExportDimensions(item) : null
        if (typeof regions === 'object' && !Array.isArray(regions)) {
          Object.keys(regions).forEach(k => {
            const regs = regions[k]
            if (Array.isArray(regs) && regs.length > 0) {
              frameNumbers.push(Number(k))
            }
          })
          frameNumbers.sort((a, b) => a - b)
        }

        if (includeAnnotations) {
          for (const frameNum of frameNumbers) {
            setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在写入标注 (${i + 1}/${items.length}): ${fileName} 帧${frameNum}`)
            const frameRegions = regions[frameNum]
            const jsonData = buildLabelmeJsonForFrame(item, frameNum, frameRegions, dimensions || {})
            getItemFolder(item).file(`${baseName}_frame_${frameNum}.json`, JSON.stringify(jsonData, null, 2))
            completedSteps++
          }
        }

        if (includeImages && frameNumbers.length > 0) {
          const videoUrl = item.url || item.file_path || ''
          if (videoUrl) {
            try {
              setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在提取视频帧 (${i + 1}/${items.length}): ${fileName}`)
              const frames = await extractVideoFrames(videoUrl, frameNumbers)
              for (const { frameNumber, blob } of frames) {
                getItemFolder(item).file(`${baseName}_frame_${frameNumber}.jpg`, blob)
                completedSteps++
              }
            } catch (err) {
              console.warn(`视频帧提取失败: ${videoUrl}`, err.message)
              completedSteps += frameNumbers.length
            }
          }
        }
        continue
      }

      // Original logic for non-video or VQA/JEV format
      if (includeAnnotations) {
        setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在写入标注 (${i + 1}/${items.length}): ${fileName}`)
        const dimensions = await resolveExportDimensions(item)
        const jsonData = isJev
          ? buildJevJson(item, dimensions)
          : (isLabelme ? buildLabelmeJson(item, dimensions) : buildVqaJson(item, dimensions))
        getItemFolder(item).file(`${baseName}.json`, JSON.stringify(jsonData, null, 2))
        completedSteps++
      }

      if (includeImages) {
        setExportProgress(3 + Math.floor(completedSteps / totalSteps * 92), `正在下载 (${i + 1}/${items.length}): ${fileName}`)
        const imageUrl = item.url || item.file_path || ''
        if (imageUrl) {
          try {
            const blob = await fetchImageAsBlob(imageUrl)
            getItemFolder(item).file(`${baseName}.${ext}`, blob)
          } catch (err) {
            console.warn(`下载失败: ${imageUrl}`, err.message)
          }
        }
        completedSteps++
      }
    }

    setExportProgress(95, '正在打包 ZIP...')
    const zipBlob = await zip.generateAsync({ type: 'blob' })

    const formatLabels = { vqa: 'VQA', labelme: 'Labelme', jev: 'JEV' }
    const formatSuffix = formatLabels[exportFormat.value] || exportFormat.value.toUpperCase()
    const now = new Date()
    const timestamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}-${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}${String(now.getSeconds()).padStart(2, '0')}`
    const zipFileName = `${exportTaskType.value}-${sanitizeFileName(subDirName || exportTaskName.value)}-${formatSuffix}.zip`

    setExportProgress(98, '正在下载...')
    const url = window.URL.createObjectURL(zipBlob)
    const link = document.createElement('a')
    link.href = url
    link.download = zipFileName
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    setExportProgress(100, '导出完成')
    ElMessage.success('导出成功')
    exportVisible.value = false
  } catch (err) {
    ElMessage.error(err.message || '导出失败')
  } finally {
    exporting.value = false
    setTimeout(() => {
      exportProgressPercent.value = 0
      exportProgressLabel.value = ''
    }, 1200)
  }
}

function setImportProgress(percent, label) {
  importProgressPercent.value = percent
  importProgressLabel.value = label
}

const handleImportFileChange = (file, files) => {
  const isJson = file.raw?.type === 'application/json' || file.name?.endsWith('.json')
  if (!isJson) {
    const idx = files.indexOf(file)
    if (idx >= 0) files.splice(idx, 1)
    ElMessage.error(`"${file.name}" 不是 JSON 文件，已跳过`)
    return
  }
  importFileList.value = files
}

const handleImportFileRemove = (_file, files) => {
  importFileList.value = files
}

function mergeCategories(existingCategories, importedCategories) {
  const merged = new Map()
  if (Array.isArray(existingCategories)) {
    existingCategories.forEach(cat => {
      if (cat && cat.name) merged.set(cat.name, { ...cat })
    })
  }
  if (Array.isArray(importedCategories)) {
    importedCategories.forEach(cat => {
      if (cat && cat.name) merged.set(cat.name, { ...cat })
    })
  }
  return Array.from(merged.values())
}

function extractCategoriesFromRegions(regions, categoryColorMap) {
  const catMap = new Map()
  if (!Array.isArray(regions)) return []
  regions.forEach(region => {
    if (!region.category || catMap.has(region.category)) return
    const color = region.color || (categoryColorMap?.get(region.category)) || ''
    catMap.set(region.category, {
      id: 'cat_' + Date.now() + '_' + Math.random().toString(36).substring(2, 11),
      name: region.category,
      color: color,
      lineWidth: region.lineWidth || 2
    })
  })
  return Array.from(catMap.values())
}

function parseVqaJson(json) {
  return {
    file_name: json.file_name || json.filename || '',
    file_type: json.file_type || 'image',
    image_width: json.image_width || 0,
    image_height: json.image_height || 0,
    regions: json.regions || [],
    messages: json.messages || [],
    categories: json.categories || [],
    frames: json.frames || []
  }
}

function parseJevJson(json) {
  const jev = json.jev || (
    (json.state || json.question)
      ? { state: json.state || { task: '' }, question: json.question || [] }
      : null
  )
  return {
    file_name: json.file_name || json.filename || json.path || '',
    file_type: json.file_type || (json.type === 'video' ? 'video' : 'image'),
    image_width: json.image_width || 0,
    image_height: json.image_height || 0,
    regions: json.regions || [],
    jev,
    categories: json.categories || [],
    frames: json.frames || []
  }
}

function parseLabelmeJson(json, categoryColorMap) {
  const shapes = (json.shapes || []).map(shape => {
    let points = shape.points || []
    if (shape.shape_type === 'rectangle' && points.length === 4) {
      points = [points[0], points[2]]
    }
    const category = shape.label || ''
    if (category && categoryColorMap && !categoryColorMap.has(category)) {
      const idx = categoryColorMap.size
      categoryColorMap.set(category, colorPool[idx % colorPool.length])
    }
    return {
      type: shape.shape_type || 'polygon',
      category,
      color: categoryColorMap?.get(category) || '',
      lineWidth: 2,
      id: '',
      points: points.map(p => ({ x: p[0], y: p[1] })),
      messages: shape.messages || []
    }
  })
  return {
    file_name: json.imagePath || '',
    file_type: 'image',
    image_width: json.imageWidth || 0,
    image_height: json.imageHeight || 0,
    regions: shapes,
    messages: json.messages || [],
    categories: [],
    frames: []
  }
}

const handleSingleImport = async () => {
  if (importFileList.value.length === 0) {
    ElMessage.warning('请先选择文件')
    return
  }

  importing.value = true
  importShowResult.value = false
  importResultSuccess.value = 0
  importResultFailed.value = 0
  importResultErrors.value = []

  try {
    setImportProgress(0, '正在加载任务数据...')
    const itemsRes = await getTaskItems(importTaskId.value, { pageSize: 99999 })
    const data = itemsRes.data || itemsRes
    const items = data.items || data || []

    const itemMap = new Map()
    items.forEach(item => {
      const name = item.file_name || item.name || ''
      const baseName = getBaseFileName(name)
      itemMap.set(baseName, item)
    })

    const total = importFileList.value.length
    const isLabelme = importFormat.value === 'labelme'
    const isJev = importFormat.value === 'jev'
    const categoryColorMap = isLabelme ? new Map() : null

    for (let i = 0; i < total; i++) {
      const fileItem = importFileList.value[i]
      const file = fileItem.raw
      const fileName = fileItem.name

      setImportProgress(Math.floor((i / total) * 95), `正在导入 (${i + 1}/${total}): ${fileName}`)

      try {
        const text = await file.text()
        const json = JSON.parse(text)

        const parsed = isLabelme
          ? parseLabelmeJson(json, categoryColorMap)
          : (isJev ? parseJevJson(json) : parseVqaJson(json))
        const fileBaseName = getBaseFileName(parsed.file_name)

        const matchedItem = itemMap.get(fileBaseName)
        if (!matchedItem) {
          importResultFailed.value++
          importResultErrors.value.push({ file: fileName, reason: `未找到匹配的图片: ${parsed.file_name}` })
          continue
        }

        let existingCategories = []
        try {
          const existingRes = await getAnnotation(importTaskId.value, matchedItem.id)
          const existingData = existingRes.data || {}
          existingCategories = existingData.categories || []
        } catch {
        }

        let importedCategories = parsed.categories || []
        if (isLabelme && importedCategories.length === 0) {
          importedCategories = extractCategoriesFromRegions(parsed.regions, categoryColorMap)
        }

        const mergedCategories = mergeCategories(existingCategories, importedCategories)

        await saveAnnotation(importTaskId.value, matchedItem.id, {
          regions: parsed.regions,
          messages: parsed.messages || [],
          jev: parsed.jev || null,
          categories: mergedCategories,
          image_width: parsed.image_width,
          image_height: parsed.image_height,
          frames: parsed.frames,
          status: 'annotated'
        })

        importResultSuccess.value++
      } catch (err) {
        importResultFailed.value++
        importResultErrors.value.push({ file: fileName, reason: err.message || '解析失败' })
      }
    }

    setImportProgress(100, '导入完成')
    importShowResult.value = true
    importUploadRef.value?.clearFiles()
    importFileList.value = []

    if (importResultFailed.value === 0) {
      ElMessage.success(`全部导入成功：${importResultSuccess.value} 个文件`)
    } else {
      ElMessage.warning(`导入完成：成功 ${importResultSuccess.value} 个，失败 ${importResultFailed.value} 个`)
    }
  } catch (err) {
    ElMessage.error(err.message || '导入失败')
  } finally {
    importing.value = false
    setTimeout(() => {
      importProgressPercent.value = 0
      importProgressLabel.value = ''
    }, 1200)
  }
}

onMounted(() => {
  if (!userStore.userInfo && userStore.token) {
    userStore.fetchUserInfo().catch(() => {
    })
  }
  fetchMainTaskInfo()
  fetchSubTasks()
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


.goback-button {
  margin: 0;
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

.back-btn {
  color: white;
  background: rgba(255, 255, 255, 0.15);
  border: 0;
  font-size: 14px;
}

.back-btn:hover {
  background: rgba(255, 255, 255, 0.3);
  color: white;
}

.control-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px;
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

:deep(.task-table .el-table__body tr.current-row > td) {
  background-color: rgba(75, 178, 107, 0.2) !important;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.table-header-actions {
  display: flex;
  align-items: center;
  gap: 0px;
}

.pill-btn {
  padding: 4px;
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
  margin: 0px;
  padding: 0px;
  width: 300px;
  font-size: 14px;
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

.member-cell {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  justify-content: center;
  align-items: center;
  cursor: pointer;
  min-height: 28px;
  padding: 2px 0;
}

.member-tag {
  cursor: pointer;
}

.member-placeholder {
  font-size: 13px;
  color: #c0c4cc;
}

.member-popover {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.member-popover-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.member-popover-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.batch-export-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.batch-export-subtitle {
  font-size: 13px;
  color: #666;
  margin-bottom: 4px;
}

.batch-export-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  background: #ffffff;
  border-radius: 5px;
  border: 1px solid #ddd;
}

.batch-divider {
  width: 100%;
  border: none;
  height: 1px;
  background-color: #ccc;
  margin: 0 auto;
}

.batch-info-item {
  display: flex;
  align-items: center;
  gap: 0;
}

.batch-info-label {
  font-size: 14px;
  color: #666;
  min-width: 70px;
  font-weight: 500;
}

.batch-export-actions {
  display: flex;
  justify-content: center;
  padding-top: 4px;
}

.batch-action-btn {
  padding: 10px 32px;
}

.batch-progress-area {
  padding: 16px 20px;
  background: #f8faf8;
  border-radius: 8px;
  border: 1px solid #e0e8e0;
}

.batch-progress-label {
  font-size: 13px;
  color: #666;
  margin-bottom: 8px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.batch-info-item--block {
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}

.import-info-item {
  align-items: flex-start;
}

.import-info-item .batch-info-label {
  padding-top: 6px;
}

.import-dialog-uploader {
  flex: 1;
  width: 100%;
}

.import-dialog :deep(.el-dialog__body) {
  max-height: 60vh;
  overflow-y: auto;
}

.import-dialog-uploader :deep(.el-upload) {
  width: 100%;
}

.import-dialog-uploader :deep(.el-upload-dragger) {
  width: 100%;
  padding: 20px;
}

.import-dialog-uploader :deep(.el-upload-list) {
  max-height: 200px;
  overflow-y: auto;
  gap: 0 !important;
}

.import-dialog-uploader :deep(.el-upload-list__item) {
  margin: 0px !important;
  padding: 1px !important;
  line-height: 1.2 !important;
}

.import-dialog-uploader :deep(.el-upload-list__item-name),
.import-dialog-uploader :deep(.el-upload-list__item .el-icon) {
  font-size: 13px !important;
}

.import-result-area {
  margin-top: 8px;
}

.import-result-errors {
  margin-top: 8px;
  max-height: 150px;
  overflow-y: auto;
}

.import-result-error-item {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 0;
  border-bottom: 1px solid #f0f0f0;
  font-size: 12px;
}

.import-result-error-item:last-child {
  border-bottom: none;
}

.import-result-error-file {
  color: #e6a23c;
  font-weight: 500;
}

.import-result-error-reason {
  color: #909399;
  text-align: right;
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

.editable-name-cell {
  cursor: pointer;
}

.name-text {
  font-size: 14px;
}

.name-text:hover {
  color: #409eff;
  text-decoration: underline;
}
</style>
