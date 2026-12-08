<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑主任务' : '新增主任务'"
    width="550px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="70px"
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
        <div v-if="typeDescription" class="type-description">
          <el-icon class="type-description-icon"><InfoFilled /></el-icon>
          <span>{{ typeDescription }}</span>
        </div>
      </el-form-item>

      <el-form-item label="描述" prop="description">
        <el-input
          v-model="form.description"
          type="textarea"
          :rows="3"
          placeholder="请输入任务描述（可选）"
        />
      </el-form-item>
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
import { InfoFilled } from '@element-plus/icons-vue'
import { createMainTask, updateMainTask } from '../api/mainTask.js'
import { TASK_TYPE_OPTIONS, getTaskTypeDescription } from '../utils/taskTypes.js'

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

const form = reactive({
  name: '',
  type: '',
  description: ''
})

const typeDescription = computed(() => getTaskTypeDescription(form.type))

const rules = {
  name: [
    { required: true, message: '请输入任务名称', trigger: 'blur' },
    { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'blur' }
  ],
  type: [
    { required: true, message: '请选择任务类型', trigger: 'change' }
  ]
}

const handleClose = () => {
  formRef.value?.resetFields()
  visible.value = false
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const taskData = {
      name: form.name,
      type: form.type,
      description: form.description
    }

    if (props.isEdit) {
      await updateMainTask(props.editData.id, taskData)
      ElMessage.success('更新成功')
    } else {
      await createMainTask(taskData)
      ElMessage.success('创建成功')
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
      form.description = props.editData.description || ''
    } else {
      form.name = ''
      form.type = ''
      form.description = ''
    }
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

.type-description {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 8px;
  padding: 8px 12px;
  width: 100%;
  box-sizing: border-box;
  font-size: 13px;
  line-height: 1.6;
  color: #606266;
  background-color: #f4f4f5;
  border-radius: 4px;
}

.type-description-icon {
  margin-top: 3px;
  color: #909399;
  flex-shrink: 0;
}
</style>
