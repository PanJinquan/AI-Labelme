<!--绘图面板-->
<template>
  <div
      ref="containerRef"
      class="annotation-canvas-container"
      tabindex="0"
      @wheel.prevent="onWheel"
      @mousedown="onMouseDown"
      @mousemove="onMouseMove"
      @mouseup="onMouseUp"
      @dblclick="onDoubleClick"
      @contextmenu.prevent="onRightClick"
      @keydown="onKeyDown"
  >
    <canvas ref="canvasRef" class="annotation-canvas"/>
  </div>
</template>

<script setup>
import {ref, onMounted, onUnmounted, watch} from 'vue'

const props = defineProps({
  imageUrl: {type: String, default: ''},
  videoFrame: {type: Object, default: null},
  regions: {type: Array, default: () => []},
  tool: {type: String, default: 'rectangle'},
  categories: {type: Array, default: () => []},
  selectedRegionIndex: {type: Number, default: -1},
  multiSelectedIndices: {type: Set, default: () => new Set()},
  autoFitMode: {type: String, default: 'initial'},
  scale: {type: Number, default: 1},
  offsetX: {type: Number, default: 0},
  offsetY: {type: Number, default: 0},
  currentCategory: {type: String, default: ''},
  interactionMode: {type: String, default: 'draw'}, // 'draw' | 'edit'
  allowGeometryEdit: {type: Boolean, default: true},
  aiMode: {type: Boolean, default: false},
  aiPoints: {type: Array, default: () => []},
  aiRegions: {type: Array, default: () => []},
  aiPredicting: {type: Boolean, default: false},
  tempRegionCount: {type: Number, default: 0},
})

const emit = defineEmits([
  'update:scale',
  'update:offsetX',
  'update:offsetY',
  'region-drawn',
  'canvas-click',
  'polygon-complete',
  'region-selected',
  'region-multi-select',
  'region-updated',
  'region-edit-start',
  'region-edit-end',
  'edit-region-category',
  'region-context-menu',
  'toggle-interaction-mode',
  'image-loaded',
  'point-delete',
  'polygon-split',
  'edge-add-point',
  'ai-point-add',
  'ai-point-undo',
  'ai-clear-points',
])

const containerRef = ref(null)
const canvasRef = ref(null)

// ============================================================
// State
// ============================================================
let ctx = null
let image = null
let videoFrameImage = null
let lastAutoFitTransform = null
let resizeObserver = null

const isDragging = ref(false)
const isPanning = ref(false)
const isDrawing = ref(false)
const dragStart = ref({x: 0, y: 0})
const drawStart = ref({x: 0, y: 0})
const currentRect = ref(null)
const currentPolygon = ref([])
const currentLinestrip = ref([])
const currentMousePos = ref({x: 0, y: 0})

// 鼠标悬浮高亮
const hoveredRegionIndex = ref(-1)
// 鼠标悬浮时命中的顶点信息 {regionIndex, pointIndex}，未命中为 null
const hoveredPointInfo = ref(null)

// Shift 按下时鼠标靠近的边信息 {regionIndex, segmentIndex, insertPos}，未命中为 null
const hoveredEdgeInfo = ref(null)

// 选中区域拖动调整（支持多选）
const isMovingRegion = ref(false)
const movingRegionStart = ref({x: 0, y: 0})
const movingRegionIndices = ref([])
const movingRegionOriginalPointsMap = ref({})

// 坐标点编辑
const isEditingPoint = ref(false)
const editingRegionIndex = ref(-1)
const editingPointIndex = ref(-1)
const editingPointOriginal = ref({x: 0, y: 0})

// const pointFillStyle = "#fff"
const pointFillStyle = 'rgb(255, 255, 255, 0.8)'

// 多边形分割
const isSplitting = ref(false)
const splitRegionIndex = ref(-1)
const splitStartPointIndex = ref(-1)
const splitStartPos = ref({x: 0, y: 0})
const splitLine = ref([])

// 分割模式流水动画
const splitAnimOffset = ref(0)
let splitAnimFrameId = null

function startSplitAnimation() {
  if (splitAnimFrameId) return
  const step = () => {
    //每帧前进的距离。改为 + 2 速度翻倍，改为 + 0.5 速度减半
    //一个周期的总长度。必须等于虚线样式 [6, 18] 的总和 6+18=24 ，否则动画会出现跳跃
    splitAnimOffset.value = (splitAnimOffset.value + 0.4) % 24
    draw()
    splitAnimFrameId = requestAnimationFrame(step)
  }
  splitAnimFrameId = requestAnimationFrame(step)
}

function stopSplitAnimation() {
  if (splitAnimFrameId) {
    cancelAnimationFrame(splitAnimFrameId)
    splitAnimFrameId = null
  }
  splitAnimOffset.value = 0
}

function getMousePos(e) {
  const rect = canvasRef.value.getBoundingClientRect()
  return {
    x: e.clientX - rect.left,
    y: e.clientY - rect.top
  }
}

// ============================================================
// Coordinate Utilities
// ============================================================
function clampToSource(p) {
  const sourceSize = getSourceSize()
  if (!sourceSize) return { ...p }
  return {
    x: Math.max(0, Math.min(p.x, sourceSize.width)),
    y: Math.max(0, Math.min(p.y, sourceSize.height))
  }
}

function toImagePos(x, y) {
  const sourceSize = getSourceSize()
  const imgX = (x - props.offsetX) / props.scale
  const imgY = (y - props.offsetY) / props.scale

  if (sourceSize) {
    return {
      x: Math.max(0, Math.min(imgX, sourceSize.width)),
      y: Math.max(0, Math.min(imgY, sourceSize.height))
    }
  }

  return { x: imgX, y: imgY }
}

// ============================================================
// Media Loading
// ============================================================
function loadImage() {
  if (!props.imageUrl) return
  image = new Image()
  image.crossOrigin = 'anonymous'
  image.onload = () => {
    onMediaLoaded()
  }
  image.src = props.imageUrl
  // 处理浏览器缓存：如果图片已缓存，onload 可能不会再次触发
  if (image.complete) {
    onMediaLoaded()
  }
}

function loadVideoFrame() {
  if (!props.videoFrame) return
  const {canvas, imageData} = props.videoFrame
  if (!canvas && !imageData) return

  // Prefer immutable frame snapshots so a later frame render cannot overwrite this one.
  if (imageData) {
    const c = document.createElement('canvas')
    c.width = imageData.width
    c.height = imageData.height
    const cctx = c.getContext('2d')
    cctx.putImageData(imageData, 0, 0)
    videoFrameImage = c
  } else if (canvas) {
    videoFrameImage = canvas
  }
  onMediaLoaded()
}

function onMediaLoaded() {
  resizeCanvas()
  fitToViewport(true)
  draw()
  const sourceSize = getSourceSize()
  if (sourceSize) {
    emit('image-loaded', { width: sourceSize.width, height: sourceSize.height })
  }
}

