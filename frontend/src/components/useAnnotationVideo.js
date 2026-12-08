import { ref, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { createDefaultJev, generateRegionId } from './useAnnotationCore.js'

// ============================================================
// useAnnotationVideo - video-specific state and operations
// ============================================================
export function useAnnotationVideo(core, regionsModule) {
  const {
    regions,
    selectedRegionIndex,
    currentItem,
    isVideoItem,
    annotationData,
    currentMessages,
    currentJev,
    ensureRegionMessages,
    syncAnnotationsFromRegions,
    videoDetPlayerRef,
    canvasRef,
    items,
    currentIndex
  } = core

  const {
    pushHistory,
    onRegionSelected
  } = regionsModule

  // -- Video State --
  const currentFrameData = ref(null)
  const annotatedFrames = ref([])
  const tempRegions = ref([])
  const isVideoPlaying = ref(false)
  const frameAnnotationMap = ref({})

  // -- Computed --
  const annotatedFrameIndex = computed(() => {
    const cf = currentFrameData.value?.frame
    if (cf === undefined || cf === null) return 0
    const sorted = [...annotatedFrames.value].sort((a, b) => a - b)
    const idx = sorted.indexOf(cf)
    return idx >= 0 ? idx + 1 : 0
  })

  const canvasRegions = computed(() => {
    if (isVideoItem.value) {
      return [...regions.value, ...tempRegions.value]
    }
    return regions.value
  })

  // -- Canvas Index Helpers --
  function isTempIndex(idx) {
    return isVideoItem.value && idx >= regions.value.length
  }

  function getRegionByCanvasIndex(idx) {
    if (!isVideoItem.value) return regions.value[idx]
    if (idx < regions.value.length) return regions.value[idx]
    return tempRegions.value[idx - regions.value.length]
  }

  function removeRegionByCanvasIndex(idx) {
    if (!isVideoItem.value) {
      regions.value.splice(idx, 1)
      return
    }
    if (idx < regions.value.length) {
      regions.value.splice(idx, 1)
      const cf = currentFrameData.value?.frame
      if (cf !== undefined && cf !== null) {
        if (regions.value.length > 0) {
          frameAnnotationMap.value[cf] = [...regions.value]
        } else {
          delete frameAnnotationMap.value[cf]
        }
        annotatedFrames.value = getVideoSaveFrames(frameAnnotationMap.value)
      }
    } else {
      tempRegions.value.splice(idx - regions.value.length, 1)
    }
  }

  // -- Video Frame Events --
  function onVideoFrameChange(frameData) {
    currentFrameData.value = frameData
  }

  // -- 将当前帧的 regions 同步到 frameAnnotationMap（新增标注直接转正式，切帧不丢失）--
  function syncCurrentFrameToMap() {
    const cf = currentFrameData.value?.frame
    if (cf === undefined || cf === null) return
    if (regions.value.length > 0) {
      frameAnnotationMap.value[cf] = [...regions.value]
    } else {
      delete frameAnnotationMap.value[cf]
    }
    annotatedFrames.value = getVideoSaveFrames(frameAnnotationMap.value)
  }

  // -- Navigation --
  async function prevFrame() {
    if (annotatedFrames.value.length === 0) {
      ElMessage.info('暂无已标注的视频帧')
      return
    }
    const cf = currentFrameData.value?.frame || 0
    const prevFrames = annotatedFrames.value.filter(f => f < cf).sort((a, b) => b - a)
    if (prevFrames.length > 0) {
      videoDetPlayerRef.value?.seekToFrame(prevFrames[0])
    } else {
      ElMessage.info('当前已经是第一张已标注的帧')
    }
  }

  async function nextFrame() {
    if (annotatedFrames.value.length === 0) {
      ElMessage.info('暂无已标注的视频帧')
      return
    }
    const cf = currentFrameData.value?.frame || 0
    const nextFrames = annotatedFrames.value.filter(f => f > cf).sort((a, b) => a - b)
    if (nextFrames.length > 0) {
      videoDetPlayerRef.value?.seekToFrame(nextFrames[0])
    } else {
      ElMessage.info('当前已经是最后一张已标注的帧')
    }
  }

  function goToVideoFrame(e) {
    const val = parseInt(e.target.value, 10)
    if (annotatedFrames.value.length === 0 || isNaN(val) || val < 1 || val > annotatedFrames.value.length) {
      e.target.value = annotatedFrameIndex.value
      return
    }
    const sorted = [...annotatedFrames.value].sort((a, b) => a - b)
    const targetFrame = sorted[val - 1]
    videoDetPlayerRef.value?.seekToFrame(targetFrame)
  }

  // -- Add region (video mode)：直接转为当前帧正式标注 --
  function addNewRegionVideo(region, lastSelectedCategory, getCategoryByName) {
    if (!lastSelectedCategory) {
      ElMessage.warning('请先选择类别再进行标注')
      return
    }
    const category = getCategoryByName ? getCategoryByName(lastSelectedCategory) : null
    region.category = lastSelectedCategory
    region.color = category ? category.color : '#4ecdc4'
    region.lineWidth = category ? category.lineWidth : 2
    region.id = generateRegionId()
    region.visible = true
    ensureRegionMessages(region)
    regions.value.unshift(region)
    syncCurrentFrameToMap()
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = 0
    pushHistory()
  }

  // -- AI 结果直接转为当前帧正式标注 --
  function addAiRegionsToFrame(newRegions) {
    if (!newRegions || newRegions.length === 0) return
    regions.value.unshift(...newRegions)
    syncCurrentFrameToMap()
    syncAnnotationsFromRegions()
    pushHistory()
    selectedRegionIndex.value = 0
  }

  // -- Clear video frame --
  function clearVideoFrame(cf, getAnnotatedFramesFn) {
    if (cf !== undefined && cf !== null) {
      delete frameAnnotationMap.value[cf]
      annotatedFrames.value = getAnnotatedFramesFn
        ? getAnnotatedFramesFn(frameAnnotationMap.value)
        : Object.keys(frameAnnotationMap.value)
          .map(Number)
          .filter(f => {
            const regs = frameAnnotationMap.value[f]
            return Array.isArray(regs) && regs.length > 0
          })
          .sort((a, b) => a - b)
    }
  }

  // -- Watch frame changes --
  function setupFrameWatch(onAfterSync) {
    watch(() => currentFrameData.value?.frame, (newFrame) => {
      if (!isVideoItem.value) return
      if (newFrame !== undefined && newFrame !== null) {
        tempRegions.value = []
        const frameRegions = frameAnnotationMap.value[newFrame]
        regions.value = (frameRegions && Array.isArray(frameRegions)) ? [...frameRegions] : []
        syncAnnotationsFromRegions()
        if (onAfterSync) onAfterSync()
        // syncCurrentMessages
        const selRegion = selectedRegionIndex.value >= 0 && getRegionByCanvasIndex(selectedRegionIndex.value)
        if (selectedRegionIndex.value >= 0 && selRegion) {
          currentMessages.value = selRegion.messages || [{ role: 'system', content: '' }]
          currentJev.value = selRegion.jev || createDefaultJev()
        } else {
          currentMessages.value = annotationData.value.messages.length > 0
            ? annotationData.value.messages
            : [{ role: 'system', content: '' }]
          currentJev.value = annotationData.value.jev || createDefaultJev()
        }
        nextTick(() => canvasRef.value?.draw())
      }
    })
  }

  // -- Save video annotation --
  function getVideoSaveFrames(frameMap) {
    return Object.keys(frameMap)
      .map(Number)
      .filter(f => {
        const regs = frameMap[f]
        return Array.isArray(regs) && regs.length > 0
      })
      .sort((a, b) => a - b)
  }

  // -- Resume playback position --
  function resumePlaybackPosition(taskId, currentItemVal) {
    if (isVideoItem.value && currentItemVal) {
      const key = `video_resume_${taskId}_${currentItemVal.id}`
      const savedFrame = sessionStorage.getItem(key)
      if (savedFrame !== null) {
        sessionStorage.removeItem(key)
        const targetFrame = parseInt(savedFrame, 10)
        if (Number.isFinite(targetFrame)) {
          const stopWatch = watch(currentFrameData, (data) => {
            if (data) {
              nextTick(() => {
                videoDetPlayerRef.value?.seekToFrame(targetFrame)
              })
              stopWatch()
            }
          })
        }
      }
    }
  }

  return {
    // State
    currentFrameData, annotatedFrames, tempRegions, isVideoPlaying,
    frameAnnotationMap, annotatedFrameIndex, canvasRegions,
    // Helpers
    isTempIndex, getRegionByCanvasIndex, removeRegionByCanvasIndex,
    // Events
    onVideoFrameChange,
    // Navigation
    prevFrame, nextFrame, goToVideoFrame,
    // Region
    addNewRegionVideo, addAiRegionsToFrame,
    // Frame management
    clearVideoFrame, getVideoSaveFrames,
    // Lifecycle
    setupFrameWatch, resumePlaybackPosition
  }
}
