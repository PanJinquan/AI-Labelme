<template>
  <el-dialog
    v-model="visible"
    :title="isEditMode ? '修改任务' : '新增任务'"
    width="650px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="80px"
      class="task-form"
    >
      <el-form-item label="任务名称" prop="subName">
        <el-input
          v-model="form.subName"
          placeholder="请输入子任务名称，如：标注任务"
          style="width: 500px"
        />
      </el-form-item>
      <el-form-item label="上传文件" prop="files">
        <el-upload
          ref="uploadRef"
          v-model:file-list="fileList"
          drag
          action="#"
          :auto-upload="false"
          :on-change="handleFileChange"
          :on-remove="handleFileRemove"
          :accept="acceptTypes"
          multiple
          class="upload-area"
        >
          <el-icon class="el-icon--upload"><upload-filled /></el-icon>
          <div class="el-upload__text">
            将文件拖到此处，或 <em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
                  {{ uploadHint }}
            </div>
          </template>
        </el-upload>

        <div v-if="fileList.length > 0" class="file-list">
          <div class="file-list-header">
            <span>已选择 {{ fileList.length }} 个文件</span>
            <span v-if="fileType" class="file-type-tag">{{ fileType === 'image' ? '图片' : '视频' }}</span>
          </div>
        </div>
      </el-form-item>

      <el-form-item label="任务数量" prop="taskCount">
        <div class="task-count-field">
          <el-input-number
            v-model="form.taskCount"
            :min="1"
            :max="fileList.length || 1"
            :disabled="isVideoTask || isEditMode"
            style="width: 190px"
          />
          <span class="field-hint">
            <template v-if="isEditMode">
              修改任务时不可调整任务数量
            </template>
            <template v-else-if="isVideoTask">
              视频任务将按文件数拆分为 {{ form.taskCount }} 个子任务，每个子任务包含 1 个视频
            </template>
            <template v-else>
              将 {{ fileList.length || 0 }} 个文件分解为 {{ form.taskCount }} 个子任务
              <template v-if="fileList.length > 0 && form.taskCount > 0">
                ，每个子任务约 {{ Math.ceil(fileList.length / form.taskCount) }} 个文件
              </template>
            </template>
          </span>
        </div>
      </el-form-item>

      <el-form-item label="分配方法" prop="assignMethod">
        <el-radio-group v-model="form.assignMethod" :disabled="isEditMode">
          <el-radio value="sequential">顺序分配</el-radio>
          <el-radio value="random">随机分配</el-radio>
        </el-radio-group>
      </el-form-item>

      <div v-if="uploadProgress > 0 && uploadProgress < 100" class="upload-progress">
        <el-progress :percentage="uploadProgress" :stroke-width="16" />
        <span class="progress-label">正在上传文件...</span>
      </div>
    </el-form>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">
          确定
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { createSubTasksBatch, updateTask, uploadFile } from '../api/task.js'
import { getAcceptedUploadExtensions, getAcceptedUploadHint, getTaskMediaType } from '../utils/taskTypes.js'
import { prepareVideoUpload } from '../utils/videoUpload.js'

