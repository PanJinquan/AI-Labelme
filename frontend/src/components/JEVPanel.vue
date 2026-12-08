<template>
  <div class="qa-panel jev-panel">
    <div class="panel-actions jev-state-header">
      <span class="jev-section-title">上下文(state)</span>
      <div class="jev-state-header-actions">
        <el-dropdown v-if="showImport" trigger="click" @command="applyTemplate" @visible-change="onTemplateDropdownVisible">
          <el-button class="add-qa-button jev-import-button"><el-icon><Upload/></el-icon></el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-if="templateLoading" disabled>加载中...</el-dropdown-item>
              <el-dropdown-item v-else-if="jevTemplates.length === 0" disabled>暂无模板</el-dropdown-item>
              <el-dropdown-item
                  v-for="tpl in jevTemplates"
                  :key="tpl.id"
                  :command="tpl.id"
              >
                {{ tpl.name }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button class="add-qa-button jev-add-state-button" @click="addStateEntry">+</el-button>
      </div>
    </div>

    <div
        v-for="entry in stateEntries"
        :key="entry.id"
        class="jev-state-item"
    >
      <el-input
          v-model="entry.key"
          class="jev-state-key"
          placeholder="键"
          @input="emitJev"
          @blur="commitStateKey(entry)"
          @keydown.enter="commitStateKey(entry)"
      />
      <el-input
          v-model="entry.value"
          class="jev-state-value"
          type="textarea"
          :autosize="{ minRows: 1, maxRows: 4 }"
          :placeholder="entry.key.trim() === 'task' ? stateTaskPlaceholder : '上下文内容'"
          @input="emitJev"
      />
      <el-button
          class="del-qa-button"
          :title="stateEntries.length <= 1 ? '清空全部JEV数据' : '删除该上下文'"
          @click="removeStateEntry(entry)"
      >
        <el-icon>
          <Delete/>
        </el-icon>
      </el-button>
    </div>

    <div
        v-for="(q, index) in localJev.questions"
        :key="index"
        class="qa-item"
    >
      <div class="qa-item-header" @click="toggleQa(index)">
        <div class="qa-item-header__left">
          <span class="qa-item-badge">{{ index + 1 }}</span>
          <span class="jev-type-tag">{{ getTypeLabel(q.type) }}</span>
          <span class="qa-item-summary" :title="q.instructions || ''">
            {{ q.instructions || '未填写任务指令' }}
          </span>
          <span
              v-if="getTopTargetLabel(q)"
              class="qa-item-target"
              :title="getTopTargetLabel(q)"
          >
            {{ getTopTargetLabel(q) }}
          </span>
        </div>
        <div class="qa-item-header__right">
          <el-icon
              class="qa-item-toggle"
              :class="{ 'is-expanded': isQaExpanded(index) }"
          >
            <ArrowRight/>
          </el-icon>
          <el-button class="del-qa-button" @click.stop="removeQuestion(index)">
            <el-icon>
              <Delete/>
            </el-icon>
          </el-button>
        </div>
      </div>

      <div v-show="isQaExpanded(index)" class="qa-item-body">
        <el-form label-position="top" size="small">
          <el-form-item label="任务类型(type)">
            <el-select
                class="qa-field"
                popper-class="jev-type-popper"
                :model-value="q.type"
                @change="changeQuestionType(index, $event)"
            >
              <el-option
                  v-for="item in QUESTION_TYPE_OPTIONS"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
              >
                <div class="jev-type-option">
                  <span class="jev-type-option__label">{{ item.label }}</span>
                  <span class="jev-type-option__desc">{{ item.describe }}</span>
                </div>
              </el-option>
            </el-select>
          </el-form-item>

          <el-form-item label="任务指令(instructions)">
            <el-input
                class="qa-field"
                v-model="q.instructions"
                type="textarea"
                :autosize="{ minRows: 2, maxRows: 6 }"
                :placeholder="instructionPlaceholder"
                @input="emitJev"
            />
          </el-form-item>

          <template v-if="q.type === 'noul'">
            <el-form-item>
              <template #label>
                <div class="qa-form-row">
                  <span class="qa-form-title">是非标准(criteria) | 目的结果(target) | &nbsp;</span>
                  <span class="jev-sum" :class="{ 'is-warning': !isSumValid(q) }">
                    概率和{{ sumOf(q) }}
                  </span>
                </div>
              </template>
              <div class="jev-option-row">
                <el-radio
                    class="jev-correct-radio"
                    :model-value="getNoulValue(q)"
                    value="yes"
                    @change="setNoulValue(q, 'yes')"
                >
                  <span class="jev-radio-label"></span>
                </el-radio>
                <span class="jev-criteria-key" @click="setNoulValue(q, 'yes')">true</span>
                <el-input
                    class="jev-option-desc"
                    v-model="q.criteria.true"
                    placeholder="判定为“是”的标准说明"
                    @input="emitJev"
                />
                <el-input-number
                    class="jev-prob"
                    :model-value="toProbability(q.target.yes)"
                    :min="0"
                    :max="1"
                    :step="0.1"
                    :precision="2"
                    size="small"
                    controls-position="right"
                    @change="setTargetValue(q, 'yes', $event)"
                />
              </div>
              <div class="jev-option-row">
                <el-radio
                    class="jev-correct-radio"
                    :model-value="getNoulValue(q)"
                    value="no"
                    @change="setNoulValue(q, 'no')"
                >
                  <span class="jev-radio-label"></span>
                </el-radio>
                <span class="jev-criteria-key" @click="setNoulValue(q, 'no')">false</span>
                <el-input
                    class="jev-option-desc"
                    v-model="q.criteria.false"
                    placeholder="判定为“否”的标准说明"
                    @input="emitJev"
                />
                <el-input-number
                    class="jev-prob"
                    :model-value="toProbability(q.target.no)"
                    :min="0"
                    :max="1"
                    :step="0.1"
                    :precision="2"
                    size="small"
                    controls-position="right"
                    @change="setTargetValue(q, 'no', $event)"
                />
              </div>
            </el-form-item>
          </template>

          <template v-else-if="q.type === 'choice'">
            <el-form-item>
              <template #label>
                <div class="qa-form-row">
                  <span class="qa-form-title">选项标准(criteria) | 目的结果(target) | &nbsp;</span>
                  <span class="jev-sum" :class="{ 'is-warning': !isSumValid(q) }">
                    概率和{{ sumOf(q) }}
                  </span>
                </div>
              </template>
              <div
                  v-for="option in q.options"
                  :key="option.id"
                  class="jev-option-row"
              >
                <el-radio
                    class="jev-correct-radio"
                    :model-value="getChoiceSelected(q)"
                    :value="option.id"
                    @change="setChoiceTarget(q, option.id)"
                >
                  <span class="jev-radio-label"></span>
                </el-radio>
                <el-input
                    v-model="option.key"
                    class="jev-option-key"
                    placeholder="选项"
                    @input="emitJev"
                    @click="setChoiceTarget(q, option.id)"
                    @blur="commitChoiceOption(q, option)"
                    @keydown.enter="commitChoiceOption(q, option)"
                />
                <el-input
                    v-model="option.desc"
                    class="jev-option-desc"
                    placeholder="选项说明"
                    @input="emitJev"
                />
                <el-input-number
                    class="jev-prob"
                    :model-value="toProbability(option.prob)"
                    :min="0"
                    :max="1"
                    :step="0.1"
                    :precision="2"
                    size="small"
                    controls-position="right"
                    @change="setOptionProb(q, option, $event)"
                />
                <el-button class="del-qa-button" @click="removeChoiceOption(q, option)">
                  <el-icon>
                    <Delete/>
                  </el-icon>
                </el-button>
              </div>
              <el-button class="add-qa-button jev-row-add-button" @click="addChoiceOption(q)">
                + 选项
              </el-button>
            </el-form-item>
          </template>

          <template v-else>
            <el-form-item>
              <template #label>
                <div class="qa-form-row">
                  <span class="qa-form-title">等级标准(criteria) | 目的结果(target) | &nbsp;</span>
                  <span class="jev-sum" :class="{ 'is-warning': !isSumValid(q) }">
                    概率和{{ sumOf(q) }}
                  </span>
                </div>
              </template>
              <div
                  v-for="(desc, level) in q.criteria"
                  :key="level"
                  class="jev-option-row"
              >
                <el-radio
                    class="jev-correct-radio"
                    :model-value="getScoreSelected(q)"
                    :value="String(level)"
                    @change="setScoreTarget(q, level)"
                >
                  <span class="jev-radio-label"></span>
                </el-radio>
                <span class="jev-score-index" @click="setScoreTarget(q, level)">{{ level }}</span>
                <el-input
                    class="jev-option-desc"
                    v-model="q.criteria[level]"
                    placeholder="等级说明"
                    @input="emitJev"
                />
                <el-input-number
                    class="jev-prob"
                    :model-value="toProbability(q.target[String(level)])"
                    :min="0"
                    :max="1"
                    :step="0.05"
                    :precision="3"
                    size="small"
                    controls-position="right"
                    @change="setTargetValue(q, String(level), $event)"
                />
                <el-button class="del-qa-button" @click="removeScoreLevel(q, level)">
                  <el-icon>
                    <Delete/>
                  </el-icon>
                </el-button>
              </div>
              <el-button class="add-qa-button jev-row-add-button" @click="addScoreLevel(q)">
                + 等级
              </el-button>
            </el-form-item>
          </template>
        </el-form>
      </div>
    </div>

    <el-button class="add-qa-button jev-add-question-button" @click="addQuestion">
      +
    </el-button>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {Delete, Upload, Download, ArrowRight} from '@element-plus/icons-vue'
import { getAnnotationSettings } from '../api/annotation.js'

const QUESTION_TYPE_OPTIONS = [
  { value: 'noul', label: '是非题(noul)', describe:'判断是/否问题' },
  { value: 'choice', label: '单选题(choice)', describe:'从若干选项中选出一个' },
  { value: 'score', label: '打分题(score)', describe:'从一组有顺的等级中给出评分' }
]

const QUESTION_TYPE_LABELS = QUESTION_TYPE_OPTIONS.reduce((map, item) => {
  map[item.value] = item.label
  return map
}, {})

const props = defineProps({
  fileName: { type: String, default: '' },
  jev: { type: Object, default: () => ({}) },
  isVideoTask: { type: Boolean, default: false },
  showImport: { type: Boolean, default: true }
})

const emit = defineEmits(['update:jev'])

const expandedIndexes = ref([])
const jevTemplates = ref([])
const templateLoading = ref(false)

// 内部编辑模型：state 与 choice 选项都用「数组 + 稳定 id」保存。
// 输入框统一用 v-model 双向绑定，失焦/回车只做清洗，规避 Element Plus
// 受控重置导致的“有时能改、有时不能改”；对外仍用 buildJev() 输出规范结构。
let entrySeed = 0
function nextEntryId() {
  entrySeed += 1
  return `jev_entry_${entrySeed}`
}

const localJev = ref(toInternalJev(props.jev))
const stateEntries = computed(() => localJev.value.stateEntries)
const stateTaskPlaceholder = computed(() => (
  props.isVideoTask
    ? '描述本次视频 JEV 分析的总体目标'
    : '描述本次图片 JEV 分析的总体目标'
))
const instructionPlaceholder = computed(() => (
  props.isVideoTask
    ? '请输入针对视频或目标的任务/指令'
    : '请输入针对图片或目标的任务/指令'
))

watch(
    () => props.jev,
    (val) => {
      // emit 出去的就是 buildJev()，自身回写时两者相等，不会在输入过程中重置本地模型
      const incoming = normalizeJev(val)
      if (JSON.stringify(incoming) === JSON.stringify(buildJev())) return
      localJev.value = toInternalJev(val)
    },
    { deep: true }
)

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function toText(value) {
  return value === undefined || value === null ? '' : String(value)
}

function toProbability(value) {
  const num = Number(value)
  if (!Number.isFinite(num)) return 0
  return Math.min(1, Math.max(0, num))
}

function createDefaultQuestion(type = 'noul') {
  if (type === 'choice') {
    return {
      type: 'choice',
      instructions: '',
      options: [
        { id: nextEntryId(), key: '选项1', lastValidKey: '选项1', desc: '', prob: 1 },
        { id: nextEntryId(), key: '选项2', lastValidKey: '选项2', desc: '', prob: 0 }
      ]
    }
  }
  if (type === 'score') {
    return {
      type: 'score',
      instructions: '',
      criteria: ['0级：', '1级：'],
      target: { '0': 1, '1': 0 }
    }
  }
  return {
    type: 'noul',
    instructions: '',
    criteria: { true: '', false: '' },
    target: { yes: 1, no: 0 }
  }
}

function normalizeQuestion(raw) {
  const source = raw && typeof raw === 'object' ? clone(raw) : {}
  const type = QUESTION_TYPE_LABELS[source.type] ? source.type : 'noul'
  const instructions = toText(source.instructions)

  if (type === 'noul') {
    const criteria = source.criteria && typeof source.criteria === 'object' && !Array.isArray(source.criteria)
      ? source.criteria
      : {}
    const target = source.target && typeof source.target === 'object' && !Array.isArray(source.target)
      ? source.target
      : {}
    return {
      type,
      instructions,
      criteria: {
        true: toText(criteria.true),
        false: toText(criteria.false)
      },
      target: {
        yes: toProbability(target.yes === undefined ? 1 : target.yes),
        no: toProbability(target.no === undefined ? 0 : target.no)
      }
    }
  }

  if (type === 'choice') {
    let criteria = source.criteria
    if (Array.isArray(criteria)) {
      const converted = {}
      criteria.forEach((item, index) => {
        converted[toText(item) || `选项${index + 1}`] = ''
      })
      criteria = converted
    }
    if (!criteria || typeof criteria !== 'object' || Array.isArray(criteria)) {
      criteria = {}
    }
    if (Object.keys(criteria).length === 0) {
      criteria = { '选项1': '', '选项2': '' }
    }
    const target = source.target && typeof source.target === 'object' && !Array.isArray(source.target)
      ? source.target
      : {}
    const nextTarget = {}
    Object.keys(criteria).forEach((key, index) => {
      criteria[key] = toText(criteria[key])
      nextTarget[key] = toProbability(target[key] === undefined ? (index === 0 ? 1 : 0) : target[key])
    })
    return { type, instructions, criteria, target: nextTarget }
  }

  let criteria = source.criteria
  if (!Array.isArray(criteria)) {
    criteria = criteria && typeof criteria === 'object' ? Object.values(criteria) : []
  }
  criteria = criteria.map(item => toText(item))
  if (criteria.length === 0) {
    criteria = ['0级：', '1级：']
  }
  const target = source.target && typeof source.target === 'object' && !Array.isArray(source.target)
    ? source.target
    : {}
  const nextTarget = {}
  criteria.forEach((_, index) => {
    const key = String(index)
    nextTarget[key] = toProbability(target[key] === undefined ? (index === 0 ? 1 : 0) : target[key])
  })
  return { type, instructions, criteria, target: nextTarget }
}

function normalizeJev(raw) {
  const source = raw && typeof raw === 'object' && !Array.isArray(raw) ? clone(raw) : {}
  const rawState = source.state && typeof source.state === 'object' && !Array.isArray(source.state)
    ? source.state
    : {}
  const state = {}
  Object.keys(rawState).forEach(key => {
    state[key] = toText(rawState[key])
  })
  if (Object.keys(state).length === 0) {
    state.task = ''
  }
  const question = Array.isArray(source.question) ? source.question.map(normalizeQuestion) : []
  return { state, question }
}

function toInternalQuestion(raw) {
  const question = normalizeQuestion(raw)
  if (question.type !== 'choice') return question
  return {
    type: 'choice',
    instructions: question.instructions,
    options: Object.keys(question.criteria).map((key, index) => ({
      id: nextEntryId(),
      key,
      lastValidKey: key,
      desc: toText(question.criteria[key]),
      prob: toProbability(question.target[key] === undefined ? (index === 0 ? 1 : 0) : question.target[key])
    }))
  }
}

function toInternalJev(raw) {
  const normalized = normalizeJev(raw)
  return {
    stateEntries: Object.keys(normalized.state).map(key => ({
      id: nextEntryId(),
      key,
      lastValidKey: key,
      value: toText(normalized.state[key])
    })),
    questions: normalized.question.map(toInternalQuestion)
  }
}

// ============================================================
// 内部模型 -> 规范结构
// ============================================================
function toUniqueKey(rawKey, usedKeys, fallbackKey) {
  const base = toText(rawKey).trim() || fallbackKey
  let key = base
  let suffix = 2
  while (usedKeys.has(key)) {
    key = `${base}${suffix}`
    suffix += 1
  }
  usedKeys.add(key)
  return key
}

function buildState() {
  const usedKeys = new Set()
  const state = {}
  localJev.value.stateEntries.forEach((entry, index) => {
    const key = toUniqueKey(entry.key, usedKeys, index === 0 ? 'task' : 'context')
    state[key] = toText(entry.value)
  })
  return state
}

function buildQuestion(question) {
  if (question.type === 'choice') {
    const usedKeys = new Set()
    const criteria = {}
    const target = {}
    question.options.forEach((option, index) => {
      const key = toUniqueKey(option.key, usedKeys, `选项${index + 1}`)
      criteria[key] = toText(option.desc)
      target[key] = toProbability(option.prob)
    })
    return { type: 'choice', instructions: toText(question.instructions), criteria, target }
  }
  if (question.type === 'score') {
    const criteria = (Array.isArray(question.criteria) ? question.criteria : []).map(item => toText(item))
    const target = {}
    criteria.forEach((_, index) => {
      target[String(index)] = toProbability(question.target[String(index)])
    })
    return { type: 'score', instructions: toText(question.instructions), criteria, target }
  }
  return {
    type: 'noul',
    instructions: toText(question.instructions),
    criteria: {
      true: toText(question.criteria?.true),
      false: toText(question.criteria?.false)
    },
    target: {
      yes: toProbability(question.target?.yes),
      no: toProbability(question.target?.no)
    }
  }
}

function buildJev() {
  return {
    state: buildState(),
    question: localJev.value.questions.map(buildQuestion)
  }
}

function emitJev() {
  emit('update:jev', buildJev())
}

// ============================================================
// 模板导入
// ============================================================
async function loadJevTemplates() {
  templateLoading.value = true
  try {
    const res = await getAnnotationSettings()
    const list = res?.data?.jev_templates
    jevTemplates.value = Array.isArray(list)
      ? list.filter(tpl => tpl && typeof tpl === 'object' && tpl.id)
      : []
  } catch {
    jevTemplates.value = []
  } finally {
    templateLoading.value = false
  }
}

function onTemplateDropdownVisible(visible) {
  if (visible) loadJevTemplates()
}

async function applyTemplate(templateId) {
  const tpl = jevTemplates.value.find(item => item.id === templateId)
  if (!tpl) return
  const current = buildJev()
  const hasContent = current.question.length > 0
    || Object.values(current.state).some(value => toText(value).trim())
  if (hasContent) {
    try {
      await ElMessageBox.confirm('导入模板将覆盖当前 JEV 内容，确定继续吗？', '导入模板', { type: 'warning' })
    } catch {
      return
    }
  }
  localJev.value = toInternalJev(tpl.jev)
  expandedIndexes.value = []
  emitJev()
  ElMessage.success(`已导入模板「${tpl.name}」`)
}

onMounted(() => {
  if (props.showImport) loadJevTemplates()
})

// ============================================================
// state 操作
// ============================================================
function addStateEntry() {
  const usedKeys = new Set(localJev.value.stateEntries.map(entry => toText(entry.key).trim()))
  let index = 1
  let key = 'context'
  while (usedKeys.has(key)) {
    index += 1
    key = `context${index}`
  }
  localJev.value.stateEntries.push({ id: nextEntryId(), key, lastValidKey: key, value: '' })
  emitJev()
}

function commitStateKey(entry) {
  const key = toText(entry.key).trim()
  const conflict = localJev.value.stateEntries.some(other => (
    other !== entry && toText(other.key).trim() === key
  ))
  if (key && !conflict) {
    entry.key = key
    entry.lastValidKey = key
    emitJev()
    return
  }
  ElMessage.warning(key ? '键名已存在，已恢复上一次的名称' : '键名不能为空，已恢复上一次的名称')
  entry.key = entry.lastValidKey
  emitJev()
}

async function removeStateEntry(entry) {
  // 仅剩最后一项时，删除相当于清空整个 JEV（state 与所有任务）
  if (localJev.value.stateEntries.length <= 1) {
    try {
      await ElMessageBox.confirm('确定清空当前标注项的JEV数据吗？', '提示', { type: 'warning' })
    } catch {
      return
    }
    localJev.value = {
      stateEntries: [{ id: nextEntryId(), key: 'task', lastValidKey: 'task', value: '' }],
      questions: []
    }
    expandedIndexes.value = []
    emitJev()
    return
  }
  try {
    await ElMessageBox.confirm('确定删除该上下文项吗？', '提示', {type: 'warning'})
  } catch {
    return
  }
  localJev.value.stateEntries = localJev.value.stateEntries.filter(item => item !== entry)
  emitJev()
}

// ============================================================
// question 操作
// ============================================================
function getTypeLabel(type) {
  return QUESTION_TYPE_LABELS[type] || type || 'noul'
}

// 折叠头部展示 target 中概率最高的结果内容
function getTopTargetLabel(question) {
  if (!question) return ''
  if (question.type === 'choice') {
    let top = null
    let maxValue = -1
    question.options.forEach(option => {
      const value = toProbability(option.prob)
      if (value > maxValue) {
        maxValue = value
        top = option
      }
    })
    return top && maxValue > 0 ? toText(top.key) : ''
  }
  if (question.type === 'score') {
    let topLevel = -1
    let maxValue = -1
    question.criteria.forEach((_, level) => {
      const value = toProbability(question.target[String(level)])
      if (value > maxValue) {
        maxValue = value
        topLevel = level
      }
    })
    if (topLevel < 0 || maxValue <= 0) return ''
    return toText(question.criteria[topLevel]) || `${topLevel}级`
  }
  const yes = toProbability(question.target?.yes)
  const no = toProbability(question.target?.no)
  if (Math.max(yes, no) <= 0) return ''
  return yes >= no ? 'true' : 'false'
}

function addQuestion() {
  const nextQuestions = [...localJev.value.questions, createDefaultQuestion('noul')]
  localJev.value.questions = nextQuestions
  emitJev()
  expandedIndexes.value = [...expandedIndexes.value, nextQuestions.length - 1]
}

async function removeQuestion(index) {
  try {
    await ElMessageBox.confirm('确定删除该任务吗？', '提示', {type: 'warning'})
  } catch {
    return
  }
  localJev.value.questions = localJev.value.questions.filter((_, i) => i !== index)
  expandedIndexes.value = expandedIndexes.value
    .filter(item => item !== index)
    .map(item => (item > index ? item - 1 : item))
  emitJev()
}

function changeQuestionType(index, type) {
  const current = localJev.value.questions[index]
  if (!current || current.type === type) return
  const next = createDefaultQuestion(type)
  next.instructions = current.instructions || ''
  localJev.value.questions[index] = next
  emitJev()
}

function isQaExpanded(index) {
  return expandedIndexes.value.includes(index)
}

function toggleQa(index) {
  if (isQaExpanded(index)) {
    expandedIndexes.value = expandedIndexes.value.filter(item => item !== index)
    return
  }
  expandedIndexes.value = [...expandedIndexes.value, index]
}

// ============================================================
// criteria / target 操作
// ============================================================
function sumOf(question) {
  const values = question.type === 'choice'
    ? question.options.map(option => toProbability(option.prob))
    : Object.values(question.target || {}).map(value => toProbability(value))
  return values.reduce((sum, value) => sum + value, 0).toFixed(3)
}

function isSumValid(question) {
  return Math.abs(Number(sumOf(question)) - 1) <= 0.001
}

function setTargetValue(question, key, value) {
  question.target[key] = toProbability(value)
  emitJev()
}

function getNoulValue(question) {
  return toProbability(question.target?.yes) >= toProbability(question.target?.no) ? 'yes' : 'no'
}

function setNoulValue(question, value) {
  question.target = {
    yes: value === 'yes' ? 1 : 0,
    no: value === 'no' ? 1 : 0
  }
  emitJev()
}

function getChoiceSelected(question) {
  let selected = ''
  let maxValue = 0
  question.options.forEach(option => {
    const value = toProbability(option.prob)
    if (value > maxValue) {
      maxValue = value
      selected = option.id
    }
  })
  return selected
}

function setChoiceTarget(question, optionId) {
  question.options.forEach(option => {
    option.prob = option.id === optionId ? 1 : 0
  })
  emitJev()
}

function setOptionProb(question, option, value) {
  option.prob = toProbability(value)
  emitJev()
}

function addChoiceOption(question) {
  const usedKeys = new Set(question.options.map(option => toText(option.key).trim()))
  let index = question.options.length + 1
  let key = `选项${index}`
  while (usedKeys.has(key)) {
    index += 1
    key = `选项${index}`
  }
  question.options.push({ id: nextEntryId(), key, lastValidKey: key, desc: '', prob: 0 })
  emitJev()
}

function commitChoiceOption(question, option) {
  const key = toText(option.key).trim()
  const conflict = question.options.some(other => (
    other !== option && toText(other.key).trim() === key
  ))
  if (key && !conflict) {
    option.key = key
    option.lastValidKey = key
    emitJev()
    return
  }
  ElMessage.warning(key ? '选项名已存在，已恢复上一次的名称' : '选项名不能为空，已恢复上一次的名称')
  option.key = option.lastValidKey
  emitJev()
}

async function removeChoiceOption(question, option) {
  try {
    await ElMessageBox.confirm('确定删除该选项吗？', '提示', {type: 'warning'})
  } catch {
    return
  }
  question.options = question.options.filter(item => item.id !== option.id)
  if (question.options.length === 0) {
    question.options = createDefaultQuestion('choice').options
  }
  emitJev()
}

function getScoreSelected(question) {
  let selected = ''
  let maxValue = -1
  question.criteria.forEach((_, level) => {
    const value = toProbability(question.target[String(level)])
    if (value > maxValue) {
      maxValue = value
      selected = String(level)
    }
  })
  return selected
}

function setScoreTarget(question, level) {
  question.criteria.forEach((_, index) => {
    question.target[String(index)] = index === level ? 1 : 0
  })
  emitJev()
}

function addScoreLevel(question) {
  question.criteria.push(`${question.criteria.length}级：`)
  question.target[String(question.criteria.length - 1)] = 0
  emitJev()
}

async function removeScoreLevel(question, level) {
  try {
    await ElMessageBox.confirm('确定删除该等级吗？', '提示', {type: 'warning'})
  } catch {
    return
  }
  const previousTarget = question.target
  question.criteria.splice(level, 1)
  if (question.criteria.length === 0) {
    question.criteria = ['0级：', '1级：']
  }
  const nextTarget = {}
  question.criteria.forEach((_, index) => {
    const previousIndex = index >= level ? index + 1 : index
    nextTarget[String(index)] = toProbability(previousTarget[String(previousIndex)])
  })
  question.target = nextTarget
  emitJev()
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

.jev-panel {
  overflow-y: auto;
}

.panel-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}

.jev-state-header {
  justify-content: space-between;
}

.jev-section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.add-qa-button.jev-add-state-button {
  width: 24px;
  height: 24px;
  padding: 0;
  border-radius: 50%;
  font-size: 14px;
  line-height: 1;
}

.jev-state-header-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.add-qa-button.jev-import-button {
  width: 24px;
  height: 24px;
  padding: 0;
  border-radius: 50%;
  font-size: 14px;
  line-height: 1;
}

.jev-state-item {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr) 26px;
  align-items: center;
  gap: 4px;
  margin-bottom: 4px;
}