// ============================================================
// Canvas Layout
// ============================================================
function getSourceSize() {
  if (image) {
    return {
      width: image.naturalWidth || image.width,
      height: image.naturalHeight || image.height
    }
  }

  if (videoFrameImage) {
    return {
      width: videoFrameImage.width,
      height: videoFrameImage.height
    }
  }

  return null
}

function isUsingAutoFitTransform() {
  if (!lastAutoFitTransform) return true

  const epsilon = 0.01
  return Math.abs(props.scale - lastAutoFitTransform.scale) < epsilon
      && Math.abs(props.offsetX - lastAutoFitTransform.offsetX) < epsilon
      && Math.abs(props.offsetY - lastAutoFitTransform.offsetY) < epsilon
}

function fitToViewport(force = false) {
  if (!containerRef.value) return false

  const sourceSize = getSourceSize()
  if (!sourceSize?.width || !sourceSize?.height) return false

  const containerWidth = containerRef.value.clientWidth
  const containerHeight = containerRef.value.clientHeight
  if (!containerWidth || !containerHeight) return false

  if (props.autoFitMode === 'always') {
    force = true
  }

  if (!force && !isUsingAutoFitTransform()) return false

  const scale = Math.min(
      containerWidth / sourceSize.width,
      containerHeight / sourceSize.height
  )
  const offsetX = (containerWidth - sourceSize.width * scale) / 2
  const offsetY = (containerHeight - sourceSize.height * scale) / 2

  lastAutoFitTransform = {scale, offsetX, offsetY}
  emit('update:scale', scale)
  emit('update:offsetX', offsetX)
  emit('update:offsetY', offsetY)
  return true
}

function resizeCanvas() {
  if (!containerRef.value || !canvasRef.value) return
  const w = containerRef.value.clientWidth
  const h = containerRef.value.clientHeight
  canvasRef.value.width = w
  canvasRef.value.height = h
  fitToViewport()
  draw()
}

function getCategoryStyle(region, isCurrent, isHovered, alpha=0.2) {
  if (isCurrent) {
    const category = props.categories.find(c => c.name === props.currentCategory)
    const color = category ? category.color : (region.color || '#4ecdc4')
    const lineWidth = category ? category.lineWidth : (region.lineWidth || 2)
    return {
      strokeStyle: color,
      lineWidth: lineWidth / props.scale,
      fillStyle: hexToRgba(color, alpha),
      pointFillStyle: pointFillStyle,
      pointStrokeStyle: color,
      pointRadius: lineWidth
    }
  }

  if (isHovered) {
    const category = props.categories.find(c => c.name === region.category)
    const color = category ? category.color : (region.color || '#4ecdc4')
    const lineWidth = category ? category.lineWidth : (region.lineWidth || 2)
    return {
      strokeStyle: color,
      lineWidth: ((lineWidth + 1) / props.scale),
      fillStyle: hexToRgba(color, 0.35),
      pointFillStyle: pointFillStyle,
      pointStrokeStyle: color,
      pointRadius: lineWidth
    }
  }

  const category = props.categories.find(c => c.name === region.category)
  const color = category ? category.color : (region.color || '#4ecdc4')
  const lineWidth = category ? category.lineWidth : (region.lineWidth || 2)
  const rgbaFill = hexToRgba(color, 0.2)

  return {
    strokeStyle: color,
    lineWidth: lineWidth / props.scale,
    fillStyle: rgbaFill,
    pointFillStyle: pointFillStyle,
    pointStrokeStyle: color,
    pointRadius: lineWidth
  }
}