const props = defineProps({
  modelValue: Boolean,
  mainTaskId: [String, Number],
  mainTaskType: {
    type: String,
    default: ''
  },
  editTaskId: {
    type: Number,
    default: null
  },
  editTaskName: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue', 'success'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const isEditMode = computed(() => props.editTaskId != null)

const formRef = ref(null)
const submitting = ref(false)
const uploadProgress = ref(0)
const fileList = ref([])

const form = reactive({
  subName: '',
  taskCount: 1,
  assignMethod: 'sequential'
})

const rules = {
  subName: [
    { required: true, message: '请输入子任务名称', trigger: 'blur' }
  ],
  taskCount: [
    { required: true, message: '请输入任务数量', trigger: 'blur' }
  ]
}

const imageTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']
const videoTypes = ['video/mp4', 'video/avi', 'video/x-msvideo']
const requiredMediaType = computed(() => getTaskMediaType(props.mainTaskType))

const fileType = computed(() => {
  if (fileList.value.length === 0) return null
  const firstFile = fileList.value[0].raw
  if (imageTypes.includes(firstFile.type)) return 'image'
  if (videoTypes.includes(firstFile.type)) return 'video'
  return null
})

const isVideoTask = computed(() => fileType.value === 'video')

const syncTaskCount = () => {
  if (isVideoTask.value) {
    form.taskCount = fileList.value.length || 1
  } else if (form.taskCount > fileList.value.length) {
    form.taskCount = Math.max(1, fileList.value.length)
  }
}

const acceptTypes = computed(() => {
  if (fileList.value.length === 0) {
    return getAcceptedUploadExtensions(props.mainTaskType)
  }
  if (fileType.value === 'image') {
    return '.jpg,.jpeg,.png,.webp'
  }
  if (fileType.value === 'video') {
    return '.mp4,.avi'
  }
  return ''
})

const uploadHint = computed(() => getAcceptedUploadHint(props.mainTaskType))

const handleFileChange = (file) => {
  const currentType = file.raw.type
  const isImage = imageTypes.includes(currentType)
  const isVideo = videoTypes.includes(currentType)

  if (!isImage && !isVideo) {
    ElMessage.error('不支持的文件格式')
    const index = fileList.value.findIndex(f => f.uid === file.uid)
    if (index > -1) {
      fileList.value.splice(index, 1)
    }
    return
  }

  if (requiredMediaType.value === 'image' && !isImage) {
    ElMessage.error('当前任务仅支持上传图片文件')
    const index = fileList.value.findIndex(f => f.uid === file.uid)
    if (index > -1) {
      fileList.value.splice(index, 1)
    }
    return
  }

  if (requiredMediaType.value === 'video' && !isVideo) {
    ElMessage.error('当前任务仅支持上传视频文件')
    const index = fileList.value.findIndex(f => f.uid === file.uid)
    if (index > -1) {
      fileList.value.splice(index, 1)
    }
    return
  }

  // 不能同时上传图片和视频
  if (fileList.value.length > 1) {
    const existingType = fileType.value
    if ((existingType === 'image' && isVideo) || (existingType === 'video' && isImage)) {
      ElMessage.error('不能同时上传图片和视频')
      const index = fileList.value.findIndex(f => f.uid === file.uid)
      if (index > -1) {
        fileList.value.splice(index, 1)
      }
      return
    }
  }

  // 检查是否有相同文件名的文件已被选中
  const duplicateName = fileList.value.find(
    f => f.uid !== file.uid && f.name === file.name
  )
  if (duplicateName) {
    ElMessage.warning(`文件「${file.name}」已存在，请勿重复添加`)
    const index = fileList.value.findIndex(f => f.uid === file.uid)
    if (index > -1) {
      fileList.value.splice(index, 1)
    }
    return
  }

  syncTaskCount()
}

const handleFileRemove = () => {
  if (fileList.value.length === 0) {
    uploadProgress.value = 0
  }
  syncTaskCount()
}

const handleClose = () => {
  formRef.value?.resetFields()
  form.subName = ''
  form.taskCount = 1
  form.assignMethod = 'sequential'
  fileList.value = []
  uploadProgress.value = 0
  visible.value = false
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    if (isEditMode.value) {
      // 编辑模式：更新任务名称 + 追加文件
      await updateTask(props.editTaskId, { name: form.subName })

      if (fileList.value.length > 0) {
        const raws = fileList.value.map(file => file.raw)
        const prepare = await prepareVideoUpload(raws, (progressEvent) => {
          if (progressEvent.total) {
            uploadProgress.value = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            )
          }
        })
        if (!prepare.proceed) {
          return
        }

        const formData = new FormData()
        if (prepare.tempToken) {
          formData.append('temp_token', prepare.tempToken)
          formData.append('convert', prepare.convert ? 'true' : 'false')
        } else {
          raws.forEach(file => formData.append('files', file))
        }
        const res = await uploadFile(props.editTaskId, formData, (progressEvent) => {
          if (progressEvent.total) {
            uploadProgress.value = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            )
          }
        })
        const data = res.data || res
        if (data.skipped > 0 && data.skippedFiles) {
          ElMessage.warning(`以下 ${data.skipped} 个文件已存在，已跳过：${data.skippedFiles.join('、')}`)
        }
      }
      ElMessage.success('任务修改成功')
    } else {
      // 创建模式
      if (fileList.value.length === 0) {
        ElMessage.warning('请先选择要上传的文件')
        return
      }
      const raws = fileList.value.map(file => file.raw)
      const prepare = await prepareVideoUpload(raws, (progressEvent) => {
        if (progressEvent.total) {
          uploadProgress.value = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          )
        }
      })
      if (!prepare.proceed) {
        return
      }

      const formData = new FormData()
      formData.append('parent_task_id', props.mainTaskId)
      formData.append('task_count', form.taskCount)
      formData.append('assign_method', form.assignMethod)
      formData.append('sub_name', form.subName)
      if (prepare.tempToken) {
        formData.append('temp_token', prepare.tempToken)
        formData.append('convert', prepare.convert ? 'true' : 'false')
      } else {
        raws.forEach(file => formData.append('files', file))
      }

      await createSubTasksBatch(formData, (progressEvent) => {
        if (progressEvent.total) {
          uploadProgress.value = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          )
        }
      })
      ElMessage.success('子任务创建成功')
    }
    emit('success')
    handleClose()
  } catch (error) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

