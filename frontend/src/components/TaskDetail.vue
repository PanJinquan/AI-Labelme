<template>
  <el-dialog
    v-model="visible"
    title="任务详情"
    width="700px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div v-if="taskInfo" class="task-detail">
      <el-descriptions :column="2" border>
        <el-descriptions-item label="名称">{{taskInfo.name}}</el-descriptions-item>
        <el-descriptions-item label="类型">
          <el-tag>{{ getTypeLabel(taskInfo.type) }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="状态">{{ getStatusLabel(taskInfo.status) }}</el-descriptions-item>
        <el-descriptions-item label="时间">{{ formatDateTime(taskInfo.createdAt) }}</el-descriptions-item>
        <el-descriptions-item label="成员" :span="2">
          <el-tag
            v-for="member in taskInfo.members"
            :key="member.id"
            size="small"
            style="margin-right: 8px; margin-bottom: 4px;"
          >
            @{{ member.username }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="进度" :span="2">
          <div class="progress-info">
            <span>{{ taskInfo.annotatedCount || 0 }} / {{ taskInfo.totalCount || 0 }}</span>
            <el-progress
              :percentage="calculateProgress(taskInfo.annotatedCount, taskInfo.totalCount)"
              style="flex: 1; margin-left: 12px;"
            />
          </div>
        </el-descriptions-item>
      </el-descriptions>

      <div class="stats-section">
        <div class="section-header">
          <h3>标注量统计</h3>
          <span class="stats-total">总目标数: <strong>{{ statsTotal }}</strong></span>
        </div>

        <div v-if="categoryStats.length === 0" class="stats-empty">
          暂无标注数据
        </div>
        <el-table
          v-else
          :data="categoryStats"
          style="width: 100%"
          max-height="300"
        >
          <el-table-column type="index" label="序号" width="80" align="center" />
          <el-table-column prop="category" label="类别名称" min-width="200" align="center">
            <template #default="scope">
              <span class="category-name">{{ scope.row.category }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="count" label="目标数量" width="180" align="center">
            <template #default="scope">
              <el-tag size="small" type="primary">{{ scope.row.count }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { getTask } from '../api/task.js'
import request from '../utils/request.js'
import { getTaskTypeLabel } from '../utils/taskTypes.js'

const props = defineProps({
  modelValue: Boolean,
  taskId: [String, Number]
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const taskInfo = ref(null)
const categoryStats = ref([])
const statsTotal = ref(0)

const getTypeLabel = (type) => {
  return getTaskTypeLabel(type)
}

const getStatusLabel = (status) => {
  const map = {
    pending: '待标注',
    annotating: '标注中',
    annotated: '已标注',
    completed: '已完成',
    rejected: '已驳回'
  }
  return map[status] || status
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

const fetchTaskDetail = async () => {
  if (!props.taskId) return
  try {
    const res = await getTask(props.taskId)
    taskInfo.value = res.data || res
  } catch (error) {
    console.error('获取任务详情失败', error)
  }
}

const fetchStats = async () => {
  if (!props.taskId) return
  try {
    const res = await request.get(`/tasks/${props.taskId}/stats`)
    const data = res.data || res
    categoryStats.value = data.categories || []
    statsTotal.value = data.total || 0
  } catch (error) {
    console.error('获取标注统计失败', error)
  }
}

const handleClose = () => {
  taskInfo.value = null
  categoryStats.value = []
  statsTotal.value = 0
  visible.value = false
}

watch(() => props.modelValue, (val) => {
  if (val && props.taskId) {
    fetchTaskDetail()
    fetchStats()
  }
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

.task-detail {
  padding: 10px 0;
}

.progress-info {
  display: flex;
  align-items: center;
}

.stats-section {
  margin-top: 24px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.stats-total {
  font-size: 14px;
  color: #606266;
}

.stats-total strong {
  color: #303133;
  font-size: 16px;
}

.stats-empty {
  text-align: center;
  padding: 32px 0;
  color: #c0c4cc;
  font-size: 14px;
}

.category-name {
  font-weight: 500;
}
</style>