function hexToRgba(color, alpha) {
  if (!color || typeof color !== 'string') return `rgba(78, 205, 196, ${alpha})`
  if (color.startsWith('rgb')) {
    return color.replace('rgb', 'rgba').replace(')', `, ${alpha})`)
  }
  if (color.startsWith('rgba')) return color
  let c = color.substring(1)
  if (c.length === 3) {
    c = c.split('').map(ch => ch + ch).join('')
  }
  const r = parseInt(c.substring(0, 2), 16)
  const g = parseInt(c.substring(2, 4), 16)
  const b = parseInt(c.substring(4, 6), 16)
  if (isNaN(r) || isNaN(g) || isNaN(b)) return `rgba(78, 205, 196, ${alpha})`
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

// ============================================================
// 绘图主循环：清空画布 → 绘制图像 → 绘制所有标注区域 → 绘制分割预览
// ============================================================
function draw() {
  if (!ctx || !canvasRef.value) return
  const w = canvasRef.value.width
  const h = canvasRef.value.height
  ctx.clearRect(0, 0, w, h)

  ctx.save()
  ctx.translate(props.offsetX, props.offsetY)
  ctx.scale(props.scale, props.scale)

  if (image) {
    ctx.drawImage(image, 0, 0)
  } else if (videoFrameImage) {
    ctx.drawImage(videoFrameImage, 0, 0)
  }

  // 按列表顺序反向绘制：列表第1个(index=0)对应最顶层，最后绘制
  // 绘图模式下，不显示选中/悬浮高亮，避免干扰绘图
  const isDrawMode = props.interactionMode === 'draw'
  for (let i = props.regions.length - 1; i >= 0; i--) {
    const region = props.regions[i]
    if (region.visible === false) continue
    const isSelected = i === props.selectedRegionIndex || props.multiSelectedIndices.has(i)
    const isHovered = !isDrawMode && i === hoveredRegionIndex.value
    // 判断是否为临时标注区域（在regions末尾）
    const isTemp = props.tempRegionCount > 0 && i >= props.regions.length - props.tempRegionCount

    // 计算当前区域被悬浮的顶点索引
    let hoveredPointIndex = -1
    if (isHovered && hoveredPointInfo.value && hoveredPointInfo.value.regionIndex === i) {
      hoveredPointIndex = hoveredPointInfo.value.pointIndex
    }

    // 计算当前区域正在被编辑的顶点索引
    let editingPtIdx = -1
    if (!isDrawMode && isEditingPoint.value && editingRegionIndex.value === i) {
      editingPtIdx = editingPointIndex.value
    }

    // 临时标注区域使用半透明+虚线效果
    if (isTemp) {
      ctx.save()
      ctx.globalAlpha = 0.8
      ctx.setLineDash([6 / props.scale, 3 / props.scale])
    }
    drawRegion(region, false, isSelected, isHovered, hoveredPointIndex, editingPtIdx)
    if (isTemp) {
      ctx.setLineDash([])
      ctx.restore()
    }
  }

  if (currentRect.value) {
    drawRegion({type: 'rectangle', points: currentRect.value.points}, true, false, false, -1, -1)
  }

  if (currentPolygon.value.length > 0) {
    drawRegion({type: 'polygon', points: currentPolygon.value}, true, false, false, -1, -1)
    // 绘制从最后一个点到鼠标位置的预览线
    if (currentPolygon.value.length >= 1) {
      const lastPoint = currentPolygon.value[currentPolygon.value.length - 1]
      const style = getCategoryStyle({type: 'polygon', category: props.currentCategory}, true, false)
      ctx.beginPath()
      ctx.moveTo(lastPoint.x, lastPoint.y)
      ctx.lineTo(currentMousePos.value.x, currentMousePos.value.y)
      ctx.strokeStyle = style.strokeStyle
      ctx.lineWidth = style.lineWidth
      ctx.setLineDash([5 / props.scale, 5 / props.scale])
      ctx.stroke()
      ctx.setLineDash([])
    }
  }

  if (currentLinestrip.value.length > 0) {
    drawRegion({type: 'linestrip', points: currentLinestrip.value}, true, false, false, -1, -1)
    if (currentLinestrip.value.length >= 1) {
      const lastPoint = currentLinestrip.value[currentLinestrip.value.length - 1]
      const style = getCategoryStyle({type: 'linestrip', category: props.currentCategory}, true, false)
      ctx.beginPath()
      ctx.moveTo(lastPoint.x, lastPoint.y)
      ctx.lineTo(currentMousePos.value.x, currentMousePos.value.y)
      ctx.strokeStyle = style.strokeStyle
      ctx.lineWidth = style.lineWidth
      ctx.setLineDash([5 / props.scale, 5 / props.scale])
      ctx.stroke()
      ctx.setLineDash([])
    }
  }

  if (isSplitting.value) {
    const region = props.regions[splitRegionIndex.value]
    if (region) {
      const color = getCategoryStyle(region, false, false, 0.9).strokeStyle
      const allPoints = [splitStartPos.value, ...splitLine.value]
      ctx.globalAlpha = 0.7// 分割线透明度
      ctx.beginPath()
      ctx.moveTo(allPoints[0].x, allPoints[0].y)
      for (let i = 1; i < allPoints.length; i++) {
        ctx.lineTo(allPoints[i].x, allPoints[i].y)
      }
      ctx.lineTo(currentMousePos.value.x, currentMousePos.value.y)
      ctx.strokeStyle = color
      ctx.lineWidth = 3 / props.scale
      ctx.setLineDash([8 / props.scale, 4 / props.scale])
      ctx.stroke()
      ctx.setLineDash([])

      // 分割线已添加的顶点：白色填充 + 类别颜色描边
      for (const p of allPoints) {
        ctx.beginPath()
        ctx.arc(p.x, p.y, 2 / props.scale, 0, Math.PI * 2)
        ctx.fillStyle = pointFillStyle
        ctx.fill()
        ctx.strokeStyle = color
        ctx.lineWidth = 2 / props.scale
        ctx.stroke()
      }
      // 鼠标当前位置：白色填充 + 类别颜色描边
      // ctx.beginPath()
      // ctx.arc(currentMousePos.value.x, currentMousePos.value.y, 5 / props.scale, 0, Math.PI * 2)
      // ctx.fillStyle = '#fff'
      // ctx.fill()
      // ctx.strokeStyle = color
      // ctx.lineWidth = 2 / props.scale
      // ctx.stroke()

      // 绘制有向图流水动画：在多边形每条边上叠加深色阴影 + 白色虚线，确保在顶点上仍然可见
      if (region.type === 'polygon' && region.points.length >= 2) {
        ctx.save()
        ctx.lineCap = 'round'
        // 先绘制深色阴影描边，确保白色虚线在任何背景（包括顶点圆）上都可见
        ctx.globalAlpha = 0.6
        ctx.strokeStyle = '#333333'
        ctx.lineWidth = 3.5 / props.scale
        ctx.setLineDash([6 / props.scale, 18 / props.scale])
        ctx.lineDashOffset = -splitAnimOffset.value / props.scale
        ctx.beginPath()
        for (let i = 0; i < region.points.length; i++) {
          const p = region.points[i]
          if (i === 0) ctx.moveTo(p.x, p.y)
          else ctx.lineTo(p.x, p.y)
        }
        ctx.closePath()
        ctx.stroke()
        // 再绘制白色流水线
        ctx.globalAlpha = 1.0
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 2 / props.scale
        ctx.beginPath()
        for (let i = 0; i < region.points.length; i++) {
          const p = region.points[i]
          if (i === 0) ctx.moveTo(p.x, p.y)
          else ctx.lineTo(p.x, p.y)
        }
        ctx.closePath()
        ctx.stroke()
        ctx.setLineDash([])
        ctx.restore()
      }
    }
  }

  // 绘制AI预测的跟踪区域（任何子模式下都可见）
  drawAiRegions()
  // 仅AI交互模式下绘制AI点击点
  if (props.aiMode) {
    drawAiPoints()
  }

  ctx.restore()
}

function drawRegion(region, isCurrent, isSelected, isHovered, hoveredPointIndex, editingPtIdx) {
  const style = getCategoryStyle(region, isCurrent, isHovered)
  const categoryLineWidth = style.lineWidth * props.scale + 1.0// 顶点半径

  // 选中状态：加粗线条并加深填充
  ctx.strokeStyle = style.strokeStyle
  ctx.lineWidth = isSelected ? (style.lineWidth + 0.5 / props.scale) : style.lineWidth
  ctx.fillStyle = isSelected ? hexToRgba(style.strokeStyle, 0.35) : style.fillStyle

  if (region.type === 'rectangle') {
    // ========== 矩形框 ==========
    const [p1, p2] = region.points
    const x = Math.min(p1.x, p2.x)
    const y = Math.min(p1.y, p2.y)
    const w = Math.abs(p2.x - p1.x)
    const h = Math.abs(p2.y - p1.y)
    ctx.strokeRect(x, y, w, h)
    ctx.fillRect(x, y, w, h)

    // 悬浮或选中时，绘制四个角点（顶点）
    if (isSelected || isHovered) {
      const corners = [
        {x: p1.x, y: p1.y},
        {x: p2.x, y: p1.y},
        {x: p1.x, y: p2.y},
        {x: p2.x, y: p2.y}
      ]
      corners.forEach((p, idx) => {
        drawVertex(p, idx, categoryLineWidth, style, hoveredPointIndex, editingPtIdx)
      })
    }

    // 绘制类别标签
    if (!isCurrent && region.category) {
      drawCategoryLabel(x, y, region.category, style.strokeStyle)
    }
  } else if (region.type === 'polygon') {
    // ========== 多边形 ==========
    if (region.points.length < 2) return
    ctx.beginPath()
    ctx.moveTo(region.points[0].x, region.points[0].y)
    for (let i = 1; i < region.points.length; i++) {
      ctx.lineTo(region.points[i].x, region.points[i].y)
    }
    if (!isCurrent) ctx.closePath()
    ctx.stroke()
    ctx.fill()

    // 绘图中、选中或悬浮时绘制所有顶点
    if (isCurrent || isSelected || isHovered) {
      region.points.forEach((p, idx) => {
        drawVertex(p, idx, categoryLineWidth, style, hoveredPointIndex, editingPtIdx)
      })
    }

    // 绘制类别标签
    if (!isCurrent && region.category && region.points.length > 0) {
      const firstPoint = region.points[0]
      drawCategoryLabel(firstPoint.x, firstPoint.y, region.category, style.strokeStyle)
    }
  } else if (region.type === 'linestrip') {
    // ========== 多线段 ==========
    if (region.points.length < 2) return
    ctx.beginPath()
    ctx.moveTo(region.points[0].x, region.points[0].y)
    for (let i = 1; i < region.points.length; i++) {
      ctx.lineTo(region.points[i].x, region.points[i].y)
    }
    ctx.stroke()

    // 绘图中、选中或悬浮时绘制所有顶点
    if (isCurrent || isSelected || isHovered) {
      region.points.forEach((p, idx) => {
        drawVertex(p, idx, categoryLineWidth, style, hoveredPointIndex, editingPtIdx)
      })
    }

    // 绘制类别标签
    if (!isCurrent && region.category && region.points.length > 0) {
      const firstPoint = region.points[0]
      drawCategoryLabel(firstPoint.x, firstPoint.y, region.category, style.strokeStyle)
    }
  }
}

// 绘制单个顶点：根据悬浮/选中状态调整大小和颜色
// hoveredPointIndex: 当前鼠标悬浮的顶点索引，-1 表示无悬浮
// editingPtIdx: 当前正在编辑的顶点索引，-1 表示无编辑
function drawVertex(p, idx, baseRadius, style, hoveredPointIndex, editingPtIdx) {
  const isHoveredVertex = (idx === hoveredPointIndex)
  const isEditingVertex = (editingPtIdx >= 0 && idx === editingPtIdx)
  const isVertexSelected = isHoveredVertex || isEditingVertex

  // 基础半径使用类别线宽；悬浮或编辑时增大1px （鼠标悬停在顶点上时放大显示）
  const radius = (isVertexSelected ? (baseRadius + 2) : baseRadius) / props.scale

  ctx.beginPath()
  ctx.arc(p.x, p.y, radius, 0, Math.PI * 2)

  // 填充颜色：编辑中的顶点填白色突出显示，其余填白色
  if (isEditingVertex) {
    //ctx.fillStyle = '#7FFF00' //移动顶点中心的颜色
    ctx.fillStyle = 'rgb(255, 255, 255, 0.5)' //移动顶点中心的颜色
  } else {
    ctx.fillStyle = style.pointFillStyle
  }
  ctx.fill()

  // 描边使用类别颜色；编辑中的顶点加粗描边
  ctx.strokeStyle = style.pointStrokeStyle
  ctx.lineWidth = isEditingVertex ? 2 / props.scale : 2 / props.scale
  ctx.stroke()
}

function drawCategoryLabel(x, y, text, color) {
  const padding = 4 / props.scale
  const fontSize = 12 / props.scale
  ctx.font = `${fontSize}px sans-serif`
  const textMetrics = ctx.measureText(text)
  const textWidth = textMetrics.width
  const textHeight = fontSize

  const labelX = x
  const labelY = y - textHeight - padding * 2

  // 背景
  ctx.fillStyle = color
  ctx.fillRect(labelX, labelY, textWidth + padding * 2, textHeight + padding * 2)

  // 文字
  ctx.fillStyle = '#ffffff'
  ctx.fillText(text, labelX + padding, labelY + textHeight + padding / 2)
}

// ============================================================
// Mouse Events
// ============================================================
function drawAiPoints() {
  if (!props.aiPoints || props.aiPoints.length === 0) return
  const pointRadius = 6 / props.scale
  for (const pt of props.aiPoints) {
    ctx.beginPath()
    ctx.arc(pt.x, pt.y, pointRadius, 0, Math.PI * 2)
    if (pt.label === 1) {
      ctx.fillStyle = 'rgba(0, 255, 100, 0.85)'
      ctx.strokeStyle = '#00cc44'
    } else {
      ctx.fillStyle = 'rgba(255, 50, 50, 0.85)'
      ctx.strokeStyle = '#cc0000'
    }
    ctx.lineWidth = 2 / props.scale
    ctx.fill()
    ctx.stroke()

    if (pt.label === 1) {
      ctx.fillStyle = '#fff'
      ctx.font = `${10 / props.scale}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText('+', pt.x, pt.y)
    } else {
      ctx.fillStyle = '#fff'
      ctx.font = `${12 / props.scale}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText('−', pt.x, pt.y)
    }
  }
}

function drawAiRegions() {
  if (!props.aiRegions || props.aiRegions.length === 0) return
  for (const region of props.aiRegions) {
    if (!region.points || region.points.length < 2) continue

    const color = region.color || '#00ff88'
    ctx.strokeStyle = color
    ctx.lineWidth = 2.5 / props.scale
    ctx.fillStyle = hexToRgba(color, 0.2)
    ctx.setLineDash([])

    if (region.type === 'rectangle') {
      const xs = region.points.map(p => p.x)
      const ys = region.points.map(p => p.y)
      const x = Math.min(...xs)
      const y = Math.min(...ys)
      const w = Math.max(...xs) - x
      const h = Math.max(...ys) - y
      ctx.strokeRect(x, y, w, h)
      ctx.fillRect(x, y, w, h)
    } else {
      ctx.beginPath()
      ctx.moveTo(region.points[0].x, region.points[0].y)
      for (let i = 1; i < region.points.length; i++) {
        ctx.lineTo(region.points[i].x, region.points[i].y)
      }
      ctx.closePath()
      ctx.stroke()
      ctx.fill()
    }
  }
}
function onWheel(e) {
  const pos = getMousePos(e)
  const imagePos = toImagePos(pos.x, pos.y)
  const delta = e.deltaY > 0 ? 0.9 : 1.1
  let newScale = props.scale * delta
  newScale = Math.max(0.1, Math.min(10, newScale))

  const newOffsetX = pos.x - imagePos.x * newScale
  const newOffsetY = pos.y - imagePos.y * newScale

  emit('update:scale', newScale)
  emit('update:offsetX', newOffsetX)
  emit('update:offsetY', newOffsetY)
}

// ============================================================
// Drawing Helpers
// ============================================================
function beginTwoPointDrawing(imgPos) {
  emit('region-selected', -1)
  isDrawing.value = true
  drawStart.value = imgPos
  const shape = { type: 'rectangle', points: [imgPos, imgPos] }
  currentRect.value = shape
  updateCursor()
}

function finishTwoPointDrawing(imgPos) {
  isDrawing.value = false
  if (!currentRect.value) return
  currentRect.value.points[1] = imgPos
  const [p1, p2] = currentRect.value.points
  const isValid = Math.abs(p2.x - p1.x) > 5 && Math.abs(p2.y - p1.y) > 5
  if (isValid) emit('region-drawn', { ...currentRect.value })
  currentRect.value = null
  draw()
}

function cancelCurrentDrawing() {
  isDrawing.value = false
  currentRect.value = null
  currentPolygon.value = []
  currentLinestrip.value = []
  draw()
}

function cancelSplit() {
  isSplitting.value = false
  splitRegionIndex.value = -1
  splitStartPointIndex.value = -1
  splitLine.value = []
  stopSplitAnimation()
  draw()
}

function findPointOnRegion(region, imgPos, threshold = 10) {
  if (!region) return null
  const thresholdSquared = (threshold / props.scale) * (threshold / props.scale)
  let pointsToCheck
  if (region.type === 'rectangle') {
    const [p1, p2] = region.points
    pointsToCheck = [
      {x: p1.x, y: p1.y},
      {x: p2.x, y: p1.y},
      {x: p1.x, y: p2.y},
      {x: p2.x, y: p2.y}
    ]
  } else {
    pointsToCheck = region.points
  }
  for (let i = 0; i < pointsToCheck.length; i++) {
    const p = pointsToCheck[i]
    const dx = imgPos.x - p.x
    const dy = imgPos.y - p.y
    if (dx * dx + dy * dy <= thresholdSquared) {
      return i
    }
  }
  return null
}

function getRectCorner(region, cornerIndex) {
  const [p1, p2] = region.points
  const corners = [
    {x: p1.x, y: p1.y},
    {x: p2.x, y: p1.y},
    {x: p1.x, y: p2.y},
    {x: p2.x, y: p2.y}
  ]
  return corners[cornerIndex]
}

function onMouseDown(e) {
  if (e.button === 1) { // 鼠标中键 (button === 1)
    e.preventDefault()
    if (e.detail === 2) { // 鼠标双击中键 (detail === 2)
      fitToViewport(true)
      return
    }
    isPanning.value = true // 鼠标单次按下 → 平移模式
    dragStart.value = {x: e.clientX, y: e.clientY}
    updateCursor()
    return
  }

  // AI模式处理
  if (props.aiMode) {
    if (e.button === 0) { // 左键添加正样本点
      const pos = getMousePos(e)
      const imgPos = toImagePos(pos.x, pos.y)
      emit('ai-point-add', { x: Math.round(imgPos.x), y: Math.round(imgPos.y), label: 1 })
      return
    }
    if (e.button === 2) { // 右键添加负样本点
      const pos = getMousePos(e)
      const imgPos = toImagePos(pos.x, pos.y)
      emit('ai-point-add', { x: Math.round(imgPos.x), y: Math.round(imgPos.y), label: 0 })
      return
    }
    return
  }

  if (e.button !== 0) return
  const pos = getMousePos(e)

  if (props.tool === 'move' || e.altKey) {
    isDragging.value = true
    dragStart.value = pos
    updateCursor()
    return
  }

  // 根据交互模式执行不同操作
  if (props.interactionMode === 'draw') {
    if (props.tool === 'rectangle') {
      const imgPos = toImagePos(pos.x, pos.y)
      if (!isDrawing.value || !currentRect.value) {
        beginTwoPointDrawing(imgPos)
      } else {
        finishTwoPointDrawing(imgPos)
      }
      return
    } else if (props.tool === 'polygon' || props.tool === 'linestrip') {
      if (e.detail === 1) {
        const imgPos = toImagePos(pos.x, pos.y)
        const targetArray = props.tool === 'polygon' ? currentPolygon : currentLinestrip
        targetArray.value.push(imgPos)
        draw()
      }
      return
    }
  } else {
    // ===== 编辑模式 =====
    if (!props.allowGeometryEdit) {
      const targetIndex = getTargetIndex(pos)
      if (targetIndex >= 0) {
        if (e.ctrlKey || e.metaKey) {
          emit('region-multi-select', targetIndex)
        } else {
          emit('region-selected', targetIndex)
        }
      } else {
        emit('region-selected', -1)
      }
      updateCursor()
      return
    }

    if (isSplitting.value) {
      const imgPos = toImagePos(pos.x, pos.y)
      const region = props.regions[splitRegionIndex.value]
      if (region) {
        const clickedPoint = findPointOnRegion(region, imgPos)
        if (clickedPoint !== null && clickedPoint !== splitStartPointIndex.value) {
          emit('polygon-split', {
            regionIndex: splitRegionIndex.value,
            startPointIndex: splitStartPointIndex.value,
            endPointIndex: clickedPoint,
            splitLine: [...splitLine.value]
          })
          cancelSplit()
          return
        }
      }
      splitLine.value.push(imgPos)
      draw()
      return
    }

    if (e.shiftKey) {
      const hoveredPoint = findPointAtPos(pos)
      if (hoveredPoint && props.regions[hoveredPoint.regionIndex]) {
        const region = props.regions[hoveredPoint.regionIndex]
        if (region.type === 'polygon') {
          const pt = region.points[hoveredPoint.pointIndex]
          isSplitting.value = true
          splitRegionIndex.value = hoveredPoint.regionIndex
          splitStartPointIndex.value = hoveredPoint.pointIndex
          splitStartPos.value = { x: pt.x, y: pt.y }
          splitLine.value = []
          startSplitAnimation()
          draw()
          return
        }
      }

      // 未命中顶点时，检测是否靠近多边形/多线段的边，以便插入新顶点
      if (!hoveredPoint) {
        const imgPos = toImagePos(pos.x, pos.y)
        const edgeResult = findClosestEdge(imgPos)
        if (edgeResult) {
          emit('edge-add-point', edgeResult)
          // 立即进入新顶点的编辑模式，实现丝滑拖拽体验
          isEditingPoint.value = true
          editingRegionIndex.value = edgeResult.regionIndex
          editingPointIndex.value = edgeResult.segmentIndex + 1
          draw()
          return
        }
      }
    }

    const targetIndex = getTargetIndex(pos)
    if (targetIndex >= 0) {
      if (e.ctrlKey || e.metaKey) {
        const isSelected = props.selectedRegionIndex === targetIndex || props.multiSelectedIndices.has(targetIndex)
        if (isSelected) {
          const indices = []
          if (props.selectedRegionIndex >= 0) indices.push(props.selectedRegionIndex)
          for (const i of props.multiSelectedIndices) {
            if (i !== props.selectedRegionIndex) indices.push(i)
          }
          isMovingRegion.value = true
          movingRegionStart.value = toImagePos(pos.x, pos.y)
          movingRegionIndices.value = indices
          emit('region-edit-start', targetIndex)
          const map = {}
          for (const i of indices) {
            const r = props.regions[i]
            if (r) {
              map[i] = r.points.map(p => ({x: p.x, y: p.y}))
            }
          }
          movingRegionOriginalPointsMap.value = map
        } else {
          emit('region-multi-select', targetIndex)
        }
      } else {
        emit('region-selected', targetIndex)
        emit('region-edit-start', targetIndex)
        const clickedPoint = findPointAtPos(pos)
        if (clickedPoint && clickedPoint.regionIndex === targetIndex) {
          isEditingPoint.value = true
          editingRegionIndex.value = targetIndex
          editingPointIndex.value = clickedPoint.pointIndex
          editingPointOriginal.value = toImagePos(pos.x, pos.y)
        }
      }
    } else {
      emit('region-selected', -1)
    }
    updateCursor()
    return
  }
}

// ============================================================
// Hit Testing
// ============================================================
// 统一的命中检测：点 > 选中区域 > 普通区域，保证hover/点击/右键/双击一致
function getTargetIndex(pos) {
  const hoveredPoint = findPointAtPos(pos)
  if (hoveredPoint) return hoveredPoint.regionIndex
  const imgPos = toImagePos(pos.x, pos.y)
  if (props.selectedRegionIndex >= 0) {
    const selectedRegion = props.regions[props.selectedRegionIndex]
    if (selectedRegion && selectedRegion.visible !== false && isPointInRegion(selectedRegion, imgPos)) {
      return props.selectedRegionIndex
    }
  }
  return findRegionAtPos(pos)
}

function isPointInRegion(region, imgPos) {
  if (region.type === 'rectangle') {
    const [p1, p2] = region.points
    const x = Math.min(p1.x, p2.x)
    const y = Math.min(p1.y, p2.y)
    const w = Math.abs(p2.x - p1.x)
    const h = Math.abs(p2.y - p1.y)
    return imgPos.x >= x && imgPos.x <= x + w && imgPos.y >= y && imgPos.y <= y + h
  } else if (region.type === 'polygon') {
    return isPointInPolygon(imgPos, region.points)
  } else if (region.type === 'linestrip') {
    return isPointNearLine(imgPos, region.points)
  }
  return false
}

function findRegionAtPos(pos) {
  const imgPos = toImagePos(pos.x, pos.y)
  for (let i = 0; i < props.regions.length; i++) {
    const region = props.regions[i]
    if (region.visible === false) continue
    if (region.type === 'rectangle') {
      const [p1, p2] = region.points
      const x = Math.min(p1.x, p2.x)
      const y = Math.min(p1.y, p2.y)
      const w = Math.abs(p2.x - p1.x)
      const h = Math.abs(p2.y - p1.y)
      if (imgPos.x >= x && imgPos.x <= x + w && imgPos.y >= y && imgPos.y <= y + h) {
        return i
      }
    } else if (region.type === 'polygon') {
      if (isPointInPolygon(imgPos, region.points)) {
        return i
      }
    } else if (region.type === 'linestrip') {
      if (isPointNearLine(imgPos, region.points)) {
        return i
      }
    }
  }
  return -1
}

// 查找鼠标点击的坐标点，返回 {regionIndex, pointIndex}
function findPointAtPos(pos, threshold = 8) {
  const imgPos = toImagePos(pos.x, pos.y)
  const thresholdSquared = (threshold / props.scale) * (threshold / props.scale)

  // 优先检测选中或悬浮的区域
  const checkIndices = []
  if (props.selectedRegionIndex >= 0) checkIndices.push(props.selectedRegionIndex)
  if (hoveredRegionIndex.value >= 0 && hoveredRegionIndex.value !== props.selectedRegionIndex) {
    checkIndices.push(hoveredRegionIndex.value)
  }
  // 再检测其他区域
  for (let i = 0; i < props.regions.length; i++) {
    if (!checkIndices.includes(i)) checkIndices.push(i)
  }

  for (const regionIndex of checkIndices) {
    const region = props.regions[regionIndex]
    if (!region || region.visible === false) continue

    const pointsToCheck = region.type === 'rectangle'
      ? (() => {
          const [p1, p2] = region.points
          return [
            {x: p1.x, y: p1.y},
            {x: p2.x, y: p1.y},
            {x: p1.x, y: p2.y},
            {x: p2.x, y: p2.y}
          ]
        })()
      : region.points

    for (let pointIndex = 0; pointIndex < pointsToCheck.length; pointIndex++) {
      const p = pointsToCheck[pointIndex]
      const dx = imgPos.x - p.x
      const dy = imgPos.y - p.y
      if (dx * dx + dy * dy <= thresholdSquared) {
        return {regionIndex, pointIndex}
      }
    }
  }
  return null
}

// 更新矩形坐标点
function updateRectPoint(region, pointIndex, newPos) {
  const [p1, p2] = region.points
  let newP1 = {...p1}
  let newP2 = {...p2}

  switch (pointIndex) {
    case 0: // 左上角
      newP1 = newPos
      break
    case 1: // 右上角
      newP1 = {x: p1.x, y: newPos.y}
      newP2 = {x: newPos.x, y: p2.y}
      break
    case 2: // 左下角
      newP1 = {x: newPos.x, y: p1.y}
      newP2 = {x: p2.x, y: newPos.y}
      break
    case 3: // 右下角
      newP2 = newPos
      break
  }
  return [newP1, newP2]
}

function isPointInPolygon(point, polygon) {
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i].x, yi = polygon[i].y
    const xj = polygon[j].x, yj = polygon[j].y
    const intersect = ((yi > point.y) !== (yj > point.y))
        && (point.x < (xj - xi) * (point.y - yi) / (yj - yi) + xi)
    if (intersect) inside = !inside
  }
  return inside
}