.jev-state-key {
  font-size: 12px;
}

.jev-state-key :deep(.el-input__inner) {
  color: var(--brand);
  text-align: center;
  font-weight: 600;
}

.jev-state-value {
  font-size: 12px;
}

/* 与左侧单行输入框保持一致的默认/最小高度（32px） */
.jev-state-value :deep(.el-textarea__inner) {
  min-height: 32px !important;
  padding-top: 6px;
  padding-bottom: 6px;
  line-height: 20px;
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
  padding: 0px;
  margin-bottom: 4px;
}

.qa-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 2px;
  border-radius: 5px;
  background: #eef7f1;
  cursor: pointer;
  transition: all 0.2s ease;
}

.qa-item-header:hover {
  background: var(--brand-hover);
  color: #ffffff;
  font-weight: 600;
}

.qa-item-header__left,
.qa-item-header__right {
  align-items: center;
  min-width: 0;
}

/* 左侧按表格列对齐：序号 | 类型 | 指令摘要 | 结果 */
.qa-item-header__left {
  display: grid;
  grid-template-columns: 12px 80px minmax(0, 1fr) 96px;
  gap: 0 6px;
  flex: 1 1 auto;
}

.qa-item-header__right {
  display: flex;
  gap: 0 1px;
  flex: 0 0 auto;
}