watch(() => props.modelValue, (val) => {
  if (val) {
    if (isEditMode.value) {
      form.subName = props.editTaskName || ''
      form.taskCount = 1
      form.assignMethod = 'sequential'
    } else {
      form.subName = ''
      form.taskCount = 1
      form.assignMethod = 'sequential'
    }
    fileList.value = []
    uploadProgress.value = 0
  }
})

function isInputElement(target) {
  if (!target) return false
  const inputTypes = ['INPUT', 'TEXTAREA', 'SELECT']
  return inputTypes.includes(target.tagName) || target.isContentEditable
}

function onKeyDown(e) {
  if (visible.value) {
    if (e.key === 'Enter') {
      e.preventDefault()
      handleSubmit()
      return
    }
    if (e.key === 'Delete' && !isInputElement(e.target)) {
      e.preventDefault()
      handleClose()
      return
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
})
</script>

<style scoped>

.dialog-footer {
  display: flex;
  justify-content: center;
  gap: 12px;
}

:deep(.el-dialog__body) {
  max-height: 60vh;
  overflow-y: auto;
}

:deep(.el-button:focus-visible),
:deep(.el-button:focus),
:deep(button:focus-visible),
button:focus-visible {
  outline: none;
  box-shadow: none;
}

.task-form {
  padding: 10px 0;
}

.upload-area {
  width: 500px;
}

:deep(.el-upload-list) {
  max-height: 200px;
  overflow-y: auto;
  gap: 0 !important;
}

:deep(.el-upload-list__item) {
  margin: 0px !important;
  padding: 1px !important;
  line-height: 1.2 !important;
}

:deep(.el-upload-list__item .el-upload-list__item-name),
:deep(.el-upload-list__item .el-icon) {
  font-size: 13px !important;
}

:deep(.el-upload-list__item-name) {
  font-size: 13px !important;
}

.upload-progress {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.progress-label {
  font-size: 13px;
  color: #909399;
}

.file-list {
  margin-top: 2px;
  padding: 2px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.file-list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  color: #606266;
}

.file-type-tag {
  padding: 2px 8px;
  background-color: #e6f7ff;
  color: #1890ff;
  border-radius: 4px;
  font-size: 12px;
}

.task-count-field {
  display: flex;
  flex-direction: column;
  gap: 0;
}

.field-hint {
  margin-top: 0;
  font-size: 13px;
  color: #909399;
}
</style>