function isPointNearLine(point, linePoints, threshold = 5) {
  for (let i = 0; i < linePoints.length - 1; i++) {
    if (isPointNearSegment(point, linePoints[i], linePoints[i + 1], threshold)) {
      return true
    }
  }
  return false
}

function isPointNearSegment(point, p1, p2, threshold = 5) {
  const A = point.x - p1.x
  const B = point.y - p1.y
  const C = p2.x - p1.x
  const D = p2.y - p1.y

  const dot = A * C + B * D
  const lenSq = C * C + D * D
  let param = -1

  if (lenSq !== 0) {
    param = dot / lenSq
  }

  let xx, yy

  if (param < 0) {
    xx = p1.x
    yy = p1.y
  } else if (param > 1) {
    xx = p2.x
    yy = p2.y
  } else {
    xx = p1.x + param * C
    yy = p1.y + param * D
  }

  const dx = point.x - xx
  const dy = point.y - yy
  const distance = Math.sqrt(dx * dx + dy * dy)

  return distance <= threshold
}

// 查找鼠标附近的多边形/多线段边，返回 {regionIndex, segmentIndex, insertPos}
// 仅对多边形和多线段生效，矩形框不参与
function findClosestEdge(imgPos, threshold = 6) {
  const thresholdSq = (threshold / props.scale) * (threshold / props.scale)
  let best = null
  let bestDist = Infinity

  for (let i = 0; i < props.regions.length; i++) {
    const region = props.regions[i]
    if (!region || region.type === 'rectangle' || region.points.length < 2) continue

    for (let j = 0; j < region.points.length; j++) {
      const p1 = region.points[j]
      const p2 = region.points[(j + 1) % region.points.length]

      const A = imgPos.x - p1.x
      const B = imgPos.y - p1.y
      const C = p2.x - p1.x
      const D = p2.y - p1.y
      const dot = A * C + B * D
      const lenSq = C * C + D * D
      if (lenSq === 0) continue
      let param = dot / lenSq
      if (param < 0) param = 0
      if (param > 1) param = 1
      const closestX = p1.x + param * C
      const closestY = p1.y + param * D
      const dx = imgPos.x - closestX
      const dy = imgPos.y - closestY
      const distSq = dx * dx + dy * dy

      if (distSq < thresholdSq && distSq < bestDist) {
        bestDist = distSq
        best = {
          regionIndex: i,
          segmentIndex: j,
          insertPos: { x: closestX, y: closestY }
        }
      }
    }
  }
  return best
}