.qa-item-badge {
  display: inline-grid;
  place-items: center;
  height: 18px;
  width: 18px;
  border-radius: 50%;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  color: var(--brand);
  font-size: 12px;
  line-height: 1;
  flex: 0 0 auto;
}

.qa-item-header:hover .qa-item-badge {
  border-color: rgba(255, 255, 255, 0.65);
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

.jev-type-tag {
  justify-self: start;
  max-width: 100%;
  padding: 0 1px;
  border-radius: 4px;
  background: #eef7f1;
  color: var(--brand);
  font-size: 11px;
  line-height: 18px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-item-header:hover .jev-type-tag {
  background: rgba(255, 255, 255, 0.2);
  color: #ffffff;
}

.qa-item-summary {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  line-height: 1;
  color: var(--text-primary);
}

.qa-item-header:hover .qa-item-summary {
  color: #ffffff;
}

.qa-item-target {
  justify-self: start;
  max-width: 100%;
  padding: 0 1px;
  border-radius: 4px;
  background: #eef2f7;
  font-size: 12px;
  line-height: 18px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #397af3;
  font-weight: 600;
}

.qa-item-header:hover .qa-item-target {
  background: rgba(255, 255, 255, 0.2);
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
  padding: 0px 4px;
}

.qa-item-body :deep(.el-form-item) {
  margin: 2px 0px;
}

.qa-item-body :deep(.el-form-item__label) {
  margin: 2px 0px;
  line-height: 1.4;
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

.jev-criteria-key {
  display: inline-grid;
  place-items: center;
  height: 22px;
  border-radius: 4px;
  background: #eef7f1;
  color: var(--brand);
  font-size: 12px;
  cursor: pointer;
}

.jev-option-row {
  display: grid;
  grid-template-columns: 15px minmax(0, 1fr) minmax(0, 2fr) 70px 26px;
  align-items: center;
  gap: 2px;
  width: 100%;
  margin-bottom: 1px;
}

.jev-correct-radio {
  margin-right: 0;
}

.jev-correct-radio :deep(.el-radio__label) {
  display: none;
}

.jev-correct-radio :deep(.el-radio__input) {
  margin-right: 0;
}

.jev-radio-label {
  display: none;
}

.jev-option-key {
  display: inline-grid;
  align-items: center;
  height: 22px;
  width: 100%;
  border-radius: 4px;
  background: #eef7f1;
  color: var(--brand);
  font-size: 12px;
  cursor: pointer;
}
.jev-option-key :deep(.el-input__inner) {
  color: var(--brand);
  text-align: center;
}
.jev-option-desc {
  font-size: 12px;
}

.jev-score-index {
  display: inline-grid;
  place-items: center;
  height: 22px;
  border-radius: 4px;
  background: #eef7f1;
  color: var(--brand);
  font-size: 12px;
  cursor: pointer;
}

.jev-prob {
  width: 100%;
}

.jev-prob :deep(.el-input__inner) {
  font-size: 12px;
  padding-left: 0px;
  padding-right: 0px;
}

.jev-sum {
  font-size: 12px;
  color: var(--text-secondary);
}

.jev-sum.is-warning {
  color: #d48806;
}

.jev-row-add-button {
  height: 24px;
  padding: 0 8px;
  font-size: 12px;
}

.jev-add-question-button {
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  color: var(--brand);
  font-weight: 600;
  transition: all 0.2s ease;
}

.del-qa-button {
  width: 26px;
  height: 26px;
  padding: 0;
  border-radius: 13px;
  border: 0 solid var(--panel-border);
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

.del-qa-button.is-disabled,
.del-qa-button.is-disabled:hover {
  background: #ffffff;
  color: #c0c4cc;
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

<!-- 下拉选项被 teleport 到 body，需用非 scoped 样式渲染问题类型说明 -->
<style>
.jev-type-popper .el-select-dropdown__item {
  height: auto;
  line-height: 1.4;
  padding-top: 6px;
  padding-bottom: 6px;
}

.jev-type-option {
  display: flex;
  align-items: baseline;
  gap: 8px;
  white-space: nowrap;
}

.jev-type-option__label {
  flex-shrink: 0;
  font-size: 13px;
  color: #1f3a2d;
}

.jev-type-option__desc {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: #5b6f64;
}

.jev-type-popper .el-select-dropdown__item.is-selected .jev-type-option__label {
  color: #218a4a;
  font-weight: 600;
}
</style>
