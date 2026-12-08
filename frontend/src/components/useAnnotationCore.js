import { ref, computed, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getTaskItems,
  getAnnotation,
  saveAnnotation as apiSaveAnnotation,
  deleteAnnotation as apiDeleteAnnotation,
  deleteTaskItem as apiDeleteTaskItem,
  getAnnotationSettings
} from '../api/annotation.js'
import { getTask } from '../api/task.js'

// ============================================================
// Utility helpers (pure functions, no reactivity needed)
// ============================================================
export function generateCategoryId() {
  return 'cat_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
}

export function generateRegionId() {
  return 'region_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
}

export function createDefaultJev() {
  return { state: { task: '' }, question: [] }
}

export function normalizeJev(jev) {
  if (!jev || typeof jev !== 'object' || Array.isArray(jev)) {
    return createDefaultJev()
  }
  const state = jev.state && typeof jev.state === 'object' && !Array.isArray(jev.state)
    ? { ...jev.state }
    : {}
  if (Object.keys(state).length === 0) {
    state.task = ''
  }
  const question = Array.isArray(jev.question) ? jev.question : []
  return { ...jev, state, question }
}

export function hasJevContent(jev) {
  if (!jev || typeof jev !== 'object' || Array.isArray(jev)) return false
  const state = jev.state && typeof jev.state === 'object' && !Array.isArray(jev.state) ? jev.state : {}
  const hasStateContent = Object.keys(state).some(key => String(state[key] === undefined || state[key] === null ? '' : state[key]).trim() !== '')
  const questions = Array.isArray(jev.question) ? jev.question : []
  return hasStateContent || questions.length > 0
}

export function clampPointToImage(p, imageWidth, imageHeight) {
  const w = imageWidth
  const h = imageHeight
  if (!w || !h) return { ...p }
  return {
    x: Math.max(0, Math.min(p.x, w)),
    y: Math.max(0, Math.min(p.y, h))
  }
}