function onMouseMove(e) {
  const pos = getMousePos(e)
  const imgPos = toImagePos(pos.x, pos.y)

  // 更新当前鼠标位置（用于多边形预览）
  currentMousePos.value = imgPos

  if (isDragging.value) {
    const dx = pos.x - dragStart.value.x
    const dy = pos.y - dragStart.value.y
    emit('update:offsetX', props.offsetX + dx)
    emit('update:offsetY', props.offsetY + dy)
    dragStart.value = pos
    return
  }

  if (isPanning.value) {
    const dx = e.clientX - dragStart.value.x
    const dy = e.clientY - dragStart.value.y
    emit('update:offsetX', props.offsetX + dx)
    emit('update:offsetY', props.offsetY + dy)
    dragStart.value = {x: e.clientX, y: e.clientY}
    return
  }

  if (isSplitting.value) {
    currentMousePos.value = toImagePos(pos.x, pos.y)
    // 分割模式下也需要检测悬浮顶点，以便 drawVertex 放大显示
    const hoveredPoint = findPointAtPos(pos)
    hoveredPointInfo.value = hoveredPoint
    if (hoveredPoint) {
      hoveredRegionIndex.value = hoveredPoint.regionIndex
    }
    draw()
    return
  }

  // 处理坐标点编辑
  if (isEditingPoint.value && editingRegionIndex.value >= 0) {
    const region = props.regions[editingRegionIndex.value]
    if (region) {
      if (region.type === 'rectangle') {
        region.points = updateRectPoint(region, editingPointIndex.value, imgPos)
      } else if (region.type === 'polygon' || region.type === 'linestrip') {
        region.points[editingPointIndex.value] = imgPos
      }
      emit('region-updated', {index: editingRegionIndex.value, region})
    }
    draw()
    return
  }

  // 处理区域移动
  if (isMovingRegion.value && movingRegionIndices.value.length > 0) {
    const dx = imgPos.x - movingRegionStart.value.x
    const dy = imgPos.y - movingRegionStart.value.y
    for (const i of movingRegionIndices.value) {
      const region = props.regions[i]
      if (region && movingRegionOriginalPointsMap.value[i]) {
        region.points = movingRegionOriginalPointsMap.value[i].map(p => clampToSource({
          x: p.x + dx,
          y: p.y + dy
        }))
        emit('region-updated', {index: i, region})
      }
    }
    draw()
    return
  }

  // 处理鼠标悬浮高亮和光标更新
  // 绘图模式下不显示悬浮高亮，避免干扰绘图
  if (props.interactionMode === 'edit' && !isDrawing.value && !isMovingRegion.value && !isEditingPoint.value) {
    const hoveredPoint = findPointAtPos(pos)
    const targetIndex = hoveredPoint ? hoveredPoint.regionIndex : getTargetIndex(pos)

    // 检测悬浮顶点是否发生变化（同一区域内不同顶点之间移动也要重绘）
    const oldPointIdx = hoveredPointInfo.value ? hoveredPointInfo.value.pointIndex : -1
    const newPointIdx = hoveredPoint ? hoveredPoint.pointIndex : -1
    hoveredPointInfo.value = hoveredPoint
    hoveredEdgeInfo.value = null

    if (targetIndex !== hoveredRegionIndex.value || oldPointIdx !== newPointIdx) {
      hoveredRegionIndex.value = targetIndex
      draw()
    }

    // Shift 按下时，优先检测顶点命中；未命中顶点则检测边命中，以便在边上插入顶点
    if (props.allowGeometryEdit && e.shiftKey && !hoveredPoint) {
      const imgPos = toImagePos(pos.x, pos.y)
      const edgeResult = findClosestEdge(imgPos)
      hoveredEdgeInfo.value = edgeResult
      updateCursor(!!edgeResult)
    } else {
      updateCursor(targetIndex >= 0 && hoveredPoint !== null)
    }
  } else if (props.interactionMode === 'draw') {
    hoveredPointInfo.value = null
    hoveredEdgeInfo.value = null
    updateCursor(false)
  }

  // 多边形绘图中：实时更新预览
  if (props.tool === 'polygon' && currentPolygon.value.length > 0) {
    draw()
    return
  }

  if (props.tool === 'linestrip' && currentLinestrip.value.length > 0) {
    draw()
    return
  }

  if (isDrawing.value && props.tool === 'rectangle' && currentRect.value) {
    currentRect.value.points[1] = imgPos
    draw()
  }
}

