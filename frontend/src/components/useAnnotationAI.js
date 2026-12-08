import { onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  closeSamVideoSession,
  decodeSamPoints,
  getSamModels,
  getSamStatus,
  initSamModel,
  predictSamVideoFrame,
  startSamVideoSession,
} from '../api/sam.js'
import { generateRegionId, clampPointToImage } from './useAnnotationCore.js'

// ============================================================
// useAnnotationAI - AI auxiliary annotation mode
// ============================================================
export function useAnnotationAI(core, regionsModule, _categoriesModule, videoModule) {
  const {
    currentItem,
    currentTool,
    isVideoItem,
    annotationData,
    ensureRegionMessages,
    regions,
    selectedRegionIndex,
    multiSelectedIndices,
    syncAnnotationsFromRegions,
    currentMessages
  } = core

  const { pushHistory } = regionsModule

  // -- AI State --
  const aiMode = ref(false)
  const aiSubMode = ref('ai')
  const aiPoints = ref([])
  const aiRegions = ref([])
  const aiPredicting = ref(false)
  const aiModelFamily = ref('')
  const aiVideoSessionId = ref('')

  let lastVideoTrackedFrame = null

  function getSamErrorMessage(error, fallback) {
    return error?.message || error?.response?.data?.message || fallback
  }

  async function refreshSamStatus() {
    const res = await getSamStatus()
    aiModelFamily.value = res?.data?.model_family || ''
    return res
  }

  function extractPolygonsFromSamResult(data) {
    if (Array.isArray(data?.polygons)) {
      return data.polygons
    }
    const polygons = []
    for (const obj of data?.objects || []) {
      for (const contour of obj?.contours || []) {
        if (Array.isArray(contour) && contour.length >= 3) {
          polygons.push(contour)
        }
      }
    }
    return polygons
  }

  function buildAiRegionsFromSamResult(data) {
    const w = annotationData.value.imageWidth
    const h = annotationData.value.imageHeight
    const polygons = extractPolygonsFromSamResult(data)
    // 模型返回的类别名称：仅当 labels 数量与 polygons 一致且非空时逐一对应生效
    const labels = Array.isArray(data?.labels) ? data.labels : []
    const useLabels = labels.length > 0 && labels.length === polygons.length
    return polygons.map((poly, i) => {
      const points = poly.map(([x, y]) => clampPointToImage({ x, y }, w, h))
      const label = useLabels ? labels[i] : null
      if (currentTool.value === 'rectangle' && points.length >= 3) {
        const xs = points.map(p => p.x)
        const ys = points.map(p => p.y)
        return {
          type: 'rectangle',
          points: [
            { x: Math.min(...xs), y: Math.min(...ys) },
            { x: Math.max(...xs), y: Math.max(...ys) }
          ],
          color: '#00ff88',
          label,
        }
      }
      return {
        type: 'polygon',
        points,
        color: '#00ff88',
        label,
      }
    })
  }

  function getCurrentVideoFrameDataUrl() {
    const frameData = videoModule?.currentFrameData?.value
    if (!frameData) return ''
    if (frameData.canvas?.toDataURL) {
      return frameData.canvas.toDataURL('image/png')
    }
    const imageData = frameData.imageData
    if (!imageData) return ''
    const canvas = document.createElement('canvas')
    canvas.width = imageData.width
    canvas.height = imageData.height
    const ctx = canvas.getContext('2d')
    if (!ctx) return ''
    ctx.putImageData(imageData, 0, 0)
    return canvas.toDataURL('image/png')
  }

  function supportsVideoTracking() {
    return aiModelFamily.value === 'sam3' || aiModelFamily.value === 'sam2'
  }

  function derivePromptsFromRegion(region) {
    if (!region || !region.points || region.points.length === 0) {
      return { points: [], boxes: [] }
    }
    const allPoints = region.points
    const xs = allPoints.map(p => p.x)
    const ys = allPoints.map(p => p.y)
    const x1 = Math.min(...xs)
    const y1 = Math.min(...ys)
    const x2 = Math.max(...xs)
    const y2 = Math.max(...ys)
    const cx = Math.round((x1 + x2) / 2)
    const cy = Math.round((y1 + y2) / 2)

    const points = [{ x: cx, y: cy, label: 1 }]
    // 从轮廓采样最多 4 个点作为额外提示
    const step = Math.max(1, Math.floor(allPoints.length / 4))
    for (let i = 0; i < allPoints.length && points.length < 5; i += step) {
      points.push({ x: Math.round(allPoints[i].x), y: Math.round(allPoints[i].y), label: 1 })
    }

    const boxes = [{ x1, y1, x2, y2 }]
    return { points, boxes }
  }

  async function closeActiveSamVideoSession(silent = true) {
    if (!aiVideoSessionId.value) return
    const sessionId = aiVideoSessionId.value
    aiVideoSessionId.value = ''
    lastVideoTrackedFrame = null
    try {
      await closeSamVideoSession(sessionId)
    } catch (e) {
      if (!silent) {
        ElMessage.warning(getSamErrorMessage(e, '关闭视频跟踪会话失败'))
      }
    }
  }

  // ============================================================
  // AI Mode Toggle
  // ============================================================
  async function autoInitSamModel() {
    const modelsRes = await getSamModels()
    const modelList = modelsRes?.data?.models || modelsRes?.data
    if (!modelsRes?.success || !modelList || !modelList.length) {
      ElMessage.error('未找到可用的SAM模型，请在「标注设置」页面中检查模型配置')
      return false
    }
    const firstModel = modelList[0]
    const loadingMsg = ElMessage({
      message: `正在初始化 ${firstModel.display_name || firstModel.name} 模型，请稍候...`,
      type: 'info',
      duration: 0,
    })
    try {
      const initRes = await initSamModel(firstModel.name)
      loadingMsg.close()
      if (initRes.success) {
        ElMessage.success(`${firstModel.display_name || firstModel.name} 模型加载成功`)
        return true
      }
      ElMessage.error(`模型加载失败: ${initRes.message || '未知错误'}`)
      return false
    } catch (e) {
      loadingMsg.close()
      ElMessage.error(`模型加载失败: ${e?.message || e?.response?.data?.message || '未知错误'}`)
      return false
    }
  }

  async function onAiButtonClick() {
    if (aiMode.value) {
      aiSubMode.value = 'ai'
      exitAiMode()
      return
    }

    await enterAiModeIfModelReady()
  }

  async function enterAiModeIfModelReady() {
    try {
      const res = await refreshSamStatus()
      if (res.success && res.data && res.data.loaded) {
        aiSubMode.value = 'ai'
        enterAiMode()
        return
      }
    } catch (_e) {
      // 状态检查失败，继续尝试自动初始化
    }

    const ok = await autoInitSamModel()
    if (ok) {
      aiSubMode.value = 'ai'
      enterAiMode()
    }
  }

  async function restoreAiMode() {
    const wasAiMode = sessionStorage.getItem('annotation_ai_mode') === '1'
    if (!wasAiMode) return
    sessionStorage.removeItem('annotation_ai_mode')
    await enterAiModeIfModelReady()
  }

  function enterAiMode() {
    aiMode.value = true
    aiPoints.value = []
    aiRegions.value = []
    aiPredicting.value = false
    ElMessage.success('已进入AI辅助标注模式')
  }

  function exitAiMode() {
    void closeActiveSamVideoSession(true)
    aiMode.value = false
    aiPoints.value = []
    aiRegions.value = []
    aiPredicting.value = false
    ElMessage.info('已退出AI辅助标注模式')
  }

  async function predictLegacyFrame() {
    const imageUrl = isVideoItem.value
      ? (getCurrentVideoFrameDataUrl() || currentItem.value?.url)
      : currentItem.value?.url
    const epsilon = core.samEpsilon.value
    const res = await decodeSamPoints(imageUrl, aiPoints.value, epsilon)
    if (!res.success || !res.data) {
      throw new Error(res.message || '预测失败')
    }
    aiRegions.value = buildAiRegionsFromSamResult(res.data)
  }

  async function startVideoTrackingSession() {
    const mediaData = getCurrentVideoFrameDataUrl()
    if (!mediaData) {
      throw new Error('当前视频帧尚未加载完成')
    }
    await closeActiveSamVideoSession(true)
    const epsilon = core.samEpsilon.value
    const res = await startSamVideoSession({
      media_data: mediaData,
      points: aiPoints.value,
      epsilon,
    })
    if (!res.success || !res.data) {
      throw new Error(res.message || '视频跟踪会话创建失败')
    }
    aiVideoSessionId.value = res.data.session_id || ''
    aiRegions.value = buildAiRegionsFromSamResult(res.data)
    lastVideoTrackedFrame = videoModule?.currentFrameData?.value?.frame ?? null
  }

  async function onTrackRegion(region) {
    if (!region || aiPredicting.value) return

    const mediaData = getCurrentVideoFrameDataUrl()
    if (!mediaData) {
      ElMessage.warning('当前视频帧尚未加载完成')
      return
    }

    const { points, boxes } = derivePromptsFromRegion(region)
    if (points.length === 0 && boxes.length === 0) {
      ElMessage.warning('无法从标注区域提取跟踪提示')
      return
    }

    aiPredicting.value = true
    try {
      await closeActiveSamVideoSession(true)
      const epsilon = core.samEpsilon.value
      const res = await startSamVideoSession({
        media_data: mediaData,
        points,
        boxes,
        epsilon,
      })
      if (!res.success || !res.data) {
        throw new Error(res.message || '视频跟踪会话创建失败')
      }
      aiVideoSessionId.value = res.data.session_id || ''
      aiRegions.value = buildAiRegionsFromSamResult(res.data)
      lastVideoTrackedFrame = videoModule?.currentFrameData?.value?.frame ?? null
      ElMessage.success('已开始跟踪目标，切换帧后将自动追踪')
    } catch (e) {
      ElMessage.error('跟踪启动失败: ' + getSamErrorMessage(e, '未知错误'))
    } finally {
      aiPredicting.value = false
    }
  }

  async function predictCurrentAiResult() {
    const status = await refreshSamStatus()
    if (!status.success || !status.data?.loaded) {
      throw new Error('请先在「标注设置」页面中选择并初始化一个SAM模型')
    }
    if (isVideoItem.value && supportsVideoTracking()) {
      await startVideoTrackingSession()
      return
    }
    await predictLegacyFrame()
  }

  // ============================================================
  // AI Point Add / Predict
  // ============================================================
  async function onAiPointAdd(point) {
    if (!aiMode.value || aiPredicting.value) return

    aiPoints.value = [...aiPoints.value, point]
    aiPredicting.value = true

    try {
      await predictCurrentAiResult()
    } catch (e) {
      ElMessage.error('AI预测失败: ' + getSamErrorMessage(e, '未知错误'))
    } finally {
      aiPredicting.value = false
    }
  }

  function onAiClearPoints() {
    void closeActiveSamVideoSession(true)
    aiPoints.value = []
    aiRegions.value = []
  }

  async function onAiPointUndo() {
    if (aiPoints.value.length === 0 || aiPredicting.value) return
    aiPoints.value = aiPoints.value.slice(0, -1)
    aiPredicting.value = true
    try {
      if (aiPoints.value.length > 0) {
        await predictCurrentAiResult()
      } else {
        onAiClearPoints()
      }
    } catch (e) {
      ElMessage.error('AI预测失败: ' + getSamErrorMessage(e, '未知错误'))
    } finally {
      aiPredicting.value = false
    }
  }

  function onAiClear() {
    onAiClearPoints()
  }

  function onAiSoftClear() {
    aiPoints.value = []
    aiRegions.value = []
  }

  // ============================================================
  // AI Confirm - convert AI predictions to actual regions
  // ============================================================
  function onAiConfirm(lastSelectedCategory, getCategoryByName) {
    if (!aiMode.value || aiRegions.value.length === 0) return

    // 模型返回的类别名称（label）优先；缺失时回退到用户选择的类别
    const allLabeled = aiRegions.value.every(r => r.label)
    if (!allLabeled && !lastSelectedCategory) {
      ElMessage.warning('请先在左侧面板选择一个标注类别')
      return
    }

    const w = annotationData.value.imageWidth
    const h = annotationData.value.imageHeight
    const newRegions = []
    for (const aiRegion of aiRegions.value) {
      if (!aiRegion.points || aiRegion.points.length < 2) continue
      const categoryName = aiRegion.label || lastSelectedCategory
      const category = getCategoryByName ? getCategoryByName(categoryName) : null
      const region = {
        type: aiRegion.type || 'polygon',
        points: aiRegion.points.map(p => clampPointToImage({ x: p.x, y: p.y }, w, h)),
        category: categoryName,
        color: category ? category.color : '#4ecdc4',
        lineWidth: category ? category.lineWidth : 2,
        id: generateRegionId(),
        visible: true,
      }
      ensureRegionMessages(region)
      newRegions.push(region)
    }

    if (isVideoItem.value) {
      if (videoModule?.addAiRegionsToFrame) {
        videoModule.addAiRegionsToFrame(newRegions)
      }
      // 视频跟踪模式下不清除会话，仅清除当前帧的 AI 预测提示
      onAiSoftClear()
      ElMessage.success(`已将 ${newRegions.length} 个AI预测区域确认为当前帧标注`)
    } else {
      regions.value.unshift(...newRegions)
      syncAnnotationsFromRegions()
      selectedRegionIndex.value = 0
      multiSelectedIndices.value = new Set()
      currentMessages.value = newRegions[0]?.messages || [{ role: 'system', content: '' }]
      pushHistory()
      ElMessage.success(`已将 ${newRegions.length} 个AI预测区域确认为标注`)
      onAiClear()
    }
  }

  // ============================================================
  // AI Keyboard
  // ============================================================
  function onAiKeyDown(_e) {
    if (!aiMode.value) return
  }

  async function onVideoFrameBeforeDisplay(frameData) {
    if (!aiMode.value || !isVideoItem.value || !supportsVideoTracking() || !aiVideoSessionId.value) {
      return
    }

    const sessionId = aiVideoSessionId.value
    const frame = frameData?.frame
    if (frame === lastVideoTrackedFrame && aiRegions.value.length > 0) {
      return
    }

    const mediaData = frameData?.canvas?.toDataURL('image/png')
    if (!mediaData) return

    aiPredicting.value = true
    try {
      const epsilon = core.samEpsilon.value
      const res = await predictSamVideoFrame({
        session_id: sessionId,
        media_data: mediaData,
        epsilon,
      })
      if (!aiMode.value || aiVideoSessionId.value !== sessionId) return
      if (!res.success || !res.data) {
        throw new Error(res.message || '视频跟踪帧推理失败')
      }
      aiRegions.value = buildAiRegionsFromSamResult(res.data)
      lastVideoTrackedFrame = frame
    } catch (e) {
      if (aiVideoSessionId.value === sessionId) {
        await closeActiveSamVideoSession(true)
        aiRegions.value = []
        ElMessage.warning(getSamErrorMessage(e, '视频跟踪已中断，请重新点击目标'))
      }
    } finally {
      if (!aiVideoSessionId.value || aiVideoSessionId.value === sessionId) {
        aiPredicting.value = false
      }
    }
  }

  watch(
    () => currentItem.value?.id,
    (newId, oldId) => {
      if (newId === oldId) return
      void closeActiveSamVideoSession(true)
      aiPoints.value = []
      aiRegions.value = []
      aiPredicting.value = false
    }
  )

  onUnmounted(() => {
    void closeActiveSamVideoSession(true)
  })

  return {
    // State
    aiMode, aiSubMode, aiPoints, aiRegions, aiPredicting,
    // Actions
    onAiButtonClick, enterAiMode, exitAiMode, restoreAiMode,
    onAiPointAdd, onAiPointUndo, onAiClearPoints, onAiClear,
    onAiConfirm, onVideoFrameBeforeDisplay,
    onTrackRegion,
    onAiKeyDown
  }
}
