<template>
  <div class="qa-panel">
    <div class="panel-actions">
      <el-select
          class="qa-field"
          v-model="currentSystemPrompt"
          placeholder="系统提示词"
          filterable
          allow-create
          clearable
          @clear="onSystemPromptClear"
      >
        <el-option
            v-for="opt in systemPromptOptions"
            :key="opt"
            :label="opt"
            :value="opt"
        />
      </el-select>
    </div>

    <div
        v-for="(qa, index) in localQaPairs"
        :key="index"
        class="qa-item"
    >
      <div class="qa-item-header" @click="toggleQa(index)">
        <div class="qa-item-header__left">
          <span class="qa-item-badge">{{ index + 1 }}</span>
          <span class="qa-item-summary" :title="qa.question || ''">
            {{ qa.question || '未选择问题' }}
          </span>
        </div>
        <div class="qa-item-header__right">
          <el-icon
            class="qa-item-toggle"
            :class="{ 'is-expanded': isQaExpanded(index) }"
          >
            <ArrowRight/>
          </el-icon>
          <el-button
            class="del-qa-button"
            @click.stop="removeQa(index)"
          >
            <el-icon>
              <Delete/>
            </el-icon>
          </el-button>
        </div>
      </div>

      <div v-show="isQaExpanded(index)" class="qa-item-body">
        <el-form label-position="top" size="small">
          <el-form-item label="问题">
            <el-select
              class="qa-field"
              v-model="qa.question"
              placeholder="选择问题"
              filterable
              allow-create
              clearable
              @change="updateQa(index, 'question', $event)"
            >
              <el-option
                v-for="opt in questionOptions"
                :key="opt"
                :label="opt"
                :value="opt"
              />
            </el-select>
          </el-form-item>

          <el-form-item>
            <template #label>
              <div class="qa-form-row">
                <span class="qa-form-title">答案</span>
                <el-button
                  class="ai-qa-button"
                  :loading="qa.loading"
                  @click="generateAnswer(index)"
                >
                  AI
                </el-button>
              </div>
            </template>
            <el-input
              class="qa-field"
              v-model="qa.answer"
              type="textarea"
              :autosize="{ minRows: 5, maxRows: 10 }"
              placeholder="输入答案"
              @input="updateQa(index, 'answer', $event)"
            />
          </el-form-item>
        </el-form>
      </div>
    </div>
    <el-button class="add-qa-button" @click="addQa">
      +
    </el-button>
  </div>

</template>

<script setup>
import {ref, watch, computed} from 'vue'
import {ElMessageBox} from 'element-plus'
import {ArrowRight, Delete} from '@element-plus/icons-vue'

const props = defineProps({
  fileName: {type: String, default: ''},
  messages: {type: Array, default: () => []},
  systemPromptOptions: {type: Array, default: () => []},
  questionOptions: {type: Array, default: () => []},
  isVideoTask: {type: Boolean, default: false}
})

const emit = defineEmits(['update:messages', 'ai-generate'])

const localQaPairs = ref([])
const expandedIndexes = ref([])
const hasUserSetSystemPrompt = ref(false)
const localSystemPrompt = ref('')

function syncLocalSystemPrompt() {
  if (props.messages && props.messages.length > 0) {
    const systemMsg = props.messages.find(m => m.role === 'system')
    localSystemPrompt.value = systemMsg ? systemMsg.content || '' : ''
  } else {
    localSystemPrompt.value = ''
  }
}

// 从 messages 转换为 qaPairs 格式
function messagesToQaPairs(messages) {
  if (!messages || messages.length === 0) return []
  
  const systemMsg = messages.find(m => m.role === 'system')
  const systemPrompt = systemMsg ? systemMsg.content : ''
  
  const qaPairs = []
  let currentQa = null
  
  for (const msg of messages) {
    if (msg.role === 'user') {
      currentQa = {
        system_prompt: systemPrompt,
        question: msg.content || '',
        answer: ''
      }
      qaPairs.push(currentQa)
    } else if (msg.role === 'assistant' && currentQa) {
      currentQa.answer = msg.content || ''
      currentQa = null
    }
  }
  
  return qaPairs
}

