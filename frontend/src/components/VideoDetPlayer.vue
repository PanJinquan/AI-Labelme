<template>
  <div class="video-player">
    <div ref="canvasContainerRef" class="canvas-container">
      <canvas ref="canvasRef" class="video-canvas" />
      <div class="overlay-layer">
        <slot />
      </div>
    </div>

    <div class="video-controls">
      <div class="timeline-row">
        <div
          ref="timelineWrapperRef"
          class="timeline-wrapper"
          @wheel.prevent="onTimelineWheel"
          @pointerdown.capture="onTimelineMiddlePointerDown"
          @mousedown.capture="onTimelineMiddleMouseDown"
          @auxclick="onTimelineAuxClick"
          @dragstart.prevent
        >
        <!-- 视频模式：进度条 -->
        <div class="timeline-container" :style="{ width: (timelineScale * 100) + '%' }">
          <!-- 时间刻度尺 -->
          <div class="timeline-ticks">
            <div
              v-for="(tick, index) in timelineTicks"
              :key="index"
              class="timeline-tick"
              :class="{ 'is-major': tick.isMajor }"
              :style="{ left: tick.position + '%' }"
            >
              <span v-if="tick.label" class="tick-label">{{ tick.label }}</span>
            </div>
          </div>
          <div
            class="timeline-track"
            @click="onTimelineClick"
            @mousedown="onTimelineMouseDown"
          >
            <div
              v-for="frame in annotatedFrames"
              :key="frame"
              class="annotated-marker"
              :class="{ 'is-hovered': hoveredMarker === frame }"
              :style="{ left: (frame / totalFrames * 100) + '%' }"
              @mouseenter.stop="onMarkerEnter(frame)"
              @mouseleave.stop="onMarkerLeave"
              @mousedown.stop="onMarkerClick(frame)"
              @click.stop
            />
            <div
              class="progress-bar"
              :style="{ width: (currentFrame / totalFrames * 100) + '%' }"
            />
            <div
              class="playhead"
              :style="{ left: (currentFrame / totalFrames * 100) + '%' }"
            />
          </div>
        </div>
        </div>
        <!-- 标注帧悬浮提示 -->
        <div
          v-if="hoveredMarker !== null"
          class="marker-tooltip"
          :style="tooltipStyle"
        >
          <div class="marker-tooltip-row">{{ formatTime(hoveredMarker / fps) }}({{ hoveredMarker }})</div>
        </div>
        <!-- 视频模式：当前帧信息（时间、帧号） -->
        <div class="frame-info">
          <span class="time-info">{{ formatTime(currentTime) }} / {{ formatTime(duration) }}</span>
          <span class="time-info">({{ currentFrame }} / {{ totalFrames }})</span>
        </div>
      </div>
    </div>

    <video
      ref="videoRef"
      :src="videoUrl"
      crossorigin="anonymous"
      preload="auto"
      style="display: none;"
      @loadedmetadata="onLoadedMetadata"
      @loadeddata="onLoadedData"
      @ended="onVideoEnded"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'

const props = defineProps({
  videoUrl: { type: String, default: '' },
  annotatedFrames: { type: Array, default: () => [] },
  frameStep: { type: Number, default: 5 },
  playbackSpeed: { type: Number, default: 1 },
  fps: { type: Number, default: 30 },
  totalFrames: { type: Number, default: 0 },
  beforeFrameDisplay: { type: Function, default: null }
})

const emit = defineEmits(['frame-change', 'seek', 'play-state-change'])

const videoRef = ref(null)
const canvasRef = ref(null)
const canvasContainerRef = ref(null)
const timelineWrapperRef = ref(null)
let resizeObserver = null
const isPlaying = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const fps = computed(() => Number(props.fps) > 0 ? Number(props.fps) : 30)
const playbackRate = ref(1)
const timelineScale = ref(1)
const hoveredMarker = ref(null)
const tooltipPixelLeft = ref(0)

