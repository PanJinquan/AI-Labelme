<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑任务' : '新增任务'"
    width="600px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="50px"
      class="task-form"
    >
      <el-form-item label="名称" prop="name">
        <el-input v-model="form.name" placeholder="请输入任务名称" />
      </el-form-item>

      <el-form-item label="类型" prop="type">
        <el-select v-model="form.type" placeholder="请选择任务类型" style="width: 100%">
          <el-option
            v-for="option in TASK_TYPE_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="文件" prop="files">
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
              支持图片(jpg/png/webp)或视频(mp4/avi)，不能同时上传两种类型
            </div>
          </template>
        </el-upload>

        <div v-if="uploadProgress > 0 && uploadProgress < 100" class="upload-progress">
          <el-progress :percentage="uploadProgress" :stroke-width="16" />
        </div>

        <div v-if="fileList.length > 0" class="file-list">
          <div class="file-list-header">
            <span>已选择 {{ fileList.length }} 个文件</span>
            <span v-if="fileType" class="file-type-tag">{{ fileType === 'image' ? '图片' : '视频' }}</span>
          </div>
        </div>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">
        确定
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { createTask, updateTask, uploadFile } from '../api/task.js'
import { TASK_TYPE_OPTIONS } from '../utils/taskTypes.js'
import { prepareVideoUpload } from '../utils/videoUpload.js'

const props = defineProps({
  modelValue: Boolean,
  isEdit: Boolean,
  editData: Object
})

const emit = defineEmits(['update:modelValue', 'success'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const formRef = ref(null)
const submitting = ref(false)
const uploadProgress = ref(0)
const fileList = ref([])

const form = reactive({
  name: '',
  type: '',
  files: []
})

const rules = {
  name: [
    { required: true, message: '请输入任务名称', trigger: 'blur' },
    { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'blur' }
  ],
  type: [
    { required: true, message: '请选择任务类型', trigger: 'change' }
  ]
}

const imageTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']
const videoTypes = ['video/mp4', 'video/avi', 'video/x-msvideo']

const fileType = computed(() => {
  if (fileList.value.length === 0) return null
  const firstFile = fileList.value[0].raw
  if (imageTypes.includes(firstFile.type)) return 'image'
  if (videoTypes.includes(firstFile.type)) return 'video'
  return null
})

const acceptTypes = computed(() => {
  if (fileList.value.length === 0) {
    return '.jpg,.jpeg,.png,.webp,.mp4,.avi'
  }
  if (fileType.value === 'image') {
    return '.jpg,.jpeg,.png,.webp'
  }
  if (fileType.value === 'video') {
    return '.mp4,.avi'
  }
  return ''
})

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
}

const handleFileRemove = () => {
  if (fileList.value.length === 0) {
    uploadProgress.value = 0
  }
}

const handleClose = () => {
  formRef.value?.resetFields()
  fileList.value = []
  uploadProgress.value = 0
  visible.value = false
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const taskData = {
      name: form.name,
      type: form.type
    }

    let taskId
    if (props.isEdit) {
      await updateTask(props.editData.id, taskData)
      taskId = props.editData.id
      ElMessage.success('更新成功')
    } else {
      const res = await createTask(taskData)
      taskId = res.id || res.data?.id
      ElMessage.success('创建成功')
    }

    if (fileList.value.length > 0 && taskId) {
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

      await uploadFile(taskId, formData, (progressEvent) => {
        if (progressEvent.total) {
          uploadProgress.value = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          )
        }
      })
      ElMessage.success('文件上传成功')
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
    if (props.isEdit && props.editData) {
      form.name = props.editData.name || ''
      form.type = props.editData.type || ''
    } else {
      form.name = ''
      form.type = ''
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
  width: 100%;
}

.upload-progress {
  margin-top: 12px;
}

.file-list {
  margin-top: 12px;
  padding: 8px 12px;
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
</style>
