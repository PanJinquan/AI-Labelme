import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { saveAnnotationSettings, saveTaskCategories } from '../api/annotation.js'
import { colorPool } from '../utils/constants.js'
import { generateCategoryId } from './useAnnotationCore.js'

// ============================================================
// Tool options (static)
// ============================================================
import rectangleIcon from '../assets/rectangle.png'
import polygonIcon from '../assets/polygon.png'
import linestripIcon from '../assets/linestrip.png'

export const toolOptions = [
  { value: 'rectangle', label: '矩形框', icon: rectangleIcon },
  { value: 'polygon', label: '多边形', icon: polygonIcon },
  { value: 'linestrip', label: '多线段', icon: linestripIcon }
]

export const regionTypeIconMap = {
  rectangle: rectangleIcon,
  linestrip: linestripIcon,
  polygon: polygonIcon
}

// ============================================================
// useAnnotationCategories
// ============================================================
export function useAnnotationCategories(core) {
  const {
    regions,
    currentTool,
    interactionMode,
    taskId
  } = core

  // -- Category State --
  const categories = ref([])
  const lastSelectedCategory = ref('')

  // Category selection dialog
  const categoryDialogVisible = ref(false)
  const selectedCategoryName = ref('')
  const newCategoryColor = ref('')
  const newCategoryLineWidth = ref(2)
  const pendingTool = ref('')

  // Edit category dialog
  const editCategoryDialogVisible = ref(false)
  const editingCategory = ref({ id: '', name: '', color: '', lineWidth: 2 })
  // 弹窗位置：跟随鼠标就近显示
  const editCategoryDialogPosition = ref({ x: 0, y: 0 })
  let lastPointerX = 0
  let lastPointerY = 0
  function trackPointerPosition(e) {
    lastPointerX = e.clientX
    lastPointerY = e.clientY
  }
  function positionEditCategoryDialog() {
    const margin = 8
    const dialogWidth = 400
    const dialogHeight = 340
    const maxX = Math.max(margin, window.innerWidth - dialogWidth - margin)
    const maxY = Math.max(margin, window.innerHeight - dialogHeight - margin)
    editCategoryDialogPosition.value = {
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

  // Import template
  const importTemplateDialogVisible = ref(false)
  const availableTemplates = ref([])
  const selectedTemplateIds = ref([])
  const importSelectAll = ref(false)
  const importSelectIndeterminate = ref(false)

  // Save template
  const saveTemplateDialogVisible = ref(false)
  const newTemplateName = ref('')

  // ============================================================
  // Helpers
  // ============================================================
  function getAutoColor() {
    const usedColors = categories.value.map(c => c.color)
    for (const color of colorPool) {
      if (!usedColors.includes(color)) {
        return color
      }
    }
    const r = Math.floor(Math.random() * 200 + 55)
    const g = Math.floor(Math.random() * 200 + 55)
    const b = Math.floor(Math.random() * 200 + 55)
    return `rgb(${r}, ${g}, ${b})`
  }

  function getCategoryByName(name) {
    return categories.value.find(c => c.name === name)
  }

  function getCategoryColor(categoryName) {
    const cat = getCategoryByName(categoryName)
    return cat ? cat.color : '#4ecdc4'
  }

  function getRegionTypeIcon(type) {
    return regionTypeIconMap[type] || rectangleIcon
  }

  function getRegionLabel(region, index) {
    return region.category || ''
  }

  // ============================================================
  // Persist categories to backend
  // ============================================================
  async function persistCategories() {
    try {
      await saveTaskCategories(taskId.value, categories.value)
    } catch {
      // 静默失败，保存标注时会兜底保存类别
    }
  }

  // ============================================================
  // Apply category hidden state to regions
  // ============================================================
  function applyCategoryVisibility() {
    const hiddenNames = new Set(
      categories.value.filter(c => c.hidden).map(c => c.name)
    )
    regions.value.forEach(region => {
      if (hiddenNames.has(region.category)) {
        region.visible = false
      } else {
        region.visible = true
      }
    })
  }

  // ============================================================
  // Category init from annotation data (merge mode: never remove existing)
  // ============================================================
  function initCategoriesFromData(data, frameAnnotationMap) {
    // 收集本次加载的候选类别
    const incomingCategories = []

    if (data.categories && Array.isArray(data.categories)) {
      incomingCategories.push(...data.categories)
    } else if (frameAnnotationMap && Object.keys(frameAnnotationMap).length > 0) {
      const catMap = new Map()
      Object.values(frameAnnotationMap).forEach(frameRegions => {
        if (!Array.isArray(frameRegions)) return
        frameRegions.forEach(region => {
          if (region.category && !catMap.has(region.category)) {
            catMap.set(region.category, {
              id: generateCategoryId(),
              name: region.category,
              color: region.color || '#4ecdc4',
              lineWidth: region.lineWidth || 2
            })
          }
        })
      })
      incomingCategories.push(...Array.from(catMap.values()))
    } else {
      const catMap = new Map()
      regions.value.forEach(region => {
        if (region.category && !catMap.has(region.category)) {
          catMap.set(region.category, {
            id: generateCategoryId(),
            name: region.category,
            color: region.color || '#4ecdc4',
            lineWidth: region.lineWidth || 2
          })
        }
      })
      incomingCategories.push(...Array.from(catMap.values()))
    }

    // 如果已有类别列表非空，则合并（只新增不覆盖，保留已有类别的 id/color/lineWidth/hidden）
    if (categories.value.length > 0) {
      const existingNames = new Set(categories.value.map(c => c.name))
      for (const cat of incomingCategories) {
        if (!existingNames.has(cat.name)) {
          categories.value.push(cat)
          existingNames.add(cat.name)
        }
      }
    } else {
      categories.value = [...incomingCategories]
    }

    // 应用类别 hidden 状态到标注区域
    applyCategoryVisibility()
  }

  // ============================================================
  // Tool Selection
  // ============================================================
  function selectTool(toolName) {
    pendingTool.value = toolName
    selectedCategoryName.value = lastSelectedCategory.value || (categories.value.length > 0 ? categories.value[0].name : '')

    const existingCat = getCategoryByName(selectedCategoryName.value)
    if (existingCat) {
      newCategoryColor.value = existingCat.color
      newCategoryLineWidth.value = existingCat.lineWidth
    } else {
      newCategoryColor.value = getAutoColor()
      newCategoryLineWidth.value = 2
    }

    categoryDialogVisible.value = true
  }

  function onCategorySelectChange(val) {
    const existingCat = getCategoryByName(val)
    if (existingCat) {
      newCategoryColor.value = existingCat.color
      newCategoryLineWidth.value = existingCat.lineWidth
    } else {
      newCategoryColor.value = getAutoColor()
      newCategoryLineWidth.value = 2
    }
  }

  function confirmCategorySelection() {
    if (!selectedCategoryName.value || !selectedCategoryName.value.trim()) {
      ElMessage.warning('请输入类别名称')
      return
    }

    const name = selectedCategoryName.value.trim()
    let category = getCategoryByName(name)

    if (!category) {
      category = {
        id: generateCategoryId(),
        name: name,
        color: newCategoryColor.value,
        lineWidth: newCategoryLineWidth.value
      }
      categories.value.push(category)
    } else {
      category.color = newCategoryColor.value
      category.lineWidth = newCategoryLineWidth.value
    }

    lastSelectedCategory.value = name
    currentTool.value = pendingTool.value
    categoryDialogVisible.value = false
    interactionMode.value = 'draw'

    ElMessage.success(`已选择类别: ${name}`)
  }

  function onCategoryDialogClose() {
    pendingTool.value = ''
  }

  // ============================================================
  // Category CRUD
  // ============================================================
  function openEditCategory(cat) {
    editingCategory.value = {
      id: cat.id,
      name: cat.name,
      color: cat.color,
      lineWidth: cat.lineWidth
    }
    positionEditCategoryDialog()
    editCategoryDialogVisible.value = true
  }

  function openAddCategory() {
    editingCategory.value = {
      id: '',
      name: '',
      color: getAutoColor(),
      lineWidth: 2
    }
    positionEditCategoryDialog()
    editCategoryDialogVisible.value = true
  }

  function selectCategory(cat) {
    lastSelectedCategory.value = cat.name
  }

  async function confirmEditCategory(opts = {}) {
    const { pushHistory, syncAnnotationsFromRegions } = opts
    if (!editingCategory.value.name || !editingCategory.value.name.trim()) {
      ElMessage.warning('类别名称不能为空')
      return
    }

    const newName = editingCategory.value.name.trim()
    const existingCat = getCategoryByName(newName)
    if (existingCat && existingCat.id !== editingCategory.value.id) {
      ElMessage.warning('该类别名称已存在')
      return
    }

    let result = null

    if (editingCategory.value.id) {
      if (pushHistory) pushHistory()
      const cat = categories.value.find(c => c.id === editingCategory.value.id)
      if (cat) {
        const oldName = cat.name
        cat.name = newName
        cat.color = editingCategory.value.color
        cat.lineWidth = editingCategory.value.lineWidth

        regions.value.forEach(region => {
          if (region.category === oldName) {
            region.category = newName
            region.color = editingCategory.value.color
            region.lineWidth = editingCategory.value.lineWidth
          } else if (region.category === newName) {
            region.color = editingCategory.value.color
            region.lineWidth = editingCategory.value.lineWidth
          }
        })

        if (lastSelectedCategory.value === oldName) {
          lastSelectedCategory.value = newName
        }
        if (syncAnnotationsFromRegions) {
          syncAnnotationsFromRegions()
        }
        result = {
          action: 'edit',
          oldName,
          newCategory: {
            id: cat.id,
            name: newName,
            color: editingCategory.value.color,
            lineWidth: editingCategory.value.lineWidth
          }
        }
        ElMessage.success('类别更新成功')
      }
    } else {
      const newCategory = {
        id: generateCategoryId(),
        name: newName,
        color: editingCategory.value.color,
        lineWidth: editingCategory.value.lineWidth
      }
      categories.value.push(newCategory)
      lastSelectedCategory.value = newName
      result = {
        action: 'add',
        newCategory: { ...newCategory }
      }
      ElMessage.success('类别添加成功')
    }

    await persistCategories()
    editCategoryDialogVisible.value = false
    return result
  }

  // ============================================================
  // Template Import
  // ============================================================
  function openImportTemplateDialog() {
    selectedTemplateIds.value = []
    importSelectAll.value = false
    importSelectIndeterminate.value = false
    importTemplateDialogVisible.value = true
  }

  function handleImportSelectAll(val) {
    if (val) {
      selectedTemplateIds.value = availableTemplates.value.map(tpl => tpl.id)
    } else {
      selectedTemplateIds.value = []
    }
    importSelectIndeterminate.value = false
  }

  function handleImportCheckChange(ids) {
    const count = ids.length
    const total = availableTemplates.value.length
    importSelectAll.value = count === total
    importSelectIndeterminate.value = count > 0 && count < total
  }

  async function confirmImportTemplates() {
    const existingNameMap = new Map()
    categories.value.forEach(cat => {
      existingNameMap.set(cat.name, cat)
    })

    let importedCount = 0
    for (const tplId of selectedTemplateIds.value) {
      const tpl = availableTemplates.value.find(t => t.id === tplId)
      if (!tpl) continue
      for (const tplCat of tpl.categories) {
        if (existingNameMap.has(tplCat.name)) continue
        const newCat = {
          id: generateCategoryId(),
          name: tplCat.name,
          color: tplCat.color,
          lineWidth: tplCat.lineWidth
        }
        categories.value.push(newCat)
        existingNameMap.set(newCat.name, newCat)
        importedCount++
      }
    }

    if (importedCount > 0) {
      await persistCategories()
      ElMessage.success(`成功导入 ${importedCount} 个新类别`)
    } else {
      ElMessage.info('所选模板中的类别均已存在，无需导入')
    }
    importTemplateDialogVisible.value = false
  }

  // ============================================================
  // Template Save
  // ============================================================
  function openSaveTemplateDialog() {
    if (categories.value.length === 0) {
      ElMessage.warning('当前没有类别，请先添加类别')
      return
    }
    newTemplateName.value = ''
    saveTemplateDialogVisible.value = true
  }

  async function confirmSaveTemplate(systemPromptOptions, questionOptions, videoStep, playbackSpeed) {
    const name = newTemplateName.value.trim()
    if (!name) {
      ElMessage.warning('请输入模板名称')
      return
    }

    const newTemplate = {
      id: 'tpl_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9),
      name,
      categories: categories.value.map(cat => ({
        id: cat.id,
        name: cat.name,
        color: cat.color,
        lineWidth: cat.lineWidth
      }))
    }

    const updatedTemplates = [...availableTemplates.value, newTemplate]

    try {
      await saveAnnotationSettings({
        system_prompts: systemPromptOptions,
        faqs: questionOptions,
        video_step: videoStep,
        playback_speed: playbackSpeed,
        category_templates: updatedTemplates
      })
      availableTemplates.value = updatedTemplates
      saveTemplateDialogVisible.value = false
      ElMessage.success('类别模板保存成功')
    } catch {
      ElMessage.error('保存模板失败')
    }
  }

  return {
    // State
    categories, lastSelectedCategory,
    categoryDialogVisible, selectedCategoryName, newCategoryColor, newCategoryLineWidth, pendingTool,
    editCategoryDialogVisible, editingCategory, editCategoryDialogPosition,
    importTemplateDialogVisible, availableTemplates, selectedTemplateIds,
    importSelectAll, importSelectIndeterminate,
    saveTemplateDialogVisible, newTemplateName,
    // Helpers
    getAutoColor, getCategoryByName, getCategoryColor, getRegionTypeIcon, getRegionLabel,
    // Init
    initCategoriesFromData,
    applyCategoryVisibility,
    // Tool
    selectTool, onCategorySelectChange, confirmCategorySelection, onCategoryDialogClose,
    // Category CRUD
    openEditCategory, openAddCategory, selectCategory, confirmEditCategory,
    // Templates
    openImportTemplateDialog, handleImportSelectAll, handleImportCheckChange, confirmImportTemplates,
    openSaveTemplateDialog, confirmSaveTemplate,
    // Persist
    persistCategories
  }
}