function onMouseUp(e) {
  if (isDragging.value) {
    isDragging.value = false
    updateCursor()
    return
  }

  if (isPanning.value) {
    isPanning.value = false
    updateCursor()
    return
  }

  if (isEditingPoint.value) {
    isEditingPoint.value = false
    editingRegionIndex.value = -1
    editingPointIndex.value = -1
    emit('region-edit-end')
    updateCursor()
    return
  }

  if (isMovingRegion.value) {
    isMovingRegion.value = false
    movingRegionIndices.value = []
    movingRegionOriginalPointsMap.value = {}
    emit('region-edit-end')
    updateCursor()
    return
  }

  // 矩形通过点击两次完成绘制，不在 mouseup 时处理
  updateCursor()
}

function onDoubleClick(e) {
  const pos = getMousePos(e)
  const clickedRegionIndex = getTargetIndex(pos)
  if (clickedRegionIndex >= 0) {
    if (props.tool === 'polygon' && currentPolygon.value.length > 0) {
      currentPolygon.value.pop()
      draw()
    } else if (props.tool === 'linestrip' && currentLinestrip.value.length > 0) {
      currentLinestrip.value.pop()
      draw()
    }
    emit('region-selected', clickedRegionIndex)
    emit('edit-region-category', clickedRegionIndex)
  }
}

