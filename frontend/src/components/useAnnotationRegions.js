import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { generateRegionId } from './useAnnotationCore.js'

// ============================================================
// useAnnotationRegions - region operations, context menus, history, clipboard, drag-drop
// ============================================================
export function useAnnotationRegions(core) {
  const {
    regions,
    selectedRegionIndex,
    multiSelectedIndices,
    regionClipboard,
    interactionMode,
    annotationData,
    currentMessages,
    ensureRegionMessages,
    syncAnnotationsFromRegions,
    isVideoItem,
    getRegionByCanvasIndex: _getRegionByCanvasIndex,
    removeRegionByCanvasIndex: _removeRegionByCanvasIndex
  } = core

  const MAX_HISTORY = 50

  // -- History --
  const historyStack = ref([])
  const historyIndex = ref(-1)

  // -- Context Menu State --
  const regionContextMenuIndex = ref(-1)
  const regionContextMenuVisible = ref(false)
  const regionContextMenuPosition = ref({ x: 0, y: 0 })
  const regionMenuRef = ref(null)

  const contextMenuCategory = ref(null)
  const contextMenuVisible = ref(false)
  const contextMenuPosition = ref({ x: 0, y: 0 })
  const categoryMenuRef = ref(null)

  // -- Region Edit Dialog --
  const editRegionCategoryDialogVisible = ref(false)
  const editingRegionIndex = ref(-1)
  const editingRegionCategory = ref('')
  // 弹窗位置：跟随鼠标就近显示
  const editRegionCategoryDialogPosition = ref({ x: 0, y: 0 })
  let lastPointerX = 0
  let lastPointerY = 0
  function trackPointerPosition(e) {
    lastPointerX = e.clientX
    lastPointerY = e.clientY
  }
  function positionEditRegionCategoryDialog() {
    const margin = 8
    const dialogWidth = 400
    const dialogHeight = 240
    const maxX = Math.max(margin, window.innerWidth - dialogWidth - margin)
    const maxY = Math.max(margin, window.innerHeight - dialogHeight - margin)
    editRegionCategoryDialogPosition.value = {
      x: Math.min(Math.max(margin, lastPointerX + 12), maxX),
      y: Math.min(Math.max(margin, lastPointerY + 12), maxY)
    }
  }
  onMounted(() => {
    window.addEventListener('mousemove', trackPointerPosition, { passive: true })
  })
  onUnmounted(() => {
    window.removeEventListener('mousemove', trackPointerPosition)
  })

  // -- Drag & Drop --
  const dragIndex = ref(-1)
  const dragOverIndex = ref(-1)

  // -- Computed --
  const hasRegionSelected = computed(() =>
    selectedRegionIndex.value >= 0 || multiSelectedIndices.value.size > 0
  )
  const hasClipboard = computed(() =>
    regionClipboard.value && regionClipboard.value.length > 0
  )

  // ============================================================
  // Helper - get region by canvas index (to be injected from video module)
  // ============================================================
  let getRegionByCanvasIndex = (idx) => {
    if (_getRegionByCanvasIndex) return _getRegionByCanvasIndex(idx)
    return regions.value[idx]
  }
  let removeRegionByCanvasIndex = (idx) => {
    if (_removeRegionByCanvasIndex) {
      _removeRegionByCanvasIndex(idx)
    } else {
      regions.value.splice(idx, 1)
    }
  }

  function setCanvasRegionHelpers(getFn, removeFn) {
    getRegionByCanvasIndex = getFn
    removeRegionByCanvasIndex = removeFn
  }

  // ============================================================
  // Context Menu Helpers
  // ============================================================
  function adjustContextMenuPosition(menuEl, position) {
    if (!menuEl) return
    const rect = menuEl.getBoundingClientRect()
    const margin = 10
    let { x, y } = position
    if (rect.bottom > window.innerHeight) {
      y = Math.max(0, window.innerHeight - rect.height - margin)
    }
    if (rect.right > window.innerWidth) {
      x = Math.max(0, window.innerWidth - rect.width - margin)
    }
    return { x, y }
  }

  function closeAllContextMenus() {
    contextMenuVisible.value = false
    contextMenuCategory.value = null
    regionContextMenuVisible.value = false
    regionContextMenuIndex.value = -1
  }

  // ============================================================
  // Category Context Menu
  // ============================================================
  function openContextMenu(e, cat) {
    e.preventDefault()
    contextMenuCategory.value = cat
    contextMenuPosition.value = { x: e.clientX, y: e.clientY }
    contextMenuVisible.value = true
    nextTick(() => {
      const adjusted = adjustContextMenuPosition(categoryMenuRef.value, contextMenuPosition.value)
      if (adjusted) contextMenuPosition.value = adjusted
    })
  }

  function closeContextMenu() {
    contextMenuVisible.value = false
    contextMenuCategory.value = null
  }

  function allCategoryRegionsHidden(catName) {
    const catRegions = regions.value.filter(r => r.category === catName)
    if (catRegions.length === 0) return false
    return catRegions.every(r => r.visible === false)
  }

  function toggleCategoryVisible(opts = {}) {
    const { categories, persistFn } = opts
    if (!contextMenuCategory.value) return
    const catName = contextMenuCategory.value.name

    // 在 categories 列表中切换 hidden 状态
    let targetVisible = !allCategoryRegionsHidden(catName)
    if (categories) {
      const cat = categories.value.find(c => c.name === catName)
      if (cat) {
        cat.hidden = !cat.hidden
        targetVisible = !cat.hidden
      }
    }

    // 同步所有匹配区域的 visible
    regions.value.forEach(region => {
      if (region.category === catName) {
        region.visible = targetVisible
      }
    })
    syncAnnotationsFromRegions()
    closeContextMenu()

    // 持久化类别 hidden 状态
    if (persistFn) persistFn()
  }

  function editContextMenuCategory(onEdit) {
    if (contextMenuCategory.value && onEdit) {
      onEdit(contextMenuCategory.value)
    }
    closeContextMenu()
  }

  async function deleteContextMenuCategory(opts = {}) {
    const { pushHistory, categories, lastSelectedCategory, onAfter } = opts
    if (!contextMenuCategory.value) return

    try {
      await ElMessageBox.confirm(
        `确定删除类别"${contextMenuCategory.value.name}"吗？该类别的所有标注数据也将被删除。`,
        '删除确认',
        { confirmButtonText: '确定删除', cancelButtonText: '取消', type: 'warning' }
      )

      const catToDelete = contextMenuCategory.value
      const catNameToDelete = catToDelete.name

      if (categories) {
        const index = categories.value.findIndex(c => c.id === catToDelete.id)
        if (index !== -1) categories.value.splice(index, 1)
      }

      if (pushHistory) pushHistory()
      const regionsToDelete = []
      regions.value.forEach((region, idx) => {
        if (region.category === catNameToDelete) regionsToDelete.push(idx)
      })
      for (let i = regionsToDelete.length - 1; i >= 0; i--) {
        regions.value.splice(regionsToDelete[i], 1)
      }

      if (lastSelectedCategory && lastSelectedCategory.value === catNameToDelete) {
        lastSelectedCategory.value = (categories && categories.value.length > 0) ? categories.value[0].name : ''
      }

      ElMessage.success('类别及其标注已删除')
      if (onAfter) onAfter()
    } catch { /* cancel */ }

    closeContextMenu()
  }

  // ============================================================
  // Region Context Menu
  // ============================================================
  function openRegionContextMenu(e, index) {
    e.preventDefault()
    selectRegion(index)
    regionContextMenuIndex.value = index
    regionContextMenuPosition.value = { x: e.clientX, y: e.clientY }
    regionContextMenuVisible.value = true
    nextTick(() => {
      const adjusted = adjustContextMenuPosition(regionMenuRef.value, regionContextMenuPosition.value)
      if (adjusted) regionContextMenuPosition.value = adjusted
    })
  }

  function openRegionContextMenuOnEmpty(e) {
    e.preventDefault()
    selectedRegionIndex.value = -1
    multiSelectedIndices.value = new Set()
    regionContextMenuIndex.value = -1
    regionContextMenuPosition.value = { x: e.clientX, y: e.clientY }
    regionContextMenuVisible.value = true
    nextTick(() => {
      const adjusted = adjustContextMenuPosition(regionMenuRef.value, regionContextMenuPosition.value)
      if (adjusted) regionContextMenuPosition.value = adjusted
    })
  }

  function onRegionContextMenu({ index, x, y }) {
    selectedRegionIndex.value = index
    multiSelectedIndices.value = new Set()
    regionContextMenuIndex.value = index
    regionContextMenuPosition.value = { x, y }
    regionContextMenuVisible.value = true
    nextTick(() => {
      const adjusted = adjustContextMenuPosition(regionMenuRef.value, regionContextMenuPosition.value)
      if (adjusted) regionContextMenuPosition.value = adjusted
    })
  }

  function closeRegionContextMenu() {
    regionContextMenuVisible.value = false
    regionContextMenuIndex.value = -1
  }

  function toggleRegionVisible() {
    if (regionContextMenuIndex.value < 0) return
    const region = getRegionByCanvasIndex(regionContextMenuIndex.value)
    if (!region) return
    region.visible = region.visible === false ? true : false
    syncAnnotationsFromRegions()
    closeRegionContextMenu()
  }

  async function deleteRegionContextMenu(pushHistoryFn) {
    if (regionContextMenuIndex.value < 0) return
    try {
      await ElMessageBox.confirm('确定删除该标注吗？', '删除确认', {
        confirmButtonText: '确定删除', cancelButtonText: '取消', type: 'warning'
      })
      if (pushHistoryFn) pushHistoryFn()
      removeRegionByCanvasIndex(regionContextMenuIndex.value)
      syncAnnotationsFromRegions()
      selectedRegionIndex.value = -1
      multiSelectedIndices.value = new Set()
      ElMessage.success('标注已删除')
    } catch { /* cancel */ }
    closeRegionContextMenu()
  }

  // ============================================================
  // Region Selection
  // ============================================================
  function onRegionSelected(index) {
    selectedRegionIndex.value = index
    multiSelectedIndices.value = new Set()
  }

  function selectRegion(index) {
    selectedRegionIndex.value = index
    multiSelectedIndices.value = new Set()
    if (interactionMode.value === 'draw') {
      interactionMode.value = 'edit'
    }
  }

  function onRegionListClick(e, index) {
    if (e.ctrlKey || e.metaKey) {
      onRegionMultiSelect(index)
    } else {
      selectRegion(index)
    }
  }

  function onRegionMultiSelect(index) {
    const newSet = new Set(multiSelectedIndices.value)
    if (selectedRegionIndex.value >= 0) {
      newSet.add(selectedRegionIndex.value)
    }
    if (newSet.has(index)) {
      newSet.delete(index)
    } else {
      newSet.add(index)
    }
    multiSelectedIndices.value = newSet
    selectedRegionIndex.value = -1
  }

  function getSelectedRegionIndices() {
    const indices = [...multiSelectedIndices.value]
    if (selectedRegionIndex.value >= 0 && !multiSelectedIndices.value.has(selectedRegionIndex.value)) {
      indices.push(selectedRegionIndex.value)
    }
    return indices.sort((a, b) => a - b)
  }

  // ============================================================
  // History (Undo / Redo)
  // ============================================================
  function pushHistory() {
    const snapshot = JSON.parse(JSON.stringify(regions.value))
    if (historyIndex.value < historyStack.value.length - 1) {
      historyStack.value = historyStack.value.slice(0, historyIndex.value + 1)
    }
    historyStack.value.push(snapshot)
    if (historyStack.value.length > MAX_HISTORY) {
      historyStack.value.shift()
    }
    historyIndex.value = historyStack.value.length - 1
  }

  function initHistory(snapshot) {
    historyStack.value = [snapshot]
    historyIndex.value = 0
  }

  function undo() {
    if (historyIndex.value <= 0) {
      ElMessage.info('没有可撤销的操作')
      return
    }
    historyIndex.value--
    regions.value = JSON.parse(JSON.stringify(historyStack.value[historyIndex.value]))
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = -1
    multiSelectedIndices.value = new Set()
    ElMessage.info('已撤销')
  }

  function redo() {
    if (historyIndex.value >= historyStack.value.length - 1) {
      ElMessage.info('没有可恢复的操作')
      return
    }
    historyIndex.value++
    regions.value = JSON.parse(JSON.stringify(historyStack.value[historyIndex.value]))
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = -1
    multiSelectedIndices.value = new Set()
    ElMessage.info('已恢复')
  }

  function onRegionEditEnd() {
    pushHistory()
    syncAnnotationsFromRegions()
  }

  // ============================================================
  // Region CRUD
  // ============================================================
  function addNewRegion(region, lastSelectedCategory, getCategoryByName) {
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

    // Default: add to regions (image mode); video module overrides via inject
    regions.value.unshift(region)
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = 0
    pushHistory()
  }

  function removeRegion(index) {
    regions.value.splice(index, 1)
    syncAnnotationsFromRegions()
    if (selectedRegionIndex.value === index) {
      selectedRegionIndex.value = -1
    } else if (selectedRegionIndex.value > index) {
      selectedRegionIndex.value--
    }
  }

  function moveRegionToTop(index) {
    if (index <= 0 || index >= regions.value.length) return
    const region = regions.value.splice(index, 1)[0]
    regions.value.unshift(region)
    syncAnnotationsFromRegions()
    if (selectedRegionIndex.value === index) {
      selectedRegionIndex.value = 0
    } else if (selectedRegionIndex.value < index) {
      selectedRegionIndex.value++
    }
    pushHistory()
    ElMessage.success('已置顶')
  }

  // ============================================================
  // Clipboard (Copy / Paste)
  // ============================================================
  function copySelectedRegions() {
    const indices = getSelectedRegionIndices()
    if (indices.length === 0) {
      ElMessage.warning('请先选中目标')
      return
    }
    regionClipboard.value = indices.map(i => {
      const region = getRegionByCanvasIndex(i)
      return JSON.parse(JSON.stringify(region))
    })
    ElMessage.success(`已复制 ${indices.length} 个目标`)
  }

  function pasteRegions() {
    if (!regionClipboard.value || regionClipboard.value.length === 0) {
      ElMessage.warning('剪贴板为空')
      return
    }
    regionClipboard.value.forEach((cloned) => {
      const region = JSON.parse(JSON.stringify(cloned))
      region.id = generateRegionId()
      regions.value.unshift(region)
    })
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = 0
    multiSelectedIndices.value = new Set()
    pushHistory()
    ElMessage.success(`已粘贴 ${regionClipboard.value.length} 个目标`)
  }

  function deleteSelectedRegion() {
    const indices = getSelectedRegionIndices()
    if (indices.length === 0) return
    if (indices.length > 1) {
      ElMessage.info(`共删除 ${indices.length} 个目标`)
    }
    indices.sort((a, b) => b - a).forEach(i => removeRegionByCanvasIndex(i))
    syncAnnotationsFromRegions()
    selectedRegionIndex.value = -1
    multiSelectedIndices.value = new Set()
    pushHistory()
  }

  // ============================================================
  // Drag & Drop
  // ============================================================
  function onDragStart(e, index) {
    dragIndex.value = index
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', String(index))
  }

  function onDragOver(e, index) {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    dragOverIndex.value = index
  }

  function onDrop(e, index) {
    e.preventDefault()
    const fromIndex = Number(e.dataTransfer.getData('text/plain'))
    if (fromIndex === index || fromIndex < 0 || fromIndex >= regions.value.length) {
      dragIndex.value = -1
      dragOverIndex.value = -1
      return
    }
    const region = regions.value.splice(fromIndex, 1)[0]
    regions.value.splice(index, 0, region)

    if (selectedRegionIndex.value === fromIndex) {
      selectedRegionIndex.value = index
    } else if (fromIndex < index && selectedRegionIndex.value > fromIndex && selectedRegionIndex.value <= index) {
      selectedRegionIndex.value--
    } else if (fromIndex > index && selectedRegionIndex.value >= index && selectedRegionIndex.value < fromIndex) {
      selectedRegionIndex.value++
    }

    dragIndex.value = -1
    dragOverIndex.value = -1
    syncAnnotationsFromRegions()
    pushHistory()
  }

  function onDragEnd() {
    dragIndex.value = -1
    dragOverIndex.value = -1
  }

  // ============================================================
  // Point / Polygon Operations
  // ============================================================
  function onPointDelete({ regionIndex, pointIndex }) {
    const region = getRegionByCanvasIndex(regionIndex)
    if (!region) return
    const minPoints = region.type === 'polygon' ? 3 : 2
    if (region.type === 'rectangle' || region.points.length <= minPoints) {
      removeRegionByCanvasIndex(regionIndex)
      syncAnnotationsFromRegions()
      pushHistory()
    } else {
      region.points.splice(pointIndex, 1)
      syncAnnotationsFromRegions()
      pushHistory()
    }
  }

  function onPolygonSplit({ regionIndex, startPointIndex, endPointIndex, splitLine }) {
    const region = getRegionByCanvasIndex(regionIndex)
    if (!region) return
    const points = region.points
    const n = points.length
    if (n < 3 || startPointIndex === endPointIndex) return

    // 沿有向图规则：保留顺着箭头方向(p[i] → p[i+1])的多边形
    // pathB: 从 endPoint 沿递增索引方向走到 startPoint（不包含 startPoint），
    //        所有边均沿 p[i]→p[i+1] 正向
    // 用 splitLine 替代原多边形中 startPoint→endPoint 之间的路径
    const pathB = []
    for (let i = endPointIndex; i !== startPointIndex; i = (i + 1) % n) {
      pathB.push({ x: points[i].x, y: points[i].y })
    }

    const newPoints = [points[startPointIndex], ...splitLine, ...pathB]
    if (newPoints.length < 3) {
      ElMessage.warning('分割后顶点数不足3个，无法构成多边形')
      return
    }

    region.points = newPoints
    syncAnnotationsFromRegions()
    pushHistory()
  }

  function onEdgeAddPoint({ regionIndex, segmentIndex, insertPos }) {
    const region = getRegionByCanvasIndex(regionIndex)
    if (!region) return
    region.points.splice(segmentIndex + 1, 0, { x: insertPos.x, y: insertPos.y })
    selectedRegionIndex.value = regionIndex
    multiSelectedIndices.value = new Set()
    syncAnnotationsFromRegions()
    pushHistory()
  }

  // ============================================================
  // Region Edit Category
  // ============================================================
  function openEditRegionCategory(index) {
    const region = getRegionByCanvasIndex(index)
    if (!region) return
    editingRegionIndex.value = index
    editingRegionCategory.value = region.category || ''
    positionEditRegionCategoryDialog(lastPointerX, lastPointerY)
    editRegionCategoryDialogVisible.value = true
  }

  function confirmEditRegionCategory(getCategoryByName, getAutoColor) {
    if (!editingRegionCategory.value || !editingRegionCategory.value.trim()) {
      ElMessage.warning('类别名称不能为空')
      return
    }

    const categoryName = editingRegionCategory.value.trim()
    const region = getRegionByCanvasIndex(editingRegionIndex.value)

    if (region) {
      let category = getCategoryByName(categoryName)
      if (!category) {
        category = {
          id: generateRegionId(),
          name: categoryName,
          color: getAutoColor(),
          lineWidth: 2
        }
        // Note: caller must push to categories array if needed
      }

      region.category = categoryName
      region.color = category.color
      region.lineWidth = category.lineWidth
      syncAnnotationsFromRegions()
      pushHistory()
      ElMessage.success('标注类别已更新')
    }

    editRegionCategoryDialogVisible.value = false
    editingRegionIndex.value = -1
    editingRegionCategory.value = ''
  }

  // ============================================================
  // Clear / Delete
  // ============================================================
  async function handleClearOrDelete(clearAllFn) {
    if (selectedRegionIndex.value >= 0 || multiSelectedIndices.value.size > 0) {
      deleteSelectedRegion()
      return
    }
    if (clearAllFn) await clearAllFn()
  }

  function onImageLoaded({ width, height }) {
    annotationData.value.imageWidth = width
    annotationData.value.imageHeight = height
  }

  function cancelCurrentDrawing(canvasRef) {
    canvasRef?.cancelCurrentDrawing()
  }

  function onFooterComplete(canvasRef, opts = {}) {
    const { isVideoItem: videoCheck, confirmTempRegions } = opts
    if (videoCheck && videoCheck()) {
      canvasRef?.completeCurrentDrawing()
      if (confirmTempRegions) confirmTempRegions()
      return
    }
    canvasRef?.completeCurrentDrawing()
  }

  return {
    // State
    historyStack, historyIndex,
    regionContextMenuIndex, regionContextMenuVisible, regionContextMenuPosition,
    regionMenuRef,
    contextMenuCategory, contextMenuVisible, contextMenuPosition, categoryMenuRef,
    editRegionCategoryDialogVisible, editingRegionIndex, editingRegionCategory,
    editRegionCategoryDialogPosition, positionEditRegionCategoryDialog,
    dragIndex, dragOverIndex,
    hasRegionSelected, hasClipboard,
    // Helpers
    setCanvasRegionHelpers,
    closeAllContextMenus,
    // Context menu (category)
    openContextMenu, closeContextMenu, toggleCategoryVisible,
    editContextMenuCategory, deleteContextMenuCategory, allCategoryRegionsHidden,
    // Context menu (region)
    openRegionContextMenu, openRegionContextMenuOnEmpty, onRegionContextMenu,
    closeRegionContextMenu, toggleRegionVisible, deleteRegionContextMenu,
    // Selection
    onRegionSelected, selectRegion, onRegionListClick, onRegionMultiSelect,
    getSelectedRegionIndices,
    // History
    pushHistory, initHistory, undo, redo, onRegionEditEnd,
    // Region CRUD
    addNewRegion, removeRegion, moveRegionToTop,
    // Clipboard
    copySelectedRegions, pasteRegions, deleteSelectedRegion,
    // Drag & Drop
    onDragStart, onDragOver, onDrop, onDragEnd,
    // Point / Polygon
    onPointDelete, onPolygonSplit, onEdgeAddPoint,
    // Region Edit
    openEditRegionCategory, confirmEditRegionCategory,
    // Actions
    handleClearOrDelete, onImageLoaded, cancelCurrentDrawing, onFooterComplete
  }
}