const tooltipStyle = computed(() => {
  if (hoveredMarker.value === null) return { display: 'none' }
  return {
    left: tooltipPixelLeft.value + 'px'
  }
})

const currentFrame = computed(() => {
  return Math.round(currentTime.value * fps.value)
})

const totalFrames = computed(() => {
  if (Number(props.totalFrames) > 0) return Math.round(Number(props.totalFrames))
  return Math.round(duration.value * fps.value)
})

// Time scale ticks for ruler display
const timelineTicks = computed(() => {
  const totalSec = duration.value
  if (!totalSec || totalSec <= 0 || !isFinite(totalSec)) return []

  const scale = timelineScale.value
  const viewportSec = totalSec / scale

  // Major tick interval: aim for ~6-10 major ticks in viewport
  const intervals = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1200]
  let majorInterval = intervals.find(i => i * 6 >= viewportSec) || 1200
  // Cap: don't go below 1s
  if (majorInterval < 1) majorInterval = 1

  // Minor tick count per major interval
  const subdivisions = majorInterval <= 5 ? 5 : majorInterval <= 30 ? 6 : 10
  const minorInterval = majorInterval / subdivisions

  // Cap total ticks to avoid performance issues
  const maxTicks = 600
  let step = minorInterval
  while (totalSec / step > maxTicks && step < majorInterval) {
    step *= 2
  }

  // Use integer index to avoid floating point accumulation errors
  const totalSteps = Math.ceil(totalSec / step)
  const ticks = []
  for (let i = 0; i <= totalSteps; i++) {
    const sec = i * step
    if (sec > totalSec + 1e-6) break
    const isMajor = i % subdivisions === 0
    ticks.push({
      position: (sec / totalSec * 100),
      label: isMajor ? formatTimeTick(sec) : '',
      isMajor
    })
  }
  return ticks
})