function onRightClick(e) {
  if (props.aiMode) {
    return
  }
  if (isSplitting.value) {
    if (splitLine.value.length > 0) {
      splitLine.value.pop()
      draw()
    } else {
      cancelSplit()
    }
    return
  }
  if (props.tool === 'polygon' && currentPolygon.value.length >= 3) {
    emit('polygon-complete', {
      type: 'polygon',
      points: [...currentPolygon.value]
    })
    currentPolygon.value = []
    draw()
    return
  }
  if (props.tool === 'linestrip' && currentLinestrip.value.length >= 2) {
    emit('polygon-complete', {
      type: 'linestrip',
      points: [...currentLinestrip.value]
    })
    currentLinestrip.value = []
    draw()
    return
  }
  if (isDrawing.value || (props.tool === 'polygon' && currentPolygon.value.length > 0) || (props.tool === 'linestrip' && currentLinestrip.value.length > 0)) {
    return
  }
  const pos = getMousePos(e)
  const clickedRegionIndex = getTargetIndex(pos)
  emit('region-selected', clickedRegionIndex >= 0 ? clickedRegionIndex : -1)
  emit('region-context-menu', {
    index: clickedRegionIndex,
    x: e.clientX,
    y: e.clientY
  })
}

function onKeyDown(e) {
  if (e.key === 'Escape') {
    if (isSplitting.value) {
      e.preventDefault()
      cancelSplit()
      return
    }
  }
  if (e.key === 'w' || e.key === 'W' || e.key === 'Backspace') {
    // 编辑模式下鼠标悬停顶点 → 删除顶点（优先级最高）
    if (e.key === 'Backspace' && props.allowGeometryEdit && props.interactionMode === 'edit' && hoveredPointInfo.value) {
      e.preventDefault()
      e.stopPropagation()
      emit('point-delete', {
        regionIndex: hoveredPointInfo.value.regionIndex,
        pointIndex: hoveredPointInfo.value.pointIndex
      })
      return
    }
    // 否则：撤销上一个点（绘图/分割/AI模式时）
    e.preventDefault()
    undoLastPoint()
  }
}