// 从 qaPairs 转换为 messages 格式
function qaPairsToMessages(qaPairs) {
  if (!qaPairs || qaPairs.length === 0) return [{role: 'system', content: currentSystemPrompt.value || ''}]
  
  const messages = [{role: 'system', content: currentSystemPrompt.value || ''}]
  
  for (const qa of qaPairs) {
    messages.push({role: 'user', content: qa.question || ''})
    messages.push({role: 'assistant', content: qa.answer || ''})
  }
  
  return messages
}

// 计算当前系统提示词
const currentSystemPrompt = computed({
  get() {
    return localSystemPrompt.value
  },
  set(val) {
    localSystemPrompt.value = val || ''
    hasUserSetSystemPrompt.value = true
    updateSystemPrompt(val)
  }
})

function updateSystemPrompt(val) {
  const normalized = val || ''

  const newMessages = [...(props.messages && props.messages.length > 0 ? props.messages : qaPairsToMessages(localQaPairs.value))]
  const systemIndex = newMessages.findIndex(m => m.role === 'system')
  if (systemIndex >= 0) {
    newMessages[systemIndex] = {role: 'system', content: normalized}
  } else {
    newMessages.unshift({role: 'system', content: normalized})
  }
  emit('update:messages', newMessages)
}

watch(
    () => props.messages,
    (val) => {
      syncLocalSystemPrompt()
      if (val && val.length > 0) {
        const newPairs = messagesToQaPairs(val)
        if (JSON.stringify(newPairs) !== JSON.stringify(localQaPairs.value)) {
          localQaPairs.value = newPairs
        }
        if (newPairs.length === 0) {
          expandedIndexes.value = []
        }
      } else {
        localQaPairs.value = []
        expandedIndexes.value = []
      }
    },
    {immediate: true, deep: true}
)

function onSystemPromptChange(val) {
  hasUserSetSystemPrompt.value = true
  updateSystemPrompt(val)
}

function onSystemPromptClear() {
  hasUserSetSystemPrompt.value = true
}

function addQa() {
  const systemPrompt = currentSystemPrompt.value || ''
  const newPairs = [
    ...localQaPairs.value,
    {system_prompt: systemPrompt, question: '', answer: ''}
  ]
  localQaPairs.value = newPairs

  emit('update:messages', qaPairsToMessages(newPairs))

  const newIndex = newPairs.length - 1
  if (!expandedIndexes.value.includes(newIndex)) {
    expandedIndexes.value = [...expandedIndexes.value, newIndex]
  }
}

async function removeQa(index) {
  try {
    await ElMessageBox.confirm('确定删除该问答吗？', '提示', {type: 'warning'})
  } catch {
    return
  }
  const newPairs = localQaPairs.value.filter((_, i) => i !== index)
  localQaPairs.value = newPairs

  emit('update:messages', qaPairsToMessages(newPairs))

  expandedIndexes.value = expandedIndexes.value
    .filter((i) => i !== index)
    .map((i) => (i > index ? i - 1 : i))
}

function updateQa(index, field, value) {
  const newPairs = [...localQaPairs.value]
  newPairs[index] = {...newPairs[index], [field]: value}
  localQaPairs.value = newPairs

  emit('update:messages', qaPairsToMessages(newPairs))
}

function generateAnswer(index) {
  const qa = ensureQaSystemPrompt(index)
  qa.loading = true
  
  // 构建 messages 格式用于 AI 生成
  const messages = qaPairsToMessages(localQaPairs.value)
  emit('ai-generate', {index, qa, messages})
}

function ensureQaSystemPrompt(index) {
  const qa = localQaPairs.value[index]
  if (!qa) return qa
  if (qa.system_prompt) return qa
  if (!currentSystemPrompt.value) return qa

  const newPairs = [...localQaPairs.value]
  newPairs[index] = {...newPairs[index], system_prompt: currentSystemPrompt.value}
  localQaPairs.value = newPairs

  emit('update:messages', qaPairsToMessages(newPairs))

  return newPairs[index]
}