// ============================================================
// useAnnotationCore - shared core state and data operations
// ============================================================
export function useAnnotationCore() {
  const route = useRoute()
  const router = useRouter()
  const taskId = computed(() => route.params.taskId)
  const itemId = computed(() => route.params.itemId)

  // -- Core Data State --
  const items = ref([])
  const currentIndex = ref(0)
  const currentItem = computed(() => items.value[currentIndex.value] || null)
  const isVideoItem = computed(() => currentItem.value?.file_type === 'video')

  const annotationData = ref({
    file_name: '',
    messages: [],
    jev: createDefaultJev(),
    annotations: [],
    imageWidth: 0,
    imageHeight: 0
  })
  const regions = ref([])
  const currentMessages = ref([{ role: 'system', content: '' }])
  const currentJev = ref(createDefaultJev())
  const isNavigating = ref(false)

  // -- Settings State --
  const systemPromptOptions = ref([])
  const questionOptions = ref([])
  const videoStep = ref(5)
  const playbackSpeed = ref(1)
  const videoFps = ref(2)
  const samEpsilon = ref(0.001)

  // -- Canvas / Viewport State --
  const currentTool = ref('rectangle')
  const scale = ref(1)
  const offsetX = ref(0)
  const offsetY = ref(0)
  const selectedRegionIndex = ref(-1)
  const multiSelectedIndices = ref(new Set())
  const regionClipboard = ref(null)
  const interactionMode = ref('draw')
  const leftPanelCollapsed = ref(false)
  const rightPanelCollapsed = ref(false)
  const footerCollapsed = ref(false)
  const saving = ref(false)

  const gridColumnsStyle = computed(() => ({
    gridTemplateColumns: `${leftPanelCollapsed.value ? '20px' : '180px'} minmax(0, 1fr) ${rightPanelCollapsed.value ? '20px' : '350px'}`
  }))

  // -- Template Refs --
  const qaPanelRef = ref(null)
  const canvasRef = ref(null)
  const videoDetPlayerRef = ref(null)

  // ============================================================
  // Message Sync Helpers
  // ============================================================
  function ensureRegionMessages(region) {
    if (!region.messages || !Array.isArray(region.messages) || region.messages.length === 0) {
      region.messages = [{ role: 'system', content: '' }]
    }
    return region.messages
  }

  function ensureImageMessages() {
    if (!annotationData.value.messages || !Array.isArray(annotationData.value.messages) || annotationData.value.messages.length === 0) {
      annotationData.value.messages = [{ role: 'system', content: '' }]
    }
    return annotationData.value.messages
  }

  function ensureImageJev() {
    annotationData.value.jev = normalizeJev(annotationData.value.jev)
    return annotationData.value.jev
  }

  function syncAnnotationsFromRegions() {
    annotationData.value.annotations = regions.value.map(region => ({
      type: region.type,
      category: region.category,
      color: region.color,
      visible: region.visible !== false,
      points: region.points || [],
      messages: region.messages || [{ role: 'system', content: '' }],
      jev: region.jev
    }))
  }

  // ============================================================
  // Settings & Data Loading
  // ============================================================
  async function loadSettings() {
    try {
      const res = await getAnnotationSettings()
      const data = res.data || {}
      systemPromptOptions.value = data.system_prompts || []
      questionOptions.value = data.faqs || []
      videoStep.value = data.video_step || 5
      playbackSpeed.value = data.playback_speed || 1
      videoFps.value = data.video_fps || 2
      samEpsilon.value = data.sam_epsilon !== undefined ? data.sam_epsilon : 0.001
      return data.category_templates || []
    } catch {
      return []
    }
  }

  async function loadItems() {
    try {
      const res = await getTaskItems(taskId.value, { pageSize: 99999 })
      const data = res.data || res
      items.value = data.items || data || []
      if (itemId.value) {
        const idx = items.value.findIndex((i) => String(i.id) === String(itemId.value))
        if (idx >= 0) currentIndex.value = idx
      }
      return true
    } catch (err) {
      ElMessage.error('加载任务项失败')
      return false
    }
  }

  async function loadAnnotation(opts = {}) {
    const {
      onCategoriesLoaded,
      isVideoItem: videoCheck,
      getRegionByCanvasIndex,
      removeRegionByCanvasIndex,
      onHistoryInit
    } = opts

    if (!currentItem.value) return
    try {
      const res = await getAnnotation(taskId.value, currentItem.value.id)
      const data = res.data || {}

      let videoFrames = []
      let videoFrameMap = {}

      if (videoCheck && videoCheck()) {
        const regionsData = data.regions || {}
        if (!Array.isArray(regionsData)) {
          videoFrameMap = { ...regionsData }
        }
        regions.value = []
        videoFrames = Array.isArray(data.frames)
          ? data.frames.map(frame => Number(frame)).filter(Number.isFinite)
          : []
      } else {
        regions.value = data.regions || []
        videoFrames = Array.isArray(data.frames)
          ? data.frames.map(frame => Number(frame)).filter(Number.isFinite)
          : []
        regions.value.forEach(region => {
          if (region.visible === undefined) region.visible = true
          ensureRegionMessages(region)
        })
      }

      annotationData.value.file_name = currentItem.value?.name || ''
      annotationData.value.messages = data.messages || []
      annotationData.value.jev = normalizeJev(data.jev)
      annotationData.value.imageWidth = data.image_width || 0
      annotationData.value.imageHeight = data.image_height || 0

      ensureImageMessages()
      ensureImageJev()
      currentJev.value = annotationData.value.jev
      syncAnnotationsFromRegions()

      if (onCategoriesLoaded) {
        onCategoriesLoaded(data, videoFrameMap)
      }

      selectedRegionIndex.value = -1
      const historySnapshot = JSON.parse(JSON.stringify(regions.value))
      if (onHistoryInit) {
        onHistoryInit(historySnapshot)
      }

      return { videoFrames, videoFrameMap }
    } catch {
      regions.value = []
      annotationData.value.messages = []
      annotationData.value.jev = createDefaultJev()
      annotationData.value.imageWidth = 0
      annotationData.value.imageHeight = 0
      annotationData.value.file_name = ''
      currentJev.value = createDefaultJev()
      selectedRegionIndex.value = -1
      return { videoFrames: [], videoFrameMap: {} }
    }
  }

  async function saveAnnotation(showMessage = true, nextStatus = 'annotated', opts = {}) {
    const { isVideoItem: videoCheck, frameAnnotationMap, getFrameList } = opts
    if (!currentItem.value) return
    //if (saving.value) return

    saving.value = true
    try {
      if (videoCheck && videoCheck()) {
        const frames = getFrameList ? getFrameList(frameAnnotationMap) : []
        await apiSaveAnnotation(taskId.value, currentItem.value.id, {
          regions: { ...frameAnnotationMap },
          messages: annotationData.value.messages,
          jev: annotationData.value.jev,
          status: nextStatus,
          tool_type: currentTool.value,
          categories: opts.categories || [],
          image_width: annotationData.value.imageWidth,
          image_height: annotationData.value.imageHeight,
          frames: frames
        })
        if (showMessage) ElMessage.success('保存成功')
      } else {
        await apiSaveAnnotation(taskId.value, currentItem.value.id, {
          regions: regions.value,
          messages: annotationData.value.messages,
          jev: annotationData.value.jev,
          status: nextStatus,
          tool_type: currentTool.value,
          categories: opts.categories || [],
          image_width: annotationData.value.imageWidth,
          image_height: annotationData.value.imageHeight,
        })
        if (showMessage) {
          ElMessage.success(nextStatus === 'completed' ? '标记完成' : '保存成功')
        }
      }
    } catch {
      if (showMessage) {
        ElMessage.error(nextStatus === 'completed' ? '操作失败' : '保存失败')
      }
      throw new Error('save-failed')
    } finally {
      saving.value = false
    }
  }

  async function deleteAnnotation(opts = {}) {
    const { onClear } = opts
    if (!currentItem.value) return
    try {
      await ElMessageBox.confirm('确定删除当前标注？', '提示', { type: 'warning' })
      await apiDeleteAnnotation(taskId.value, currentItem.value.id)
      regions.value = []
      annotationData.value.messages = []
      annotationData.value.jev = createDefaultJev()
      annotationData.value.annotations = []
      annotationData.value.imageWidth = 0
      annotationData.value.imageHeight = 0
      annotationData.value.file_name = ''
      currentJev.value = createDefaultJev()
      selectedRegionIndex.value = -1
      if (onClear) onClear()
      ElMessage.success('删除成功')
    } catch {
      // cancel
    }
  }

  async function clearAllRegions(opts = {}) {
    const {
      isVideoItem: videoCheck,
      currentFrameData,
      frameAnnotationMap,
      onClearVideoFrame,
      getAnnotatedFrames
    } = opts

    if (videoCheck && videoCheck()) {
      const cf = currentFrameData?.value?.frame
      const currentFrameRegions = cf !== undefined && cf !== null
        ? (frameAnnotationMap?.value?.[cf] || [])
        : []
      const totalCurrent = (opts.tempRegionsLength || 0) + (Array.isArray(currentFrameRegions) ? currentFrameRegions.length : 0)
      if (totalCurrent === 0) {
        ElMessage.info('当前帧无标注数据')
        return
      }
      try {
        await ElMessageBox.confirm(
          '确定清空当前帧的所有标注？此操作将清除当前帧的临时标注和已保存的标注数据，不影响其他帧。',
          '清空标注列表', { type: 'warning', confirmButtonText: '确定清空', cancelButtonText: '取消' }
        )
        if (opts.clearTempRegions) opts.clearTempRegions()
        if (onClearVideoFrame) onClearVideoFrame(cf, getAnnotatedFrames)
        regions.value = []
        selectedRegionIndex.value = -1
        multiSelectedIndices.value = new Set()
        syncAnnotationsFromRegions()
        ElMessage.success('当前帧标注已清空')
      } catch { /* cancel */ }
      return
    }
    const hasRegionData = regions.value.length > 0
    const hasImageQaData = Array.isArray(annotationData.value.messages) && annotationData.value.messages.some((msg) => (
      msg && ((msg.role && msg.role !== 'system') || String(msg.content || '').trim() !== '')
    ))
    const hasJevData = hasJevContent(annotationData.value.jev)
    if (!hasRegionData && !hasImageQaData && !hasJevData) {
      ElMessage.info('标注和问答数据已为空')
      return
    }
    try {
      await ElMessageBox.confirm(
        '确定清空当前图片的所有标注和整图问答/JEV数据？此操作不会删除标注类别。',
        '清空标注数据', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' }
      )
      regions.value = []
      annotationData.value.messages = []
      annotationData.value.jev = createDefaultJev()
      annotationData.value.annotations = []
      annotationData.value.imageWidth = 0
      annotationData.value.imageHeight = 0
      annotationData.value.file_name = ''
      currentJev.value = createDefaultJev()
      selectedRegionIndex.value = -1
      multiSelectedIndices.value = new Set()
      syncAnnotationsFromRegions()
      ElMessage.success('当前图片标注和整图问答/JEV数据已清空')
    } catch {
      // cancel
    }
  }

  async function deleteCurrentItem(opts = {}) {
    const { isVideoItem: videoCheck, clearAllRegions: clearAll } = opts
    if (!currentItem.value) return

    if (videoCheck && videoCheck()) {
      if (clearAll) await clearAll()
      return
    }
    try {
      await ElMessageBox.confirm(
        '确定删除当前图片及其所有标注数据？\n此操作不可恢复！',
        '警告',
        { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
      )
      const itemIdToDelete = currentItem.value.id
      await apiDeleteTaskItem(taskId.value, itemIdToDelete)
      items.value = items.value.filter((item) => String(item.id) !== String(itemIdToDelete))
      regions.value = []
      annotationData.value.messages = []
      annotationData.value.jev = createDefaultJev()
      annotationData.value.annotations = []
      annotationData.value.imageWidth = 0
      annotationData.value.imageHeight = 0
      annotationData.value.file_name = ''
      currentJev.value = createDefaultJev()
      selectedRegionIndex.value = -1
      if (items.value.length === 0) {
        ElMessage.warning('任务中没有图片了')
        router.push(`/tasks/${taskId.value}`)
        return
      }
      if (currentIndex.value >= items.value.length) {
        currentIndex.value = items.value.length - 1
      }
      await loadAnnotation({ isVideoItem: videoCheck })
      ElMessage.success('图片已删除')
    } catch {
      // cancel
    }
  }

  // ============================================================
  // Navigation
  // ============================================================
  async function goToSettings(saveAnnotationFn) {
    if (currentItem.value) {
      try { await saveAnnotationFn(false) } catch { return }
    }
    router.push('/settings')
  }

  async function goBack(saveAnnotationFn) {
    if (currentItem.value) {
      try { await saveAnnotationFn(false) } catch { return }
    }
    try {
      const res = await getTask(taskId.value)
      const task = res.data || res
      if (task && task.parent_task_id) {
        router.push(`/main-task/${task.parent_task_id}/sub-tasks`)
        return
      }
    } catch { }
    router.push('/')
  }

  return {
    // Route
    route, router, taskId, itemId,
    // Core data
    items, currentIndex, currentItem, isVideoItem,
    annotationData, regions, currentMessages, currentJev,
    // Settings
    systemPromptOptions, questionOptions, videoStep, playbackSpeed, videoFps, samEpsilon,
    // Canvas / Viewport
    currentTool, scale, offsetX, offsetY,
    selectedRegionIndex, multiSelectedIndices, regionClipboard,
    interactionMode,
    leftPanelCollapsed, rightPanelCollapsed, footerCollapsed,
    saving, isNavigating,
    gridColumnsStyle,
    // Template refs
    qaPanelRef, canvasRef, videoDetPlayerRef: videoDetPlayerRef,
    // Message sync
    ensureRegionMessages, ensureImageMessages, ensureImageJev, syncAnnotationsFromRegions,
    // Data operations
    loadSettings, loadItems, loadAnnotation,
    saveAnnotation, deleteAnnotation, clearAllRegions, deleteCurrentItem,
    // Navigation
    goToSettings, goBack
  }
}