function undoLastPoint() {
  if (isSplitting.value) {
    if (splitLine.value.length > 0) {
      splitLine.value.pop()
      draw()
    } else {
      cancelSplit()
    }
    return
  }
  // AI 模式下撤销最后一个样本点
  if (props.aiMode && props.aiPoints.length > 0) {
    emit('ai-point-undo')
    return
  }
  if (props.tool === 'polygon' && currentPolygon.value.length > 0) {
    currentPolygon.value.pop()
    draw()
  } else if (props.tool === 'linestrip' && currentLinestrip.value.length > 0) {
    currentLinestrip.value.pop()
    draw()
  } else if (isDrawing.value) {
    cancelCurrentDrawing()
  }
}

// 更新鼠标光标
function updateCursor(isOverPoint = false) {
  if (!containerRef.value) return
  if (isPanning.value) {
    // 平移中
    containerRef.value.style.cursor = 'move'
    return
  }
  // AI模式下，始终显示 crosshair
  if (props.aiMode) {
    containerRef.value.style.cursor = 'crosshair'
    return
  }
  // 绘图模式下，始终显示 crosshair
  if (props.interactionMode === 'draw') {
    containerRef.value.style.cursor = 'crosshair'
    return
  }

  if (isSplitting.value) {
    containerRef.value.style.cursor = 'crosshair'
  } else if (isEditingPoint.value) {
    containerRef.value.style.cursor = 'pointer'
  } else if (isMovingRegion.value || isDragging.value) {
    containerRef.value.style.cursor = 'move'
  } else if (isOverPoint) {
    containerRef.value.style.cursor = 'pointer'
  } else if (hoveredRegionIndex.value >= 0) {
    containerRef.value.style.cursor = 'grabbing'
  } else if (isDrawing.value) {
    // 绘图中
    containerRef.value.style.cursor = 'crosshair'
  } else {
    // 默认
    containerRef.value.style.cursor = 'grab'
  }
}

onMounted(() => {
  if (canvasRef.value) {
    ctx = canvasRef.value.getContext('2d')
  }
  if (props.videoFrame) {
    loadVideoFrame()
  } else {
    loadImage()
  }
  fitToViewport(true)
  window.addEventListener('resize', resizeCanvas)
  if (containerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      resizeCanvas()
    })
    resizeObserver.observe(containerRef.value)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCanvas)
  stopSplitAnimation()
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
})

// ============================================================
// Watchers
// ============================================================
watch(() => props.imageUrl, (val) => {
  if (val) {
    image = null
    videoFrameImage = null
    lastAutoFitTransform = null
    loadImage()
  }
})
watch(() => props.videoFrame, (val) => {
  if (val) {
    image = null
    if (props.autoFitMode === 'always') {
      lastAutoFitTransform = null
    }
    loadVideoFrame()
  }
})
watch(() => props.interactionMode, () => {
  updateCursor(false)
  if (props.interactionMode === 'draw') {
    hoveredRegionIndex.value = -1
    draw()
  }
})
watch(() => props.regions, draw, {deep: true})
watch(() => props.scale, draw)
watch(() => props.offsetX, draw)
watch(() => props.offsetY, draw)
watch(() => props.selectedRegionIndex, draw)
watch(() => props.categories, draw, {deep: true})
watch(() => props.aiMode, () => { updateCursor(); draw() })
watch(() => props.aiPoints, draw, {deep: true})
watch(() => props.aiRegions, draw, {deep: true})

function completeCurrentDrawing() {
  if (props.tool === 'rectangle' && isDrawing.value && currentRect.value) {
    // 以当前鼠标位置（onMouseMove 持续更新的 points[1]）作为矩形框终点完成绘制
    finishTwoPointDrawing(currentRect.value.points[1])
  } else if (props.tool === 'polygon' && currentPolygon.value.length >= 3) {
    emit('polygon-complete', {
      type: 'polygon',
      points: [...currentPolygon.value]
    })
    currentPolygon.value = []
    draw()
  } else if (props.tool === 'linestrip' && currentLinestrip.value.length >= 2) {
    emit('polygon-complete', {
      type: 'linestrip',
      points: [...currentLinestrip.value]
    })
    currentLinestrip.value = []
    draw()
  }
}

function isInDrawing() {
  return isDrawing.value || currentPolygon.value.length > 0 || currentLinestrip.value.length > 0
}

defineExpose({
  completeCurrentDrawing,
  cancelCurrentDrawing,
  isInDrawing,
  isSplitting,
  undoLastPoint,
  draw,
  getSourceSize
})
</script>

<style scoped>
.annotation-canvas-container {
  width: 100%;
  height: 100%;
  overflow: hidden;
  position: relative;
  background-color: #DCDCDC;
  cursor: crosshair;
  outline: none;
}

.annotation-canvas {
  display: block;
  width: 100%;
  height: 100%;
  outline: none;
}
</style>
