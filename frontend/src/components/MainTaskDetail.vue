<template>
  <el-dialog
    v-model="visible"
    title="主任务详情"
    width="800px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div v-if="taskInfo" class="task-detail">
      <el-descriptions :column="2" border>
        <el-descriptions-item label="名称">{{ taskInfo.name }}</el-descriptions-item>
        <el-descriptions-item label="类型">
          <el-tag>{{ getTypeLabel(taskInfo.type) }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="时间">{{ formatDateTime(taskInfo.createdAt) }}</el-descriptions-item>
        <el-descriptions-item label="描述">{{ taskInfo.description || '-' }}</el-descriptions-item>
        <el-descriptions-item label="进度" :span="2">
          <div class="progress-info">
            <span>{{ taskInfo.annotatedCount || 0 }} / {{ taskInfo.totalCount || 0 }}</span>
            <el-progress
              :percentage="taskInfo.progress || 0"
              style="flex: 1; margin-left: 12px;"
            />
          </div>
        </el-descriptions-item>
      </el-descriptions>

      <div class="items-section">
        <div class="section-header">
          <h3>子任务列表</h3>
        </div>

        <el-table
          :data="taskInfo.sub_tasks || taskInfo.subTasks || []"
          style="width: 100%;"
          max-height="300"
        >
          <el-table-column type="index" label="序号" width="80" align="center" />
          <el-table-column label="名称" width="150" show-overflow-tooltip align="center">
            <template #default="scope">
              {{ scope.row.name }}
            </template>
          </el-table-column>
          <el-table-column prop="type" label="类型" width="150" align="center">
            <template #default="scope">
              <el-tag size="small">{{ getTypeLabel(scope.row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="进度" min-width="300" align="center">
            <template #default="scope">
              <div class="sub-progress">
                <el-progress
                  :percentage="scope.row.progress || 0"
                  :stroke-width="6"
                  style="width: 300px;"
                />
                <span class="progress-text">({{ scope.row.annotatedCount || 0 }} / {{ scope.row.totalCount || 0 }})</span>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { getMainTask } from '../api/mainTask.js'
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

const getTypeLabel = (type) => {
  return getTaskTypeLabel(type)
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
    const res = await getMainTask(props.taskId)
    taskInfo.value = res.data || res
  } catch (error) {
    console.error('获取主任务详情失败', error)
  }
}

const handleClose = () => {
  taskInfo.value = null
  visible.value = false
}

watch(() => props.modelValue, (val) => {
  if (val && props.taskId) {
    fetchTaskDetail()
  }
})

// 也监听 taskId 变化（主任务可能被重新赋值但没有重新打开弹窗）
watch(() => props.taskId, (newId) => {
  if (props.modelValue && newId) {
    fetchTaskDetail()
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

.sub-progress {
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-text {
  font-size: 13px;
  color: #606266;
  white-space: nowrap;
}

.items-section {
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
</style>
