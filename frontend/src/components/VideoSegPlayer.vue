<template>
  <div class="video-player">
    <div ref="canvasContainerRef" class="canvas-container" @click="onCanvasClick">
      <canvas ref="canvasRef" class="video-canvas" />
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
          <div class="timeline-container" :style="{ width: (timelineScale * 100) + '%' }">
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
              ref="timelineTrackRef"
              class="timeline-track"
              @click="onTimelineClick"
              @mousedown="onTimelineMouseDown"
            >
              <div
                v-for="segment in displayedSegments"
                :key="segment.id || segment.index"
                class="timeline-segment"
                :class="{ 'is-selected': selectedSegmentIndex === segment.index }"
                :style="getSegmentStyle(segment)"
                :title="getSegmentTitle(segment)"
                @click.stop="onSegmentClick(segment.index)"
                @mousedown.stop="onSegmentMouseDown($event, segment.index, 'move')"
                @dblclick.stop="onSegmentDblClick(segment.index)"
                @contextmenu.prevent.stop="onSegmentContextMenu($event, segment.index)"
              >
                <div
                  class="segment-handle is-left"
                  :class="{ 'is-active': selectedSegmentIndex === segment.index && selectedBoundary === 'start' }"
                  @click.stop
                  @mousedown.stop="onSegmentMouseDown($event, segment.index, 'start')"
                />
                <span class="segment-label">{{ segment.category || `分段${segment.index + 1}` }}</span>
                <div
                  class="segment-handle is-right"
                  :class="{ 'is-active': selectedSegmentIndex === segment.index && selectedBoundary === 'end' }"
                  @click.stop
                  @mousedown.stop="onSegmentMouseDown($event, segment.index, 'end')"
                />
              </div>
              <div
                v-if="hasPendingStart"
                class="pending-segment-line"
                :style="{ left: timeToPercent(pendingSegmentStart) + '%' }"
              />
              <div
                class="progress-bar"
                :style="{ width: timeToPercent(currentTime) + '%' }"
              />
              <div
                class="playhead"
                :style="{ left: timeToPercent(currentTime) + '%' }"
              />
            </div>
          </div>
        </div>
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
import { ElMessage } from 'element-plus'

const props = defineProps({
  videoUrl: { type: String, default: '' },
  frameStep: { type: Number, default: 5 },
  playbackSpeed: { type: Number, default: 1 },
  fps: { type: Number, default: 30 },
  totalFrames: { type: Number, default: 0 },
  beforeFrameDisplay: { type: Function, default: null },
  segments: { type: Array, default: () => [] },
  selectedSegmentIndex: { type: Number, default: -1 }
})

const emit = defineEmits(['frame-change', 'seek', 'play-state-change', 'select-segment', 'segment-create', 'segment-update', 'fps-change', 'segment-context-menu', 'segment-dblclick'])

const videoRef = ref(null)
const canvasRef = ref(null)
const canvasContainerRef = ref(null)
const timelineWrapperRef = ref(null)
const timelineTrackRef = ref(null)
let resizeObserver = null
const isPlaying = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const fps = computed(() => Number(props.fps) > 0 ? Number(props.fps) : 30)
const playbackRate = ref(1)
const timelineScale = ref(1)
const pendingSegmentStart = ref(null)
const dragPreview = ref(null)
// 选中目标的边界：'whole' 整段 | 'start' 左分割线 | 'end' 右分割线
const selectedBoundary = ref('whole')

const MIN_SEGMENT_DURATION = 0.05

// 记录当前选中分段的 id：仅当选中的分段「身份」变化时才重置分割线选择，
// 避免 A/D 移动导致列表重排（索引变化但仍是同一分段）时误重置为整段
let lastSelectedSegmentId = null

function segmentIdAt(index) {
  if (index < 0) return null
  return normalizedSegments.value[index]?.id ?? null
}

const currentFrame = computed(() => {
  return Math.round(currentTime.value * fps.value)
})

const totalFrames = computed(() => {
  if (Number(props.totalFrames) > 0) return Math.round(Number(props.totalFrames))
  return Math.round(duration.value * fps.value)
})

const hasPendingStart = computed(() => pendingSegmentStart.value !== null)

