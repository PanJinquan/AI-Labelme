import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { generateAnswer as apiGenerateAnswer } from '../api/annotation.js'
import { createDefaultJev } from './useAnnotationCore.js'

// ============================================================
// useAnnotationKeyboard - keyboard shortcuts and navigation
// ============================================================
export function useAnnotationKeyboard(core, regionsModule, categoriesModule, videoModule, aiModule, options = {}) {
  const {
    items, currentIndex, currentItem, isVideoItem,
    annotationData, currentMessages, currentJev, regions,
    selectedRegionIndex, multiSelectedIndices,
    interactionMode, currentTool,
    videoDetPlayerRef, canvasRef, qaPanelRef,
    saveAnnotation, deleteCurrentItem,
    goBack, goToSettings,
    syncAnnotationsFromRegions,
    saving, isNavigating
  } = core
  const canToggleInteractionMode = options.canToggleInteractionMode || (() => true)
  const canUseRegionMessages = options.canUseRegionMessages || (() => true)
  const confirmEditCategoryAction = options.confirmEditCategory || null
  const goToQuickClassify = options.goToQuickClassify || null
  const getActiveVideoPlayer = options.getActiveVideoPlayer || (() => videoDetPlayerRef.value)
  const useVideoFrameNavigation = options.useVideoFrameNavigation || (() => isVideoItem.value)
  const saveAnnotationAction = options.saveAnnotationAction || ((showMessage = true, nextStatus = 'annotated', saveOpts = {}) => saveAnnotation(showMessage, nextStatus, saveOpts))
  const clearOrDeleteAction = options.clearOrDeleteAction || null
  const isVideoSegTask = options.isVideoSegTask || (() => false)
  const onVideoSegLeftBoundary = options.onVideoSegLeftBoundary || null
  const onVideoSegRightBoundary = options.onVideoSegRightBoundary || null
  const onVideoSegNudge = options.onVideoSegNudge || null
  const isImageClassificationTask = options.isImageClassificationTask || (() => false)
  const onRegionListArrow = options.onRegionListArrow || null
  const classifyCompleteAction = options.classifyCompleteAction || null
  const editCurrentAnnotationAction = options.editCurrentAnnotationAction || null
  const DEFAULT_VIDEO_QA_FPS = 2
  const MAX_VIDEO_QA_FRAMES = 180
  const getVideoFps = options.getVideoFps || (() => DEFAULT_VIDEO_QA_FPS)
  const shouldUseQaClipboard = options.shouldUseQaClipboard || (() => false)
  const copyQaPanelAction = options.copyQaPanelAction || null
  const pasteQaPanelAction = options.pasteQaPanelAction || null

  // ============================================================
  // Dialog detection helpers
  // ============================================================
  function isInputElement(target) {
    if (!target) return false
    const tagName = target.tagName
    const editable = target.isContentEditable
    const inputTypes = ['INPUT', 'TEXTAREA', 'SELECT']
    return inputTypes.includes(tagName) || editable
  }

  function isDialogOpen() {
    return categoriesModule.categoryDialogVisible.value ||
      categoriesModule.editCategoryDialogVisible.value ||
      regionsModule.editRegionCategoryDialogVisible.value ||
      categoriesModule.importTemplateDialogVisible.value ||
      categoriesModule.saveTemplateDialogVisible.value
  }

  function normalizeVideoQaFps(value) {
    const num = Number(value)
    if (!Number.isFinite(num) || num <= 0) {
      return DEFAULT_VIDEO_QA_FPS
    }
    return Number(num.toFixed(1))
  }

  function readPlayerNumberValue(source) {
    if (source && typeof source === 'object' && 'value' in source) {
      return Number(source.value)
    }
    return Number(source)
  }

  function getAuthHeaders() {
    const token = localStorage.getItem('token')
    return token ? { Authorization: `Bearer ${token}` } : {}
  }

  function getCurrentVideoFrameDataUrl() {
    const frameData = videoModule?.currentFrameData?.value
    if (!frameData) return ''
    if (frameData.canvas?.toDataURL) {
      return frameData.canvas.toDataURL('image/jpeg', 0.9)
    }
    const imageData = frameData.imageData
    if (!imageData) return ''
    const canvas = document.createElement('canvas')
    canvas.width = imageData.width
    canvas.height = imageData.height
    const ctx = canvas.getContext('2d')
    if (!ctx) return ''
    ctx.putImageData(imageData, 0, 0)
    return canvas.toDataURL('image/jpeg', 0.9)
  }

  function getTargetRegion() {
    if (!canUseRegionMessages()) {
      return null
    }
    if (videoModule) {
      return videoModule.getRegionByCanvasIndex(selectedRegionIndex.value)
    }
    return regions.value[selectedRegionIndex.value] || null
  }

  function getVideoQaRange() {
    const targetRegion = getTargetRegion()
    if (isVideoSegTask() && targetRegion) {
      const startTime = Number(targetRegion.startTime)
      const endTime = Number(targetRegion.endTime)
      if (Number.isFinite(startTime) && Number.isFinite(endTime) && endTime > startTime) {
        return {
          mode: 'segment',
          startTime,
          endTime
        }
      }
    }

    const player = getActiveVideoPlayer()
    const duration = readPlayerNumberValue(player?.duration)
    if (Number.isFinite(duration) && duration > 0) {
      return {
        mode: 'video',
        startTime: 0,
        endTime: duration
      }
    }

    return null
  }

  async function fetchVideoBlob(videoUrl) {
    const response = await fetch(videoUrl, {
      headers: getAuthHeaders()
    })
    if (!response.ok) {
      throw new Error('视频加载失败，无法进行问答分析')
    }
    return response.blob()
  }

  async function createVideoElement(blobUrl) {
    return new Promise((resolve, reject) => {
      const video = document.createElement('video')
      video.crossOrigin = 'anonymous'
      video.muted = true
      video.preload = 'auto'
      video.onloadedmetadata = () => resolve(video)
      video.onerror = () => reject(new Error('视频元数据加载失败'))
      video.src = blobUrl
    })
  }

  async function seekVideo(video, targetTime) {
    return new Promise((resolve, reject) => {
      const onSeeked = () => {
        cleanup()
        resolve()
      }
      const onError = () => {
        cleanup()
        reject(new Error('视频抽帧失败'))
      }
      const cleanup = () => {
        video.removeEventListener('seeked', onSeeked)
        video.removeEventListener('error', onError)
      }
      video.addEventListener('seeked', onSeeked)
      video.addEventListener('error', onError)
      video.currentTime = targetTime
    })
  }

  async function extractVideoFrames(videoUrl, options = {}) {
    const fps = normalizeVideoQaFps(options.fps)
    const videoBlob = await fetchVideoBlob(videoUrl)
    const blobUrl = URL.createObjectURL(videoBlob)

    try {
      const video = await createVideoElement(blobUrl)
      const duration = Number(video.duration) || 0
      const startTime = Math.max(0, Math.min(Number(options.startTime) || 0, duration))
      let endTime = Math.max(startTime, Math.min(Number(options.endTime) || duration, duration))
      const interval = 1 / fps
      if (endTime <= startTime) {
        endTime = Math.min(duration, startTime + interval)
      }

      const rawTimestamps = []
      for (let time = startTime; time < endTime - 1e-6; time += interval) {
        rawTimestamps.push(time)
      }
      if (rawTimestamps.length === 0) {
        rawTimestamps.push(startTime)
      }

      const sampleStep = rawTimestamps.length > MAX_VIDEO_QA_FRAMES
        ? Math.ceil(rawTimestamps.length / MAX_VIDEO_QA_FRAMES)
        : 1
      const timestamps = rawTimestamps.filter((_, index) => index % sampleStep === 0)

      const canvas = document.createElement('canvas')
      canvas.width = video.videoWidth || 640
      canvas.height = video.videoHeight || 480
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        throw new Error('初始化视频抽帧画布失败')
      }

      const frames = []
      for (const timestamp of timestamps) {
        await seekVideo(video, timestamp)
        ctx.clearRect(0, 0, canvas.width, canvas.height)
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
        frames.push(canvas.toDataURL('image/jpeg', 0.9))
      }

      const analyzedDuration = Math.max(endTime - startTime, interval)
      const actualFps = Number((frames.length / analyzedDuration).toFixed(2))

      return {
        frames,
        fps: actualFps > 0 ? actualFps : fps,
        startTime,
        endTime
      }
    } finally {
      URL.revokeObjectURL(blobUrl)
    }
  }

  async function buildAiGeneratePayload({ qa, messages, fps }) {
    const basePayload = {
      question: qa.question,
      systemPrompt: qa.system_prompt,
      messages
    }

    if (!isVideoItem.value) {
      return {
        ...basePayload,
        imageUrl: currentItem.value?.url
      }
    }

    const videoRange = getVideoQaRange()
    if (videoRange && currentItem.value?.url) {
      const extracted = await extractVideoFrames(currentItem.value.url, {
        fps,
        startTime: videoRange.startTime,
        endTime: videoRange.endTime
      })
      return {
        ...basePayload,
        mediaType: 'video',
        videoFrames: extracted.frames,
        fps: extracted.fps,
        startTime: extracted.startTime,
        endTime: extracted.endTime,
        analysisMode: videoRange.mode
      }
    }

    const currentFrameImage = getCurrentVideoFrameDataUrl()
    if (!currentFrameImage) {
      throw new Error('当前视频帧尚未加载完成')
    }

    return {
      ...basePayload,
      imageUrl: currentFrameImage,
      analysisMode: 'frame'
    }
  }

  async function handleDialogKey(e) {
    const key = e.key
    if (categoriesModule.saveTemplateDialogVisible.value) {
      if (key === 'Delete') {
        e.preventDefault()
        categoriesModule.saveTemplateDialogVisible.value = false
        return true
      }
      if (key === 'Enter') {
        e.preventDefault()
        categoriesModule.confirmSaveTemplate()
        return true
      }
      return false
    }
    if (categoriesModule.importTemplateDialogVisible.value) {
      if (key === 'Delete') {
        e.preventDefault()
        categoriesModule.importTemplateDialogVisible.value = false
        return true
      }
      if (key === 'Enter' && categoriesModule.selectedTemplateIds.value.length > 0) {
        e.preventDefault()
        categoriesModule.confirmImportTemplates()
        return true
      }
      return false
    }
    if (categoriesModule.categoryDialogVisible.value) {
      if (key === 'Delete') {
        e.preventDefault()
        categoriesModule.categoryDialogVisible.value = false
        return true
      }
      if (key === 'Enter') {
        e.preventDefault()
        categoriesModule.confirmCategorySelection()
        return true
      }
      return false
    }
    if (categoriesModule.editCategoryDialogVisible.value) {
      if (key === 'Delete') {
        e.preventDefault()
        categoriesModule.editCategoryDialogVisible.value = false
        return true
      }
      if (key === 'Enter') {
        e.preventDefault()
        if (confirmEditCategoryAction) {
          await confirmEditCategoryAction()
        } else {
          await categoriesModule.confirmEditCategory({
            pushHistory: regionsModule.pushHistory,
            syncAnnotationsFromRegions
          })
        }
        return true
      }
      return false
    }
    if (regionsModule.editRegionCategoryDialogVisible.value) {
      if (key === 'Delete') {
        e.preventDefault()
        regionsModule.editRegionCategoryDialogVisible.value = false
        return true
      }
      if (key === 'Enter') {
        e.preventDefault()
        regionsModule.confirmEditRegionCategory(
          categoriesModule.getCategoryByName,
          categoriesModule.getAutoColor
        )
        return true
      }
      return false
    }
    return false
  }

  function shouldIgnoreKeydown(e) {
    if (isInputElement(e.target)) return true
    if (isDialogOpen()) return true
    const openDialogs = document.querySelectorAll('.el-dialog__wrapper, .el-overlay')
    for (const dialog of openDialogs) {
      const style = window.getComputedStyle(dialog)
      if (style.display !== 'none' && style.visibility !== 'hidden') return true
    }
    return false
  }

  // ============================================================
  // Interaction mode toggle
  // ============================================================
  function toggleInteractionMode() {
    if (!canToggleInteractionMode()) {
      interactionMode.value = 'edit'
      return
    }
    if (aiModule.aiMode.value) {
      if (aiModule.aiSubMode.value === 'ai') {
        aiModule.aiSubMode.value = 'edit'
        interactionMode.value = 'edit'
      } else {
        aiModule.aiSubMode.value = 'ai'
      }
      return
    }
    interactionMode.value = interactionMode.value === 'draw' ? 'edit' : 'draw'
  }

  // ============================================================
  // Navigation handlers
  // ============================================================
  async function prevItem(skipAutoSave = false) {
    if (isNavigating.value) return
    if (useVideoFrameNavigation()) {
      if (videoModule) {
        await videoModule.prevFrame()
      }
      return
    }
    isNavigating.value = true
    if (currentItem.value && !skipAutoSave) {
      try {
        await saveAnnotationAction(false, 'annotated', {
          categories: categoriesModule.categories.value
        })
      } catch { isNavigating.value = false; return }
    }
    if (currentIndex.value > 0) {
      currentIndex.value--
    } else {
      isNavigating.value = false
      ElMessage.info('已经是第一张')
    }
  }

  async function nextItem(skipAutoSave = false) {
    if (isNavigating.value) return
    if (useVideoFrameNavigation()) {
      if (videoModule) {
        await videoModule.nextFrame()
      }
      return
    }
    isNavigating.value = true
    if (currentItem.value && !skipAutoSave) {
      try {
        await saveAnnotationAction(false, 'annotated', {
          categories: categoriesModule.categories.value
        })
      } catch { isNavigating.value = false; return }
    }
    if (currentIndex.value < items.value.length - 1) {
      currentIndex.value++
    } else {
      isNavigating.value = false
      ElMessage.info('已经是最后一张')
    }
  }

  async function goToItem(e) {
    if (isNavigating.value) { e.target.value = currentIndex.value + 1; return }
    const val = parseInt(e.target.value, 10)
    if (isNaN(val) || val < 1 || val > items.value.length) {
      e.target.value = currentIndex.value + 1
      return
    }
    const targetIndex = val - 1
    if (targetIndex === currentIndex.value) return
    isNavigating.value = true
    if (currentItem.value) {
      try {
        await saveAnnotationAction(false, 'annotated', {
          categories: categoriesModule.categories.value
        })
      } catch {
        isNavigating.value = false
        e.target.value = currentIndex.value + 1
        return
      }
    }
    currentIndex.value = targetIndex
  }

  // ============================================================
  // Footer complete action
  // ============================================================
  async function onFooterComplete() {
    // 分割模式下忽略 F 键，不执行任何操作
    if (canvasRef.value?.isSplitting) {
      return
    }
    const hasAiToConfirm = aiModule.aiMode.value && aiModule.aiRegions.value.length > 0
    const isDrawingOnCanvas = canvasRef.value?.isInDrawing?.() || false
    const saveVideoFrame = () => saveAnnotationAction(false, 'annotated', {
      isVideoItem: () => isVideoItem.value,
      frameAnnotationMap: videoModule.frameAnnotationMap.value,
      getFrameList: (map) => videoModule.getVideoSaveFrames(map),
      categories: categoriesModule.categories.value
    })

    // 第一次按 F：优先完成/确认待处理的标注，并保存为正式标注（不切换模式）
    if (hasAiToConfirm || isDrawingOnCanvas) {
      if (hasAiToConfirm) {
        aiModule.onAiConfirm(
          categoriesModule.lastSelectedCategory.value,
          categoriesModule.getCategoryByName
        )
      } else {
        canvasRef.value?.completeCurrentDrawing()
      }
      // 视频模式下标注已直接转为正式标注，保存当前帧
      if (isVideoItem.value && videoModule) saveVideoFrame()
      return
    }

    // 图片分类标注：点击完成按钮，自动生成整图标注并保存
    if (isImageClassificationTask() && classifyCompleteAction) {
      await classifyCompleteAction()
      return
    }

    // 没有待处理的标注时（再次按 F）：切换"编辑"与"绘图/AI"模式（相当于按 Alt）
    if (canToggleInteractionMode()) {
      toggleInteractionMode()
    }
  }

  function cancelCurrentDrawing() {
    if (aiModule.aiMode.value) {
      aiModule.onAiClear()
    }
    if (isVideoItem.value && videoModule) {
      videoModule.tempRegions.value = []
    }
    regionsModule.cancelCurrentDrawing(canvasRef.value)
  }

  // ============================================================
  // Keyboard handler
  // ============================================================
  async function onKeyDown(e) {
    if (isDialogOpen()) {
      if (e.key === 'Enter') {
        e.preventDefault()
        await handleDialogKey(e)
        return
      }
      if (e.key === 'Delete' && !isInputElement(e.target)) {
        e.preventDefault()
        await handleDialogKey(e)
        return
      }
    }

    if (shouldIgnoreKeydown(e)) {
      return
    }

    // Video controls
    if (isVideoItem.value) {
      const activeVideoPlayer = getActiveVideoPlayer()
      if (e.key === ' ') {
        e.preventDefault()
        activeVideoPlayer?.togglePlay()
        return
      }
      if (e.key === 'ArrowLeft') {
        e.preventDefault()
        activeVideoPlayer?.prevFrame()
        return
      }
      if (e.key === 'ArrowRight') {
        e.preventDefault()
        activeVideoPlayer?.nextFrame()
        return
      }
      if (isVideoSegTask() && e.key === '[') {
        e.preventDefault()
        onVideoSegLeftBoundary?.()
        return
      }
      if (isVideoSegTask() && e.key === ']') {
        e.preventDefault()
        onVideoSegRightBoundary?.()
        return
      }
      // 视频分段：A/D 移动选中的分割线/整段；未选中目标时保留原有上一张/下一张行为
      if (isVideoSegTask() && (e.key === 'a' || e.key === 'A')) {
        if (onVideoSegNudge?.('left')) {
          e.preventDefault()
          return
        }
      }
      if (isVideoSegTask() && (e.key === 'd' || e.key === 'D')) {
        if (onVideoSegNudge?.('right')) {
          e.preventDefault()
          return
        }
      }
    }

    // 标注列表：方向键上/下切换选中标注
    if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
      const handled = onRegionListArrow?.(e.key === 'ArrowUp' ? 'up' : 'down')
      if (handled) {
        e.preventDefault()
        return
      }
    }

    if (e.ctrlKey && (e.key === 's' || e.key === 'S')) {
      e.preventDefault()
      const saveOpts = {
        categories: categoriesModule.categories.value
      }
      if (isVideoItem.value && videoModule) {
        saveOpts.isVideoItem = () => isVideoItem.value
        saveOpts.frameAnnotationMap = videoModule.frameAnnotationMap.value
        saveOpts.getFrameList = (map) => videoModule.getVideoSaveFrames(map)
      }
      saveAnnotationAction(true, 'annotated', saveOpts)
      return
    }
    if (e.ctrlKey && (e.key === 'c' || e.key === 'C')) {
      e.preventDefault()
      if (shouldUseQaClipboard()) {
        if (copyQaPanelAction) copyQaPanelAction()
      } else {
        regionsModule.copySelectedRegions()
      }
      return
    }
    if (e.ctrlKey && (e.key === 'v' || e.key === 'V')) {
      e.preventDefault()
      if (shouldUseQaClipboard()) {
        if (pasteQaPanelAction) await pasteQaPanelAction()
      } else {
        regionsModule.pasteRegions()
      }
      return
    }
    if (e.ctrlKey && e.shiftKey && (e.key === 'z' || e.key === 'Z')) {
      e.preventDefault()
      regionsModule.redo()
      return
    }
    if (e.ctrlKey && (e.key === 'z' || e.key === 'Z')) {
      e.preventDefault()
      // 分割模式下 Ctrl+Z 撤销上一个 splitLine 顶点
      if (canvasRef.value?.isSplitting) {
        canvasRef.value.undoLastPoint()
        return
      }
      // AI 模式下 Ctrl+Z 撤销上一个样本点
      if (aiModule.aiMode.value && aiModule.aiPoints.value.length > 0) {
        canvasRef.value?.undoLastPoint()
        return
      }
      regionsModule.undo()
      return
    }
    if (e.ctrlKey && (e.key === 'Delete' || e.key === 'Del')) {
      e.preventDefault()
      if (!isVideoItem.value) {
        deleteCurrentItem({
          isVideoItem: () => isVideoItem.value,
          clearAllRegions: () => core.clearAllRegions(core._clearOpts)
        })
      }
      return
    }
    if (e.key === 'Escape') {
      e.preventDefault()
      cancelCurrentDrawing()
      return
    }
    if (e.key === 'Delete') {
      e.preventDefault()
      if (clearOrDeleteAction) {
        await clearOrDeleteAction()
        return
      }
      const clearOpts = isVideoItem.value && videoModule ? {
        isVideoItem: () => isVideoItem.value,
        currentFrameData: videoModule.currentFrameData,
        frameAnnotationMap: videoModule.frameAnnotationMap,
        tempRegionsLength: videoModule.tempRegions.value.length,
        clearTempRegions: () => { videoModule.tempRegions.value = [] },
        onClearVideoFrame: (cf) => {
          if (cf !== undefined && cf !== null) {
            delete videoModule.frameAnnotationMap.value[cf]
            videoModule.annotatedFrames.value = videoModule.getVideoSaveFrames(videoModule.frameAnnotationMap.value)
          }
        }
      } : undefined
      await regionsModule.handleClearOrDelete(async () => {
        await core.clearAllRegions(clearOpts)
        if (isVideoItem.value) {
          saveAnnotationAction(false, 'annotated', {
            isVideoItem: () => isVideoItem.value,
            frameAnnotationMap: videoModule.frameAnnotationMap.value,
            getFrameList: (map) => videoModule.getVideoSaveFrames(map),
            categories: categoriesModule.categories.value
          })
        }
      })
      return
    }
    if (e.key === 'f' || e.key === 'F') {
      e.preventDefault()
      await onFooterComplete()
      return
    }
    if ((e.key === 'e' || e.key === 'E') && editCurrentAnnotationAction) {
      e.preventDefault()
      await editCurrentAnnotationAction()
      return
    }
    if (e.key === 'a' || e.key === 'A') {
      e.preventDefault()
      prevItem()
      return
    }
    if (e.key === 'd' || e.key === 'D') {
      e.preventDefault()
      nextItem()
      return
    }
    if ((e.key === 'q' || e.key === 'Q') && goToQuickClassify) {
      e.preventDefault()
      goToQuickClassify()
      return
    }
  }

  function onKeyUp(e) {
    if (e.key === 'Alt') {
      e.preventDefault()
      if (!canvasRef.value?.isInDrawing() && !canvasRef.value?.isSplitting) {
        toggleInteractionMode()
      }
    }
  }

  // ============================================================
  // QA Operations
  // ============================================================
  function syncCurrentMessagesFromSource() {
    const allowRegionMessages = canUseRegionMessages()
    const region = videoModule
      ? videoModule.getRegionByCanvasIndex(selectedRegionIndex.value)
      : regions.value[selectedRegionIndex.value]
    if (allowRegionMessages && selectedRegionIndex.value >= 0 && region) {
      currentMessages.value = region.messages || [{ role: 'system', content: '' }]
      currentJev.value = region.jev || createDefaultJev()
    } else {
      currentMessages.value = annotationData.value.messages.length > 0
        ? annotationData.value.messages
        : [{ role: 'system', content: '' }]
      currentJev.value = annotationData.value.jev || createDefaultJev()
    }
  }

  async function onMessagesUpdate(newMessages) {
    const allowRegionMessages = canUseRegionMessages()
    let region = null
    if (allowRegionMessages && videoModule) {
      region = videoModule.getRegionByCanvasIndex(selectedRegionIndex.value)
    } else if (allowRegionMessages) {
      region = regions.value[selectedRegionIndex.value]
    }
    if (allowRegionMessages && selectedRegionIndex.value >= 0 && region) {
      region.messages = newMessages
      currentMessages.value = newMessages
      syncAnnotationsFromRegions()
    } else {
      annotationData.value.messages = newMessages
      currentMessages.value = newMessages
    }
  }

  async function onAiGenerate({ index, qa, messages, fps }) {
    if (!qa.question) {
      ElMessage.warning('请先输入问题')
      qaPanelRef.value?.setLoading(index, false)
      return
    }
    try {
      const actualFps = fps || getVideoFps()
      const payload = await buildAiGeneratePayload({ qa, messages, fps: actualFps })
      const res = await apiGenerateAnswer(payload)

      let targetRegion = null
      if (canUseRegionMessages() && videoModule) {
        targetRegion = videoModule.getRegionByCanvasIndex(selectedRegionIndex.value)
      } else if (canUseRegionMessages()) {
        targetRegion = regions.value[selectedRegionIndex.value]
      }
      const targetMessages = selectedRegionIndex.value >= 0 && targetRegion
        ? targetRegion.messages
        : annotationData.value.messages

      if (targetMessages) {
        let qaIndex = 0
        for (let i = 0; i < targetMessages.length; i++) {
          const msg = targetMessages[i]
          if (msg.role === 'user') {
            if (qaIndex === index) {
              if (i + 1 < targetMessages.length && targetMessages[i + 1].role === 'assistant') {
                targetMessages[i + 1].content = res.data?.answer || ''
              }
              break
            }
            qaIndex++
          }
        }
        currentMessages.value = [...targetMessages]
        if (targetRegion) {
          targetRegion.messages = currentMessages.value
          syncAnnotationsFromRegions()
        } else {
          annotationData.value.messages = currentMessages.value
        }
      }

      ElMessage.success('生成成功')
    } catch (e) {
      ElMessage.error(e?.message || '生成失败')
    } finally {
      qaPanelRef.value?.setLoading(index, false)
    }
  }

  return {
    isInputElement, isDialogOpen, handleDialogKey, shouldIgnoreKeydown,
    toggleInteractionMode,
    prevItem, nextItem, goToItem,
    onFooterComplete, cancelCurrentDrawing,
    onKeyDown, onKeyUp,
    syncCurrentMessagesFromSource,
    onMessagesUpdate, onAiGenerate
  }
}