function formatTimeTick(t) {
  if (!isFinite(t)) return '0:00'
  const m = Math.floor(t / 60)
  const s = Math.floor(t % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

let ctx = null
let isDraggingTimeline = false
let lastEmittedFrame = -1
let frameBufferCanvas = null
let frameBufferCtx = null
let isRenderingFrame = false
let renderQueued = false
let isSeekingVideo = false
let queuedSeekTime = null
let queuedSeekShouldRender = false
let playbackLoopRunning = false
let playbackLoopToken = 0
let initialFrameRenderTimer = 0

function formatTime(t) {
  if (!isFinite(t)) return '0:00'
  const m = Math.floor(t / 60)
  const s = Math.floor(t % 60)
  const ms = Math.floor((t % 1) * 100)
  return `${m}:${s.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`
}

function onMarkerEnter(frame) {
  hoveredMarker.value = frame
  const wrapper = timelineWrapperRef.value
  if (!wrapper || totalFrames.value === 0) return
  const wrapperRect = wrapper.getBoundingClientRect()
  const trackWidth = wrapperRect.width * timelineScale.value
  const markerPixel = (frame / totalFrames.value) * trackWidth
  tooltipPixelLeft.value = markerPixel - wrapper.scrollLeft
}

function onMarkerLeave() {
  hoveredMarker.value = null
  tooltipPixelLeft.value = 0
}

function onMarkerClick(frame) {
  void seekToFrame(frame)
}

function onLoadedMetadata() {
  const video = videoRef.value
  if (!video) return
  video.pause()
  duration.value = video.duration || 0
  const speed = Number(props.playbackSpeed) || 1
  video.playbackRate = speed
  playbackRate.value = speed
  resizeCanvas()
}

async function onLoadedData() {
  scheduleInitialFrameRender()
}

function cancelInitialFrameRender() {
  if (initialFrameRenderTimer) {
    window.clearTimeout(initialFrameRenderTimer)
    initialFrameRenderTimer = 0
  }
}

function scheduleInitialFrameRender(attempt = 0) {
  cancelInitialFrameRender()
  initialFrameRenderTimer = window.setTimeout(async () => {
    initialFrameRenderTimer = 0
    const video = videoRef.value
    const container = canvasContainerRef.value
    if (!video || !ctx || !container?.clientWidth || !container?.clientHeight || video.readyState < 2) {
      if (attempt < 10) {
        scheduleInitialFrameRender(attempt + 1)
      }
      return
    }

    video.pause()
    try {
      await seekToTime(0, { render: true })
    } catch (error) {
      console.warn('[VideoDetPlayer] initial frame render failed', error)
      if (attempt < 10) {
        scheduleInitialFrameRender(attempt + 1)
      } else {
        requestFrameRender()
      }
    }
  }, attempt === 0 ? 0 : 60)
}

function ensureFrameBuffer(width, height) {
  if (!frameBufferCanvas) {
    frameBufferCanvas = document.createElement('canvas')
    frameBufferCtx = frameBufferCanvas.getContext('2d', { willReadFrequently: true })
  }
  if (!frameBufferCtx) return null
  if (frameBufferCanvas.width !== width) frameBufferCanvas.width = width
  if (frameBufferCanvas.height !== height) frameBufferCanvas.height = height
  return frameBufferCanvas
}

function buildFrameData() {
  const video = videoRef.value
  if (!video) return null
  if (video.readyState < 2) return

  const container = canvasContainerRef.value
  if (!container) return null

  const cw = container.clientWidth
  const ch = container.clientHeight
  if (!cw || !ch) return null

  const vw = video.videoWidth || 1
  const vh = video.videoHeight || 1

  const bufferCanvas = ensureFrameBuffer(vw, vh)
  if (!bufferCanvas || !frameBufferCtx) return null

  frameBufferCtx.clearRect(0, 0, vw, vh)
  frameBufferCtx.drawImage(video, 0, 0, vw, vh)

  const frameTime = video.currentTime
  const frame = Math.round(frameTime * fps.value)
  return {
    frame,
    totalFrames: totalFrames.value,
    currentTime: frameTime,
    duration: duration.value,
    canvas: bufferCanvas,
    sourceWidth: vw,
    sourceHeight: vh,
    imageData: frameBufferCtx.getImageData(0, 0, vw, vh)
  }
}

function drawFrameToCanvas(frameData) {
  const canvas = canvasRef.value
  const container = canvasContainerRef.value
  const sourceCanvas = frameData?.canvas
  const sourceWidth = frameData?.sourceWidth || sourceCanvas?.width || 0
  const sourceHeight = frameData?.sourceHeight || sourceCanvas?.height || 0
  if (!canvas || !ctx || !container || !sourceCanvas || !sourceWidth || !sourceHeight) return

  const cw = container.clientWidth
  const ch = container.clientHeight
  if (!cw || !ch) return

  canvas.width = cw
  canvas.height = ch
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = '#DCDCDC'
  ctx.fillRect(0, 0, canvas.width, canvas.height)

  const scale = Math.min(cw / sourceWidth, ch / sourceHeight)
  const dw = sourceWidth * scale
  const dh = sourceHeight * scale
  const dx = (cw - dw) / 2
  const dy = (ch - dh) / 2
  ctx.drawImage(sourceCanvas, dx, dy, dw, dh)
}

function createStableFrameData(frameData) {
  if (!frameData?.imageData) return frameData
  return {
    frame: frameData.frame,
    totalFrames: frameData.totalFrames,
    currentTime: frameData.currentTime,
    duration: frameData.duration,
    canvas: frameData.canvas,
    sourceWidth: frameData.sourceWidth,
    sourceHeight: frameData.sourceHeight,
    imageData: frameData.imageData
  }
}

async function renderCurrentFrame() {
  if (isRenderingFrame) {
    renderQueued = true
    return
  }

  const frameData = buildFrameData()
  if (!frameData) return

  isRenderingFrame = true
  try {
    if (props.beforeFrameDisplay) {
      try {
        await props.beforeFrameDisplay(frameData)
      } catch (error) {
        console.warn('[VideoDetPlayer] beforeFrameDisplay failed', error)
      }
    }

    const stableFrameData = createStableFrameData(frameData)
    drawFrameToCanvas(stableFrameData)
    currentTime.value = stableFrameData.currentTime

    if (stableFrameData.frame !== lastEmittedFrame) {
      lastEmittedFrame = stableFrameData.frame
      emit('frame-change', stableFrameData)
    }
  } finally {
    isRenderingFrame = false
    if (renderQueued) {
      renderQueued = false
      void renderCurrentFrame()
    }
  }
}

function requestFrameRender() {
  void renderCurrentFrame()
}

function waitMs(ms) {
  return new Promise(resolve => window.setTimeout(resolve, ms))
}

async function performSeekToTime(targetTime, shouldRender = true) {
  const video = videoRef.value
  if (!video || !isFinite(duration.value)) return

  const clampedTime = Math.max(0, Math.min(duration.value, targetTime))
  video.pause()

  if (Math.abs(video.currentTime - clampedTime) > 1e-4) {
    await new Promise((resolve, reject) => {
      const onSeeked = () => {
        cleanup()
        resolve()
      }
      const onError = () => {
        cleanup()
        reject(new Error('视频跳转失败'))
      }
      const cleanup = () => {
        video.removeEventListener('seeked', onSeeked)
        video.removeEventListener('error', onError)
      }
      video.addEventListener('seeked', onSeeked)
      video.addEventListener('error', onError)
      video.currentTime = clampedTime
    })
  }

  currentTime.value = clampedTime
  if (shouldRender) {
    await renderCurrentFrame()
  }
}

async function seekToTime(targetTime, options = {}) {
  const shouldRender = options.render !== false
  queuedSeekTime = targetTime
  queuedSeekShouldRender = queuedSeekShouldRender || shouldRender

  if (isSeekingVideo) return

  isSeekingVideo = true
  try {
    while (queuedSeekTime !== null) {
      const nextTime = queuedSeekTime
      const nextShouldRender = queuedSeekShouldRender
      queuedSeekTime = null
      queuedSeekShouldRender = false
      await performSeekToTime(nextTime, nextShouldRender)
    }
  } finally {
    isSeekingVideo = false
  }
}

function resizeCanvas() {
  nextTick(() => {
    requestFrameRender()
  })
}

function stopPlayback(emitState = true) {
  const video = videoRef.value
  playbackLoopToken += 1
  isPlaying.value = false
  if (video) {
    video.pause()
  }
  if (emitState) {
    emit('play-state-change', false)
  }
}

async function startPlayback() {
  if (isPlaying.value) return
  if (!videoRef.value || totalFrames.value <= 0) return

  if (currentFrame.value >= totalFrames.value) {
    await seekToFrame(0, { emitSeekEvent: false })
  } else {
    await seekToTime(currentTime.value, { render: true })
  }

  isPlaying.value = true
  emit('play-state-change', true)
  void runPlaybackLoop()
}

async function togglePlay() {
  if (isPlaying.value) {
    stopPlayback(true)
    return
  }
  await startPlayback()
}

function onVideoEnded() {
  stopPlayback(true)
}

async function runPlaybackLoop() {
  if (playbackLoopRunning || !isPlaying.value) return
  playbackLoopRunning = true
  const token = playbackLoopToken

  try {
    while (isPlaying.value && token === playbackLoopToken) {
      if (currentFrame.value >= totalFrames.value) {
        stopPlayback(true)
        break
      }

      const frameStart = performance.now()
      await seekToFrame(currentFrame.value + 1, { emitSeekEvent: false })

      if (!isPlaying.value || token !== playbackLoopToken) {
        break
      }

      const frameDurationMs = 1000 / Math.max(fps.value * playbackRate.value, 1)
      const elapsedMs = performance.now() - frameStart
      if (elapsedMs < frameDurationMs) {
        await waitMs(frameDurationMs - elapsedMs)
      }
    }
  } finally {
    playbackLoopRunning = false
  }
}

async function seekToFrame(frame, options = {}) {
  const target = Math.max(0, Math.min(totalFrames.value, frame))
  await seekToTime(target / fps.value, { render: options.render !== false })
  if (options.emitSeekEvent !== false) {
    emit('seek')
  }
}

function prevFrame() {
  const step = props.frameStep || 5
  void seekToFrame(currentFrame.value - step)
}

function nextFrame() {
  const step = props.frameStep || 5
  void seekToFrame(currentFrame.value + step)
}

function onTimelineClick(e) {
  if (isDraggingTimeline) return
  const rect = e.currentTarget.getBoundingClientRect()
  const x = e.clientX - rect.left
  const ratio = x / rect.width
  void seekToFrame(Math.round(ratio * totalFrames.value))
}

function onTimelineMouseDown(e) {
  if (e.button !== 0) return
  isDraggingTimeline = true
  const wasPlaying = isPlaying.value
  if (wasPlaying) {
    stopPlayback(true)
  }

  const rect = e.currentTarget.getBoundingClientRect()
  const x = e.clientX - rect.left
  const ratio = Math.max(0, Math.min(1, x / rect.width))
  void seekToFrame(Math.round(ratio * totalFrames.value))

  const track = e.currentTarget

  function onMouseMove(ev) {
    const rect = track.getBoundingClientRect()
    const x = ev.clientX - rect.left
    const ratio = Math.max(0, Math.min(1, x / rect.width))
    void seekToFrame(Math.round(ratio * totalFrames.value))
  }

  function onMouseUp() {
    isDraggingTimeline = false
    document.removeEventListener('mousemove', onMouseMove)
    document.removeEventListener('mouseup', onMouseUp)
    if (wasPlaying) {
      void startPlayback()
    }
  }

  document.addEventListener('mousemove', onMouseMove)
  document.addEventListener('mouseup', onMouseUp)
}

// 按住鼠标中键拖动平移时间轴（缩放后用于快速浏览）
// 可靠性设计：
// 1) setPointerCapture 保证指针移出窗口后仍能收到事件
// 2) 监听挂在 document 捕获阶段，pointer capture 被浏览器打断（pointercancel/lostpointercapture）时仍能继续平移
// 3) 移动事件中用 buttons 位掩码自检中键是否仍按下：即使 mouseup 在窗口外丢失，也能自愈结束，不会残留监听
// 4) pointercancel/lostpointercapture/blur 不再主动终止平移，避免拖拽途中被意外打断
let timelinePanState = null

function stopTimelinePan() {
  const state = timelinePanState
  if (!state) return
  timelinePanState = null
  const { wrapper, pointerId, onMove, onUp } = state
  wrapper.classList.remove('is-panning')
  document.removeEventListener('pointermove', onMove, true)
  document.removeEventListener('mousemove', onMove, true)
  document.removeEventListener('pointerup', onUp, true)
  document.removeEventListener('mouseup', onUp, true)
  try {
    if (wrapper.hasPointerCapture?.(pointerId)) {
      wrapper.releasePointerCapture(pointerId)
    }
  } catch { /* 指针可能已被浏览器释放 */ }
}

function onTimelineMiddlePointerDown(e) {
  if (e.button !== 1) return
  const wrapper = timelineWrapperRef.value
  if (!wrapper) return

  e.preventDefault()
  e.stopPropagation()
  // 先清理上一次可能未正常结束的平移状态
  stopTimelinePan()

  const pointerId = e.pointerId
  const startX = e.clientX
  const startScrollLeft = wrapper.scrollLeft
  let lastClientX = startX

  // buttons 位掩码：4 表示中键按下
  const isMiddlePressed = (ev) => (ev.buttons & 4) === 4

  const onMove = (ev) => {
    // 中键已松开（如 mouseup 在窗口外丢失）→ 自动结束，避免幽灵平移
    if (!isMiddlePressed(ev)) {
      stopTimelinePan()
      return
    }
    if (ev.clientX === lastClientX) return
    lastClientX = ev.clientX
    wrapper.scrollLeft = startScrollLeft - (ev.clientX - startX)
  }
  const onUp = (ev) => {
    // 其他按键（如左键）松开不结束平移
    if (ev && isMiddlePressed(ev)) return
    stopTimelinePan()
  }

  timelinePanState = { wrapper, pointerId, onMove, onUp }
  wrapper.classList.add('is-panning')
  // pointer/mouse 双通道幂等更新，任一通道可用即可平移
  document.addEventListener('pointermove', onMove, true)
  document.addEventListener('mousemove', onMove, true)
  document.addEventListener('pointerup', onUp, true)
  document.addEventListener('mouseup', onUp, true)
  try {
    wrapper.setPointerCapture(pointerId)
  } catch { /* 捕获失败时仅靠 document 监听也能工作 */ }
}

// 抑制中键的浏览器默认行为（自动滚动、粘贴等），避免与拖拽平移冲突
function onTimelineMiddleMouseDown(e) {
  if (e.button !== 1) return
  e.preventDefault()
  e.stopPropagation()
}

function onTimelineAuxClick(e) {
  if (e.button !== 1) return
  e.preventDefault()
  e.stopPropagation()
}

function onTimelineWheel(e) {
  const wrapper = timelineWrapperRef.value
  if (!wrapper) return

  const oldScale = timelineScale.value
  const rect = wrapper.getBoundingClientRect()
  const mouseX = e.clientX - rect.left
  const contentPos = mouseX + wrapper.scrollLeft
  const ratio = contentPos / (rect.width * oldScale)

  const delta = e.deltaY > 0 ? 0.9 : 1.1
  let newScale = oldScale * delta
  newScale = Math.max(1, Math.min(10, newScale))
  // 接近 1 时吸附到 1，避免出现「几乎未缩放、可平移范围不足 1px」导致中键平移看似失效
  if (newScale < 1.02) newScale = 1
  timelineScale.value = newScale

  // Adjust scrollLeft to keep the same content position under the mouse
  nextTick(() => {
    wrapper.scrollLeft = ratio * (rect.width * newScale) - mouseX
  })
}

watch(() => props.videoUrl, () => {
  cancelInitialFrameRender()
  currentTime.value = 0
  stopPlayback(false)
  lastEmittedFrame = -1
  queuedSeekTime = null
  queuedSeekShouldRender = false
  nextTick(() => {
    if (videoRef.value) {
      videoRef.value.load()
    }
  })
})

watch(
  () => props.playbackSpeed,
  (val) => {
    const normalized = Number(val) || 1
    playbackRate.value = normalized
    if (videoRef.value) {
      videoRef.value.playbackRate = normalized
    }
  },
  { immediate: true }
)

onMounted(() => {
  if (canvasRef.value) {
    ctx = canvasRef.value.getContext('2d')
  }
  window.addEventListener('resize', resizeCanvas)
  resizeObserver = new ResizeObserver(() => resizeCanvas())
  if (canvasContainerRef.value) {
    resizeObserver.observe(canvasContainerRef.value)
  }
  if (videoRef.value?.readyState >= 2) {
    scheduleInitialFrameRender()
  }
})

onUnmounted(() => {
  cancelInitialFrameRender()
  window.removeEventListener('resize', resizeCanvas)
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  stopTimelinePan()
  stopPlayback(false)
})

defineExpose({
  seekToFrame,
  togglePlay,
  prevFrame,
  nextFrame,
  currentFrame,
  isPlaying,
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

.video-player {
  display: flex;
  flex-direction: column;
  height: 100%;
  outline: none;
}

.canvas-container {
  flex: 1;
  min-height: 0;
  position: relative;
  background-color: #DCDCDC;
  overflow: hidden;
}

.video-canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.overlay-layer {
  position: absolute;
  inset: 0;
}

.video-controls {
  background-color: #2a2a2a;
  border-top: 0px solid #444;
  padding: 2px;
  display: flex;
  flex-direction: column;
  gap: 0px;
}

.frame-info {
  display: flex;
  flex-direction: column;
  color: #ccc;
  font-size: 12px;
  line-height: 1.0;
  flex-shrink: 0;
  text-align: center;
  margin-top: 4px;
}

.timeline-row {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 0px !important;
  margin: 0px !important;
  position: relative;
}

.timeline-wrapper {
  flex: 1;
  overflow-x: hidden;
  overflow-y: hidden;
  /* 防止按下中键移动时选中文本触发浏览器原生拖拽（会打断 pointer 事件导致平移中断） */
  user-select: none;
}

.timeline-wrapper.is-panning,
.timeline-wrapper.is-panning * {
  cursor: move !important;
  user-select: none;
}

.time-info {
  font-size: 10px;
  font-weight: 700;
  color: #999;
}

.timeline-container {
  position: relative;
  display: flex;
  flex-direction: column;
}

.timeline-ticks {
  position: relative;
  height: 10px;
  width: 100%;
}

.timeline-tick {
  position: absolute;
  bottom: 0;
  transform: translateX(-50%);
}

.timeline-tick::before {
  content: '';
  display: block;
  width: 1px;
  height: 2px;
  background: #666;
  margin: 0 auto;
}

.timeline-tick.is-major::before {
  height: 4px;
  background: #999;
}

.tick-label {
  position: absolute;
  bottom: 2px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 9px;
  color: #bbb;
  font-weight: 700;
  white-space: nowrap;
  pointer-events: none;
}

.timeline-tick.is-major .tick-label {
  bottom: 0px;
}

.timeline-track {
  position: relative;
  width: 100%;
  height: 15px;
  background-color: #444;
  border-radius: 4px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.progress-bar {
  position: absolute;
  display: flex;
  align-items: center;
  justify-content: center;
  left: 0;
  height: 50%;
  background-color: #409eff;
  border-radius: 4px;
  pointer-events: none;
}

.playhead {
  position: absolute;
  top: -0px;
  width: 3px;
  height: calc(100% + 0px);
  background-color: #409eff;
  border-radius: 2px;
  transform: translateX(-50%);
  pointer-events: none;
}

.annotated-marker {
  position: absolute;
  top: 0;
  width: 2px;
  height: 100%;
  background-color: #67c23a;
  transform: translateX(-50%);
  pointer-events: auto;
  cursor: pointer;
  z-index: 2;
  border-radius: 2px;
  transition: width 0.15s, opacity 0.15s;
}

.annotated-marker.is-hovered {
  width: 5px;
  background-color: #fff;
  background: #fff;
  border-radius: 2px;
  border: 2px solid #67c23a;
  z-index: 3;
}

.marker-tooltip {
  position: absolute;
  top: 5px;
  transform: translate(-50%, -100%);
  background: #4bb26b;
  color: #fff;
  font-size: 10px;
  padding: 2px;  
  border-radius: 4px;
  pointer-events: none;
  line-height: 1.0;
  display: inline-flex;      /* 改用 flex */
  align-items: center;       /* 垂直居中 */
  justify-content: center;   /* 水平居中 */
  white-space: nowrap;
}

.marker-tooltip::after {
  content: '';
  position: absolute;
  top: 100%;
  left: 50%;
  transform: translateX(-50%);
  border: 4px solid transparent;
  border-top-color: #4bb26b;
}

.marker-tooltip-row {
  font-weight: 500;
}
</style>