const normalizedSegments = computed(() => {
  return (props.segments || []).map((segment, index) => ({
    ...segment,
    index,
    startTime: clampTime(Number(segment?.startTime) || 0),
    endTime: clampTime(Number(segment?.endTime) || 0)
  }))
})

const displayedSegments = computed(() => {
  const visible = normalizedSegments.value.filter(s => s.visible !== false)
  if (!dragPreview.value) {
    return visible
  }
  return visible.map(segment => {
    if (segment.index !== dragPreview.value.index) {
      return segment
    }
    return {
      ...segment,
      startTime: dragPreview.value.startTime,
      endTime: dragPreview.value.endTime
    }
  })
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

function clampTime(time) {
  const total = Number(duration.value) || 0
  if (!Number.isFinite(time)) return 0
  return Math.max(0, Math.min(total, time))
}

function timeToPercent(time) {
  if (!duration.value) return 0
  return clampTime(time) / duration.value * 100
}

function getSegmentStyle(segment) {
  const start = timeToPercent(segment.startTime)
  const end = timeToPercent(segment.endTime)
  return {
    left: `${start}%`,
    width: `${Math.max(end - start, 0)}%`,
    backgroundColor: segment.color || '#4bb26b',
    borderColor: segment.color || '#4bb26b'
  }
}

function getSegmentTitle(segment) {
  const label = segment.category || `分段${segment.index + 1}`
  return `${label} | ${formatTime(segment.startTime)} - ${formatTime(segment.endTime)}`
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
let playbackLoopToken = 0
let segmentPlayDone = false
let segmentDragState = null
let initialFrameRenderTimer = 0

function formatTime(t) {
  if (!isFinite(t)) return '0:00'
  const m = Math.floor(t / 60)
  const s = Math.floor(t % 60)
  const ms = Math.floor((t % 1) * 100)
  return `${m}:${s.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`
}

function onLoadedMetadata() {
  const video = videoRef.value
  if (!video) return
  video.pause()
  duration.value = video.duration || 0
  emit('fps-change', fps.value)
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
      console.warn('[VideoSegPlayer] initial frame render failed', error)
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
    imageData: props.beforeFrameDisplay
      ? frameBufferCtx.getImageData(0, 0, vw, vh)
      : null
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

// Fast-path: draw video frame directly to display canvas (used during playback)
function drawVideoToCanvas() {
  const video = videoRef.value
  const canvas = canvasRef.value
  const container = canvasContainerRef.value
  if (!video || !canvas || !ctx || !container) return
  if (video.videoWidth === 0 || video.videoHeight === 0) return

  const cw = container.clientWidth
  const ch = container.clientHeight
  if (!cw || !ch) return

  canvas.width = cw
  canvas.height = ch
  ctx.clearRect(0, 0, cw, ch)
  ctx.fillStyle = '#DCDCDC'
  ctx.fillRect(0, 0, cw, ch)

  const scale = Math.min(cw / video.videoWidth, ch / video.videoHeight)
  const dw = video.videoWidth * scale
  const dh = video.videoHeight * scale
  const dx = (cw - dw) / 2
  const dy = (ch - dh) / 2
  ctx.drawImage(video, dx, dy, dw, dh)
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
        console.warn('[VideoSegPlayer] beforeFrameDisplay failed', error)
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
  const canvas = canvasRef.value
  const container = canvasContainerRef.value
  if (canvas && container) {
    const cw = container.clientWidth
    const ch = container.clientHeight
    if (cw && ch) {
      canvas.width = cw
      canvas.height = ch
    }
  }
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
  const video = videoRef.value
  if (!video || totalFrames.value <= 0) return

  // 选中分段时，若当前时间在分段起始之前，自动从分段起始位置播放
  if (!segmentPlayDone && props.selectedSegmentIndex >= 0) {
    const seg = normalizedSegments.value[props.selectedSegmentIndex]
    if (seg && isFinite(seg.startTime) && currentTime.value < seg.startTime - 0.01) {
      await performSeekToTime(seg.startTime, false)
      lastEmittedFrame = -1
    }
  } else if (currentFrame.value >= totalFrames.value) {
    await performSeekToTime(0, false)
    lastEmittedFrame = -1
  }

  isPlaying.value = true
  emit('play-state-change', true)

  try {
    await video.play()
    requestAnimationFrame(playbackRenderLoop)
  } catch (e) {
    console.warn('[VideoSegPlayer] video.play() failed:', e)
    stopPlayback(true)
  }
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

function playbackRenderLoop() {
  if (!isPlaying.value) return
  const token = playbackLoopToken

  const video = videoRef.value
  if (!video) return

  if (video.ended) {
    stopPlayback(true)
    return
  }
  if (video.paused) {
    stopPlayback(true)
    return
  }

  const time = video.currentTime
  if (isFinite(time)) {
    // 选中分段播放时，到达分段末尾自动暂停
    if (!segmentPlayDone && props.selectedSegmentIndex >= 0) {
      const seg = normalizedSegments.value[props.selectedSegmentIndex]
      if (seg && isFinite(seg.endTime) && time >= seg.endTime) {
        video.pause()
        currentTime.value = seg.endTime
        segmentPlayDone = true
        stopPlayback(true)
        return
      }
    }

    currentTime.value = time
    drawVideoToCanvas()

    const frame = Math.round(time * fps.value)
    if (frame !== lastEmittedFrame) {
      lastEmittedFrame = frame
      emit('frame-change', {
        frame,
        totalFrames: totalFrames.value,
        currentTime: time,
        duration: duration.value
      })
    }
  }

  if (token === playbackLoopToken) {
    requestAnimationFrame(playbackRenderLoop)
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

function onCanvasClick() {
  segmentPlayDone = false
  selectedBoundary.value = 'whole'
  emit('select-segment', -1)
}

function onTimelineClick(e) {
  if (isDraggingTimeline) return
  segmentPlayDone = false
  selectedBoundary.value = 'whole'
  emit('select-segment', -1)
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

function getTimeFromClientX(clientX) {
  const track = timelineTrackRef.value
  if (!track) return 0
  const rect = track.getBoundingClientRect()
  if (!rect.width) return 0
  const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width))
  return ratio * duration.value
}

function onSegmentClick(index) {
  segmentPlayDone = false
  selectedBoundary.value = 'whole'
  lastSelectedSegmentId = segmentIdAt(index)
  emit('select-segment', index)
  const segment = normalizedSegments.value[index]
  if (segment) {
    void seekToTime(segment.startTime)
  }
}

function onSegmentContextMenu(e, index) {
  emit('segment-context-menu', { index, x: e.clientX, y: e.clientY })
}

function onSegmentDblClick(index) {
  emit('segment-dblclick', index)
}

function onSegmentMouseDown(e, index, mode) {
  if (e.button !== 0) return
  const segment = displayedSegments.value[index]
  if (!segment || !duration.value) return

  const wasPlaying = isPlaying.value
  if (wasPlaying) {
    stopPlayback(true)
  }

  // 点击主体选中整段，点击左右手柄选中对应分割线
  selectedBoundary.value = mode === 'move' ? 'whole' : mode
  lastSelectedSegmentId = segmentIdAt(index)
  emit('select-segment', index)
  segmentDragState = {
    index,
    mode,
    baseStartTime: segment.startTime,
    baseEndTime: segment.endTime,
    pointerStartTime: getTimeFromClientX(e.clientX),
    wasPlaying
  }
  dragPreview.value = {
    index,
    startTime: segment.startTime,
    endTime: segment.endTime
  }

  const onMouseMove = (event) => {
    if (!segmentDragState) return
    const pointerTime = getTimeFromClientX(event.clientX)
    const { baseStartTime, baseEndTime, pointerStartTime: startPointerTime } = segmentDragState
    const segmentDuration = Math.max(baseEndTime - baseStartTime, MIN_SEGMENT_DURATION)

    let nextStartTime = baseStartTime
    let nextEndTime = baseEndTime

    if (segmentDragState.mode === 'move') {
      const delta = pointerTime - startPointerTime
      nextStartTime = Math.max(0, Math.min(duration.value - segmentDuration, baseStartTime + delta))
      nextEndTime = nextStartTime + segmentDuration
    } else if (segmentDragState.mode === 'start') {
      nextStartTime = Math.max(0, Math.min(baseEndTime - MIN_SEGMENT_DURATION, pointerTime))
    } else if (segmentDragState.mode === 'end') {
      nextEndTime = Math.max(baseStartTime + MIN_SEGMENT_DURATION, Math.min(duration.value, pointerTime))
    }

    dragPreview.value = {
      index,
      startTime: nextStartTime,
      endTime: nextEndTime
    }
  }

  const onMouseUp = () => {
    document.removeEventListener('mousemove', onMouseMove)
    document.removeEventListener('mouseup', onMouseUp)

    const preview = dragPreview.value
    const shouldResume = segmentDragState?.wasPlaying
    const baseStartTime = segmentDragState?.baseStartTime
    const baseEndTime = segmentDragState?.baseEndTime

    if (
      preview &&
      segmentDragState &&
      (Math.abs(preview.startTime - baseStartTime) > 0.001 || Math.abs(preview.endTime - baseEndTime) > 0.001)
    ) {
      emit('segment-update', {
        index,
        startTime: preview.startTime,
        endTime: preview.endTime
      })
    }

    dragPreview.value = null
    segmentDragState = null

    if (shouldResume) {
      void startPlayback()
    }
  }

  document.addEventListener('mousemove', onMouseMove)
  document.addEventListener('mouseup', onMouseUp)
}

function addLeftBoundary() {
  if (!duration.value) {
    ElMessage.warning('视频尚未加载完成')
    return false
  }
  pendingSegmentStart.value = clampTime(currentTime.value)
  emit('select-segment', -1)
  return true
}

function addRightBoundary() {
  if (pendingSegmentStart.value === null) {
    ElMessage.warning('请先设置左分割线')
    return false
  }

  const startTime = clampTime(pendingSegmentStart.value)
  const endTime = clampTime(currentTime.value)
  if (endTime <= startTime + MIN_SEGMENT_DURATION) {
    ElMessage.warning('右分割线必须位于左分割线之后')
    return false
  }

  emit('segment-create', { startTime, endTime })
  pendingSegmentStart.value = null
  return true
}

function clearPendingBoundary() {
  pendingSegmentStart.value = null
}

// 选中当前分段的左/右分割线（side: 'start' | 'end'）
// 返回是否已处理（存在选中分段）
function selectBoundary(side) {
  const index = props.selectedSegmentIndex
  if (index < 0) return false
  const segment = normalizedSegments.value[index]
  if (!segment) return false

  selectedBoundary.value = side
  lastSelectedSegmentId = segment.id ?? null
  const focusTime = side === 'end' ? segment.endTime : segment.startTime
  if (isFinite(focusTime) && duration.value > 0) {
    void seekToTime(focusTime)
  }
  return true
}

// 按一帧步长移动当前选中的分割线（start/end）或整段（whole）
// direction: 'left' | 'right'。返回是否已处理（存在选中目标）
function nudgeSelection(direction) {
  const index = props.selectedSegmentIndex
  if (index < 0) return false
  const segment = normalizedSegments.value[index]
  if (!segment || !duration.value) return false

  const step = fps.value > 0 ? 1 / fps.value : 0.04
  const delta = direction === 'left' ? -step : step

  let nextStartTime = segment.startTime
  let nextEndTime = segment.endTime

  if (selectedBoundary.value === 'start') {
    nextStartTime = Math.max(0, Math.min(segment.endTime - MIN_SEGMENT_DURATION, segment.startTime + delta))
  } else if (selectedBoundary.value === 'end') {
    nextEndTime = Math.max(segment.startTime + MIN_SEGMENT_DURATION, Math.min(duration.value, segment.endTime + delta))
  } else {
    const segDuration = segment.endTime - segment.startTime
    nextStartTime = Math.max(0, Math.min(duration.value - segDuration, segment.startTime + delta))
    nextEndTime = nextStartTime + segDuration
  }

  const moved =
    Math.abs(nextStartTime - segment.startTime) > 1e-6 ||
    Math.abs(nextEndTime - segment.endTime) > 1e-6
  if (moved) {
    emit('segment-update', { index, startTime: nextStartTime, endTime: nextEndTime })
    // 跳转到正在调整的分割线所在帧，便于逐帧对齐
    const focusTime = selectedBoundary.value === 'end' ? nextEndTime : nextStartTime
    void seekToTime(focusTime)
  }
  return true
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
  pendingSegmentStart.value = null
  dragPreview.value = null
  selectedBoundary.value = 'whole'
  lastSelectedSegmentId = null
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

watch(
  () => props.selectedSegmentIndex,
  (val) => {
    segmentPlayDone = false
    const seg = val >= 0 ? normalizedSegments.value[val] : null
    const newId = seg?.id ?? null
    // 仍是同一分段（内部点击/选中分割线，或 A/D 移动导致列表重排使索引变化）：
    // 保持当前分割线选择，且不重复跳转
    if (newId !== null && newId === lastSelectedSegmentId) return
    // 切换到不同分段（如左侧列表选择、清除选中）：重置为整段并跳转到起点
    lastSelectedSegmentId = newId
    selectedBoundary.value = 'whole'
    if (seg && isFinite(seg.startTime) && isFinite(duration.value) && duration.value > 0) {
      void seekToTime(seg.startTime)
    }
  }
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
  seekToTime,
  togglePlay,
  prevFrame,
  nextFrame,
  addLeftBoundary,
  addRightBoundary,
  clearPendingBoundary,
  selectBoundary,
  nudgeSelection,
  currentFrame,
  currentTime,
  duration,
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
  margin-top: 7px;
  text-align: center;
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
  height: 24px;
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
  height: 40%;
  background-color: #409eff;
  border-radius: 4px;
  pointer-events: none; 
}
/* 播放头 */
.playhead {
  position: absolute;
  top: -0px;
  width: 3px;
  height: calc(100% + 0px);
  background-color: #409eff  ;
  border-radius: 2px;
  transform: translateX(-50%);
  pointer-events: none;
}

.timeline-segment {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  height: 50%;
  border: 0px solid transparent;
  border-radius: 0px;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 8px;
  cursor: grab;
  z-index: 2;
  opacity: 0.5;
  user-select: none;
  transition: box-shadow 0.15s ease, opacity 0.15s ease;
}

.timeline-segment:hover {
  opacity: 0.9;
}

.timeline-segment.is-selected {
  opacity: 1;
  z-index: 4;
}

.segment-label {
  max-width: calc(100% - 20px);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10px;
  line-height: 1.1;
  font-weight: 500;
  color: #ffffff;
  pointer-events: none;
  user-select: none;
}
/* 分割线两侧句柄 - 中括号样式 */
.segment-handle {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  height: 150%;
  width: 4px;
  background: transparent;
  cursor: ew-resize;
  z-index: 3;
}

.segment-handle.is-left {
  left: 0;
  width: 4px;
  border-left: 2px solid rgba(255, 255, 255, 0.95);
  border-top: 2px solid rgba(255, 255, 255, 0.95);
  border-bottom: 2px solid rgba(255, 255, 255, 0.95);
  transition: border-width 0.1s ease;
}
.segment-handle.is-left:hover {
  left: 0;
  width: 6px;
  border-left: 3px solid rgba(255, 255, 255, 0.95);
  border-top: 3px solid rgba(255, 255, 255, 0.95);
  border-bottom: 3px solid rgba(255, 255, 255, 0.95);
  transition: border-width 0.01s ease;
}

.segment-handle.is-right {
  right: 0;
  border-right: 2px solid rgba(255, 255, 255, 0.95);
  border-top: 2px solid rgba(255, 255, 255, 0.95);
  border-bottom: 2px solid rgba(255, 255, 255, 0.95);
  transition: border-width 0.1s ease;
}
.segment-handle.is-right:hover {
  width: 6px;
  border-right-width: 3px;
  border-top-width: 3px;
  border-bottom-width: 3px;
  transition: border-width 0.01s ease;
}

/* 被 A/D 选中的分割线高亮 */
.segment-handle.is-left.is-active {
  width: 6px;
  border-left: 3px solid #ffd54f;
  border-top: 3px solid #ffd54f;
  border-bottom: 3px solid #ffd54f;
}
.segment-handle.is-right.is-active {
  width: 6px;
  border-right: 3px solid #ffd54f;
  border-top: 3px solid #ffd54f;
  border-bottom: 3px solid #ffd54f;
}

.pending-segment-line {
  position: absolute;
  top: -2px;
  width: 3px;
  height: calc(100% + 4px);
  background: #ffd54f;
  border-radius: 2px;
  transform: translateX(-50%);
  z-index: 4;
}
</style>