function setLoading(index, loading) {
  if (localQaPairs.value[index]) {
    localQaPairs.value[index].loading = loading
  }
}

defineExpose({setLoading})

function isQaExpanded(index) {
  return expandedIndexes.value.includes(index)
}

function toggleQa(index) {
  if (isQaExpanded(index)) {
    expandedIndexes.value = expandedIndexes.value.filter((i) => i !== index)
    return
  }
  expandedIndexes.value = [...expandedIndexes.value, index]
}
</script>

<style scoped>
.qa-panel {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 6px;
  box-sizing: border-box;
  background: transparent;
  --panel-border: #dbe8df;
  --text-primary: #1f3a2d;
  --text-secondary: #5b6f64;
  --brand: #218a4a;
  --brand-hover: #4bb26b;
  --danger: #cb4d4d;
}


.panel-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}

.panel-actions .qa-field :deep(.el-select__placeholder),
.panel-actions .qa-field :deep(.el-select__selected-item),
.panel-actions .qa-field :deep(.el-input__inner) {
  font-size: 14px;
}


.qa-item {
  background: #ffffff;
  border: 1px solid var(--panel-border);
  border-radius: 5px;
  padding: 4px;
  margin-bottom: 4px;
}

.qa-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 4px 6px;
  border-radius: 5px;
  background: #ffffff;
  cursor: pointer;
  transition: all 0.2s ease;
}

.qa-item-header:hover {
  background: var(--brand-hover);
  color: #ffffff;
}

.qa-item-header__left,
.qa-item-header__right {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.qa-item-header__right {
  flex: 0 0 auto;
}

.qa-item-badge {
  display: inline-grid;
  place-items: center;  /* 同时实现水平和垂直居中 */
  height: 24px;
  padding: 0 8px;
  border-radius: 999px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  color: var(--brand);
  font-size: 12px;
  line-height: 1;
}

.qa-item-header:hover .qa-item-badge {
  border-color: rgba(255, 255, 255, 0.65);
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

.qa-item-summary {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  line-height: 1;
  color: var(--text-primary);
}

.qa-item-header:hover .qa-item-summary {
  color: #ffffff;
}

.qa-item-toggle {
  font-size: 14px;
  color: var(--text-secondary);
  flex: 0 0 auto;
  transition: transform 0.2s ease;
}

.qa-item-toggle.is-expanded {
  transform: rotate(90deg);
}

.qa-item-header:hover .qa-item-toggle {
  color: rgba(255, 255, 255, 0.9);
}

.qa-item-body {
  padding: 6px 2px 2px;
}

.qa-form-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.qa-form-title {
  font-size: 12px;
  line-height: 1;
}

.qa-field {
  width: 100%;
  font-size: 12px;
}

.del-qa-button {
  width: 26px;
  height: 26px;
  padding: 0px 0px 0px 0px;
  border-radius: 13px;
  border: 0px solid var(--panel-border);
  background: #ffffff;
  color: var(--danger);
  transition: all 0.2s ease;
}

.qa-item-header:hover .del-qa-button {
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

.qa-item-header:hover .del-qa-button:hover {
  background: var(--danger);
  color: #ffffff;
}

.del-qa-button:hover {
  background: var(--danger);
  border-color: var(--danger);
  color: #ffffff;
}

.ai-qa-button {
  width: 26px;
  height: 26px;
  padding: 0px 0px 0px 0px;
  border-radius: 13px;
  border: 0px solid var(--panel-border);
  background: #ffffff;
  color: var(--brand);
  font-weight: 600;
  transition: all 0.2s ease;
}

.ai-qa-button:hover {
  background: var(--brand-hover);
  border-color: var(--brand-hover);
  color: #ffffff;
}


.add-qa-button {
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  color: var(--brand);
  font-weight: 600;
  transition: all 0.2s ease;
}


.add-qa-button:hover {
  background: var(--brand-hover);
  border-color: var(--brand-hover);
  color: #ffffff;
}

</style>
