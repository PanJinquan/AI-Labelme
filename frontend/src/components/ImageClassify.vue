<template>
  <!-- Inline mode: only renders album content, no page header/footer/left-panel -->
  <template v-if="inline">
    <div class="album-inline-container" @dblclick.stop>
      <div class="album-toolbar">
        <div class="album-toolbar-left">
          <span class="album-toolbar-meta">当前页{{ pageItems.length }}张，共{{ totalItems }}张，已选{{ selectedIds.size }}张</span>
        </div>
        <div class="album-toolbar-right">
          <span style="white-space: nowrap; line-height: 24px;">每行展示</span>
          <el-select v-model="albumColumns" popper-class="album-columns-dropdown" style="width: 100px; font-size: 12px; line-height: 24px;" size="small">
            <el-option v-for="count in [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]" :key="count" :label="`${count} 张`" :value="count" />
          </el-select>
          <span class="album-toolbar-separator">|</span>
          <span style="white-space: nowrap; line-height: 24px;">筛选类别</span>
          <el-select
            v-model="categoryFilter"
            multiple
            collapse-tags
            collapse-tags-tooltip
            filterable
            placeholder="全部"
            popper-class="category-filter-dropdown"
            style="width: 180px; font-size: 12px;"
            size="small"
          >
            <el-option label="全部" value="__all__" />
            <el-option label="未标注" value="__unannotated__" />
            <el-option
              v-for="cat in categoryFilterOptions"
              :key="cat.value"
              :label="cat.label"
              :value="cat.value"
            />
          </el-select>
        </div>
      </div>

      <div class="album-grid-container">
        <div
          class="album-grid"
          :style="{ gridTemplateColumns: `repeat(${albumColumns}, minmax(0, 1fr))` }"
          @click.self="clearSelection"
          @contextmenu.prevent="handleAlbumGridContextMenu"
        >
          <div
            v-for="item in pageAlbumItems"
            :key="item.id"
            class="album-card"
            :class="{ 'is-selected': selectedIds.has(item.id) }"
            @mousedown="handleAlbumItemMouseDown($event, item)"
            @mouseenter="handleAlbumItemMouseEnter(item)"
            @click.prevent="handleAlbumItemClick($event, item)"
            @dblclick="onItemDblClick(item)"
            @contextmenu.prevent="openAlbumContextMenu($event, item)"
          >
            <div class="album-image-wrapper">
              <img
                class="album-image"
                :src="item.url"
                :alt="item.name || item.file_name || `item-${item.id}`"
                draggable="false"
                @mousedown="handleAlbumItemMouseDown($event, item)"
                @click.prevent
                @dragstart.prevent
                @load="onImageLoad(item.id, $event)"
              />
              <template v-if="item.categoryLabels && item.categoryLabels.length > 0">
                <span
                  v-for="(label, idx) in item.categoryLabels"
                  :key="idx"
                  class="album-tag"
                  :style="{ backgroundColor: label.color || '#4ecdc4', top: `${idx * 20}px` }"
                >
                  {{ label.name }}
                </span>
              </template>
              <span v-else-if="item.categoryLabel" class="album-tag" :style="{ backgroundColor: item.categoryColor || '#4ecdc4' }">
                {{ item.categoryLabel }}
              </span>
              <span v-if="selectedIds.has(item.id)" class="album-selected-badge">{{ selectionOrderMap[item.id] }}</span>
            </div>
            <div class="album-card-footer">
              <div class="album-card-name" :title="item.name || item.file_name">{{ item.name || item.file_name || `图片-${item.id}` }}</div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="pageAlbumItems.length === 0" class="album-empty">
        当前页暂无图片
      </div>
    </div>

    <!-- Context Menu -->
    <Teleport to="body">
      <div
        v-if="contextMenuVisible"
        class="category-context-menu"
        :style="{ left: `${contextMenuPosition.x}px`, top: `${contextMenuPosition.y}px` }"
        @click.stop
      >
        <div class="context-menu-item" @click="handleComplete">
          <span>√&nbsp;&nbsp;完成</span>
        </div>
        <div class="context-menu-item" @click="openEditLabelDialog">
          <span>✎ 修改</span>
        </div>
        <div class="context-menu-item" @click="handleClearLabels">
          <span>🗑 清除</span>
        </div>
        <div class="context-menu-item context-menu-item-danger" @click="handleDeleteSelected">
          <span>🗑 删图</span>
        </div>
      </div>
    </Teleport>

    <!-- Edit Label Dialog -->
    <el-dialog
      v-model="editLabelDialogVisible"
      title="修改分类标签"
      width="420px"
      :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="类别">
            <el-select
              v-model="editCategoryName"
              filterable
              allow-create
              default-first-option
              placeholder="请选择或输入类别"
              style="width: 100%"
            >
              <el-option
                v-for="cat in categories"
                :key="cat.id"
                :label="cat.name"
                :value="cat.name"
              />
            </el-select>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="editLabelDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditLabels">确定</el-button>
      </template>
    </el-dialog>
  </template>

  <!-- Standalone page mode -->
  <div v-else class="page-container" tabindex="0">
    <header class="page-header">
      <div class="view-header-left">
        <el-button class="goback-button" @click="goBack">
          <div style="font-size: 18px; padding-right: 4px"><</div>
          返回
        </el-button>
      </div>
      <div class="view-header-center">
        <el-button class="control-button" @click="prevPage">
          <div style="font-size: 18px; padding-right: 4px"><</div>
          上一页 (A)
        </el-button>
        <span class="status-chip">
          <input
            v-model.number="pageInput"
            class="status-chip-input"
            type="number"
            :min="1"
            :max="totalPages"
            @keydown.enter="goToPage"
            @blur="goToPage"
          />
          / <span class="status-chip-input">{{ totalPages }}</span>
        </span>
        <el-button class="control-button" @click="nextPage">
          下一页 (D)
          <div style="font-size: 18px;padding-right: 4px">></div>
        </el-button>
      </div>
      <div class="view-header-right">
        <el-button class="control-button" @click="goToSettings">
          <div style="font-size: 18px;">⚙</div>
          标注设置
        </el-button>
      </div>
    </header>

    <div class="view-layout" :style="viewGridColumnsStyle">
      <aside class="view-panel-base" :class="{ 'panel-collapsed': leftPanelCollapsed }">
        <button class="panel-toggle-btn panel-toggle-left" @click="leftPanelCollapsed = !leftPanelCollapsed" :title="leftPanelCollapsed ? '展开左面板' : '折叠左面板'">
          {{ leftPanelCollapsed ? '▶' : '◀' }}
        </button>
        <div class="panel-content" v-show="!leftPanelCollapsed">
          <section class="panel-section panel-section-fill">
            <div class="view-panel-title">
              <span class="category-title-label" title="点击从模板导入类别" @click="openImportTemplateDialog">♊ 标注类别</span>
              <div class="category-title-actions">
                <el-button class="save-category-btn" title="保存为类别模板" @click="openSaveTemplateDialog">
                  🖫
                </el-button>
                <el-button class="add-category-btn" title="添加类别" @click="openAddCategoryDialog">
                  ➕︎
                </el-button>
              </div>
            </div>
            <div class="data-item" @click="closeCategoryContextMenu">
              <div
                v-for="cat in categories"
                :key="cat.id"
                class="data-list-item"
                :class="{ 'is-selected': selectedCategoryName === cat.name, 'is-hidden-cat': cat.hidden }"
                @click="handleCategorySelect(cat)"
                @dblclick="openEditCategoryDialog(cat)"
                @contextmenu.prevent="openCategoryContextMenu($event, cat)"
              >
                <div class="category-info">
                  <span
                    class="category-color-dot"
                    :style="{ backgroundColor: cat.color, borderColor: cat.color }"
                  />
                  <span class="category-name" :title="cat.name">{{ cat.name }}</span>
                </div>
                <div class="category-actions">
                  <el-button
                      class="category-edit-btn"
                      @click="openEditCategoryDialog(cat)"
                  >
                    <el-icon>
                      <EditPen/>
                    </el-icon>
                  </el-button>
                </div>
              </div>
              <div v-if="categories.length === 0" class="category-empty">
                暂无类别，点击+创建
              </div>
            </div>
            <Teleport to="body">
              <div
                v-if="categoryContextMenuVisible"
                class="category-context-menu"
                :style="{ left: `${categoryContextMenuPosition.x}px`, top: `${categoryContextMenuPosition.y}px` }"
                @click.stop
              >
                <div class="context-menu-item" @click="editContextMenuCategory">
                <el-icon>
                  <EditPen/>
                </el-icon>
                  <span>编辑</span>
                </div>
                <div class="context-menu-item" @click="toggleCategoryVisible">
                <el-icon>
                  <Hide/>
                </el-icon>
                  <span>{{ getCategoryHiddenText() }}</span>
                </div>
                <div class="context-menu-item context-menu-item-danger" @click="deleteContextMenuCategory">
                <el-icon>
                  <Delete/>
                </el-icon>
                  <span>删除</span>
                </div>
              </div>
            </Teleport>
          </section>
        </div>
      </aside>

      <main class="view-center">
        <div class="view-center-base">
          <div class="album-toolbar">
            <div class="album-toolbar-left">
              <span class="album-toolbar-meta">当前页{{ pageItems.length }}张，共{{ totalItems }}张，已选{{ selectedIds.size }}张</span>
            </div>
            <div class="album-toolbar-right">
              <span style="white-space: nowrap; line-height: 24px;">每行展示</span>
              <el-select v-model="albumColumns" popper-class="album-columns-dropdown" style="width: 100px; font-size: 12px; line-height: 24px;" size="small">
                <el-option v-for="count in [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]" :key="count" :label="`${count} 张`" :value="count" />
              </el-select>
              <span class="album-toolbar-separator">|</span>
              <span style="white-space: nowrap; line-height: 24px;">筛选类别</span>
              <el-select
                v-model="categoryFilter"
                multiple
                collapse-tags
                collapse-tags-tooltip
                filterable
                placeholder="全部"
                popper-class="category-filter-dropdown"
                style="width: 180px; font-size: 12px;"
                size="small"
              >
                <el-option label="全部" value="__all__" />
                <el-option label="未标注" value="__unannotated__" />
                <el-option
                  v-for="cat in categoryFilterOptions"
                  :key="cat.value"
                  :label="cat.label"
                  :value="cat.value"
                />
              </el-select>
            </div>
          </div>

          <div class="album-grid-container">
            <div
              class="album-grid"
              :style="{ gridTemplateColumns: `repeat(${albumColumns}, minmax(0, 1fr))` }"
              @click.self="clearSelection"
              @contextmenu.prevent="handleAlbumGridContextMenu"
            >
              <div
                v-for="item in pageAlbumItems"
                :key="item.id"
                class="album-card"
                :class="{ 'is-selected': selectedIds.has(item.id) }"
                @mousedown="handleAlbumItemMouseDown($event, item)"
                @mouseenter="handleAlbumItemMouseEnter(item)"
                @click.prevent="handleAlbumItemClick($event, item)"
                @dblclick="onItemDblClick(item)"
                @contextmenu.prevent="openAlbumContextMenu($event, item)"
              >
                <div class="album-image-wrapper">
                  <img
                    class="album-image"
                    :src="item.url"
                    :alt="item.name || item.file_name || `item-${item.id}`"
                    draggable="false"
                    @mousedown="handleAlbumItemMouseDown($event, item)"
                    @click.prevent
                    @dragstart.prevent
                    @load="onImageLoad(item.id, $event)"
                  />
                  <template v-if="item.categoryLabels && item.categoryLabels.length > 0">
                    <span
                      v-for="(label, idx) in item.categoryLabels"
                      :key="idx"
                      class="album-tag"
                      :style="{ backgroundColor: label.color || '#4ecdc4', top: `${idx * 22}px` }"
                    >
                      {{ label.name }}
                    </span>
                  </template>
                  <span v-else-if="item.categoryLabel" class="album-tag" :style="{ backgroundColor: item.categoryColor || '#4ecdc4' }">
                    {{ item.categoryLabel }}
                  </span>
                  <span v-if="selectedIds.has(item.id)" class="album-selected-badge">{{ selectionOrderMap[item.id] }}</span>
                </div>
                <div class="album-card-footer">
                  <div class="album-card-name" :title="item.name || item.file_name">{{ item.name || item.file_name || `图片-${item.id}` }}</div>
                </div>
              </div>
            </div>
          </div>

          <div v-if="pageAlbumItems.length === 0" class="album-empty">
            当前页暂无图片
          </div>
        </div>
      </main>
    </div>

    <Teleport to="body">
      <div
        v-if="contextMenuVisible"
        class="category-context-menu"
        :style="{ left: `${contextMenuPosition.x}px`, top: `${contextMenuPosition.y}px` }"
        @click.stop
      >
        <div class="context-menu-item" @click="handleComplete">
          <span>√&nbsp;&nbsp;完成</span>
        </div>
        <div class="context-menu-item" @click="openEditLabelDialog">
          <span>✎ 修改</span>
        </div>
        <div class="context-menu-item" @click="handleClearLabels">
          <span>🗑 清除</span>
        </div>
        <div class="context-menu-item context-menu-item-danger" @click="handleDeleteSelected">
          <span>🗑 删图</span>
        </div>
      </div>
    </Teleport>

    <footer class="view-footer" :class="{ 'footer-collapsed': footerCollapsed }">
      <button class="footer-toggle-btn" @click="footerCollapsed = !footerCollapsed" :title="footerCollapsed ? '展开底部栏' : '折叠底部栏'">
        {{ footerCollapsed ? '▲' : '▼' }}
      </button>
      <div class="footer-content" v-show="!footerCollapsed">
        <div class="view-footer-actions">
          <el-button class="footer-button footer-action" @click="goToSingleMode">
            🖼 单图模式(Q)
          </el-button>
          <el-button class="footer-button footer-action" :disabled="selectedIds.size === 0" @click="handleComplete">
            √ 完成(F)
          </el-button>
          <el-button class="footer-button footer-action" :disabled="selectedIds.size === 0" @click="openEditLabelDialog">
            ✎ 修改(E)
          </el-button>
          <el-button class="footer-button footer-action" :disabled="selectedIds.size === 0" @click="handleClearLabels">
            🗑 清除(Del)
          </el-button>
          <el-button class="footer-button footer-action" :disabled="selectedIds.size === 0" @click="handleDeleteSelected">
            🗑 删图(Ctrl+Del)
          </el-button>
          <div class="footer-right">
            {{ selectedCategoryName ? `当前类别: ${selectedCategoryName}` : '请选择一个标注类别' }}
          </div>
        </div>
      </div>
    </footer>

    <!-- Dialogs -->
    <el-dialog
      v-model="editCategoryDialogVisible"
      :title="editingCategory.id ? '编辑类别' : '添加类别'"
      width="400px"
      :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="名称">
            <el-input v-model="editingCategory.name" placeholder="请输入类别名称" />
          </el-form-item>
          <el-form-item label="颜色">
            <div class="color-palette">
              <div
                v-for="color in colorPool"
                :key="color"
                class="color-palette-item"
                :style="{ backgroundColor: color }"
                :class="{ 'is-selected': editingCategory.color === color }"
                @click="editingCategory.color = color"
              />
            </div>
            <el-color-picker v-model="editingCategory.color" show-alpha />
          </el-form-item>
          <el-form-item label="线条">
            <el-slider v-model="editingCategory.lineWidth" :min="1" :max="10" :step="1" show-stops />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="editCategoryDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditCategory">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="importTemplateDialogVisible"
      title="从模板导入类别"
      width="480px"
      :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <p class="import-template-desc">选择类别模板，导入其中的类别到当前标注类别列表。已存在的类别将保留原有属性。</p>
        <div v-if="availableTemplates.length === 0" class="import-template-empty">
          暂无可用模板，请先在「标注设置」中创建类别模板
        </div>
        <div v-else class="import-template-list">
          <el-checkbox v-model="importSelectAll" :indeterminate="importSelectIndeterminate" @change="handleImportSelectAll">
            全选
          </el-checkbox>
          <el-checkbox-group v-model="selectedTemplateIds" @change="handleImportCheckChange">
            <div
              v-for="tpl in availableTemplates"
              :key="tpl.id"
              class="import-template-item"
            >
              <el-checkbox :label="tpl.id">
                <span class="import-tpl-name">{{ tpl.name }}</span>
                <span class="import-tpl-count">({{ tpl.categories?.length || 0 }} 个类别)</span>
              </el-checkbox>
            </div>
          </el-checkbox-group>
        </div>
      </div>
      <template #footer>
        <el-button @click="importTemplateDialogVisible = false">取消</el-button>
        <el-button type="primary" :disabled="selectedTemplateIds.length === 0" @click="confirmImportTemplates">导入选中模板</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="saveTemplateDialogVisible"
      title="保存为类别模板"
      width="400px"
      :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <el-form label-width="80px">
          <el-form-item label="模板名称">
            <el-input v-model="newTemplateName" placeholder="请输入模板名称" maxlength="20" />
          </el-form-item>
        </el-form>
        <p class="import-template-desc">
          将当前标注任务的 {{ categories.length }} 个类别保存为一个类别模板，保存后可在其他任务中导入使用。
        </p>
      </div>
      <template #footer>
        <el-button @click="saveTemplateDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmSaveTemplate">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="editLabelDialogVisible"
      title="修改分类标签"
      width="420px"
      :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="类别">
            <el-select
              v-model="editCategoryName"
              filterable
              allow-create
              default-first-option
              placeholder="请选择或输入类别"
              style="width: 100%"
            >
              <el-option
                v-for="cat in categories"
                :key="cat.id"
                :label="cat.name"
                :value="cat.name"
              />
            </el-select>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="editLabelDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditLabels">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getTask } from '../api/task.js'
import {
  deleteTaskItem,
  getAnnotation,
  getAnnotationSettings,
  getTaskItems,
  saveAnnotation,
  saveAnnotationSettings,
  saveTaskCategories
} from '../api/annotation.js'
import { EditPen, Hide, Delete, } from '@element-plus/icons-vue'
import { colorPool, defaultAlbumColumns, defaultAlbumRows } from '../utils/constants.js'
import { generateCategoryId, generateRegionId } from './useAnnotationCore.js'

const props = defineProps({
  inline: { type: Boolean, default: false },
  taskId: { type: [String, Number], default: '' },
  pinnedItemId: { type: [String, Number], default: '' },
  parentCategories: { type: Array, default: () => [] },
  parentSelectedCategory: { type: String, default: '' },
  multiClassifyMode: { type: Boolean, default: false },
  initialColumns: { type: Number, default: defaultAlbumColumns },
  initialRows: { type: Number, default: defaultAlbumRows }
})

const emit = defineEmits(['item-dblclick', 'close', 'categories-change', 'selected-category-change', 'delete-items', 'page-info-change', 'columns-change', 'selection-change'])

const route = useRoute()
const router = useRouter()

const resolvedTaskId = computed(() => props.inline ? props.taskId : route.params.taskId)
const returnItemId = computed(() => props.inline ? props.pinnedItemId : route.query.itemId)

const taskInfo = ref(null)
const items = ref([])
const categories = ref([])
const selectedCategoryName = ref('')
const selectedIds = ref(new Set())
const selectionOrder = ref([])
const page = ref(1)
const pageInput = ref(1)
const albumColumns = ref(props.initialColumns)
const albumRows = ref(props.initialRows)
const leftPanelCollapsed = ref(false)
const footerCollapsed = ref(false)
const contextMenuVisible = ref(false)
const contextMenuPosition = ref({ x: 0, y: 0 })
const categoryContextMenuVisible = ref(false)
const categoryContextMenuPosition = ref({ x: 0, y: 0 })
const contextMenuCategory = ref(null)
const annotationStore = ref({})
const imageSizeStore = ref({})
const editCategoryDialogVisible = ref(false)
const editingCategory = ref({
  id: '',
  name: '',
  color: colorPool[0] || '#4ecdc4',
  lineWidth: 2
})
const importTemplateDialogVisible = ref(false)
const availableTemplates = ref([])
const selectedTemplateIds = ref([])
const importSelectAll = ref(false)
const importSelectIndeterminate = ref(false)
const saveTemplateDialogVisible = ref(false)
const newTemplateName = ref('')
const annotationSettings = ref({
  system_prompts: [],
  faqs: [],
  video_step: 5,
  playback_speed: 1,
  category_templates: []
})
const editLabelDialogVisible = ref(false)
const editCategoryName = ref('')
const lastClickedId = ref(null)
const rangeAnchorId = ref(null)
const pendingSelectionState = ref(null)
const dragSelectionActive = ref(false)
const dragSelectionMoved = ref(false)
const dragSelectionAnchorId = ref(null)
const categoryFilter = ref(['__all__'])

const pageSize = computed(() => Math.max(1, albumColumns.value * albumRows.value))
const hiddenCategoryNames = computed(() => new Set(
  categories.value.filter((cat) => cat.hidden).map((cat) => cat.name)
))
const categoryFilterOptions = computed(() =>
  categories.value.map((cat) => ({ label: cat.name, value: cat.name }))
)
const filteredCategoryNames = computed(() => {
  const filter = categoryFilter.value
  if (filter.length === 0 || filter.includes('__all__')) return null
  return new Set(filter)
})
const visibleItems = computed(() => items.value.filter((item) => {
  const entry = annotationStore.value[item.id]
  const labels = entry?.categoryLabels || []
  const categoryName = labels.length > 0 ? labels[0].name : (entry?.categoryLabel || '')

  if (categoryName && hiddenCategoryNames.value.has(categoryName)) return false

  const catFilter = filteredCategoryNames.value
  if (catFilter) {
    const isUnannotated = catFilter.has('__unannotated__') && labels.length === 0 && !categoryName
    const isCatMatch = labels.some(l => catFilter.has(l.name)) || (categoryName && catFilter.has(categoryName))
    if (!isUnannotated && !isCatMatch) return false
  }
  return true
}))
const totalItems = computed(() => visibleItems.value.length)
const totalPages = computed(() => Math.max(1, Math.ceil(visibleItems.value.length / pageSize.value)))
const pageItems = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return visibleItems.value.slice(start, start + pageSize.value)
})
const pageAlbumItems = computed(() => pageItems.value.map((item) => {
  const cached = annotationStore.value[item.id] || {}
  const labels = cached.categoryLabels || []
  return {
    ...item,
    categoryLabel: labels.length > 0 ? labels[0].name : (cached.categoryLabel || ''),
    categoryColor: labels.length > 0 ? labels[0].color : (cached.categoryColor || ''),
    categoryLabels: labels
  }
}))
const viewGridColumnsStyle = computed(() => ({
  gridTemplateColumns: `${leftPanelCollapsed.value ? '20px' : '180px'} minmax(0, 1fr)`
}))
const selectionOrderMap = computed(() => {
  const map = {}
  selectionOrder.value.forEach((id, index) => {
    map[id] = index + 1
  })
  return map
})

// Emit page info changes for parent in inline mode
watch([page, totalPages, selectedIds, pageItems, totalItems], () => {
  if (props.inline) {
    emit('page-info-change', {
      page: page.value,
      totalPages: totalPages.value,
      pageSize: pageSize.value,
      totalItems: totalItems.value,
      pageCount: pageItems.value.length,
      selectedCount: selectedIds.value.size
    })
  }
}, { immediate: true })

// Emit selection change for parent to sync annotation list / Q&A panel
watch(selectedIds, () => {
  emitSelectionChange('image-selection')
})

// Sync categories from parent in inline mode
watch(() => props.parentCategories, (newVal) => {
  if (props.inline && newVal && newVal.length > 0) {
    categories.value = newVal.map(cat => ({ ...cat }))
    if (!selectedCategoryName.value && categories.value.length > 0) {
      selectedCategoryName.value = categories.value[0].name
    }
  }
}, { immediate: true, deep: true })

watch(() => props.parentSelectedCategory, (newVal) => {
  if (props.inline && newVal) {
    selectedCategoryName.value = newVal
  }
}, { immediate: true })

watch(selectedCategoryName, (val) => {
  if (props.inline) {
    emit('selected-category-change', val)
  }
})

watch(page, (value) => {
  pageInput.value = value
})

watch(categoryFilter, (val, oldVal) => {
  if (val.length === 0) {
    categoryFilter.value = ['__all__']
    return
  }
  const hasAll = val.includes('__all__')
  if (hasAll && !oldVal?.includes('__all__')) {
    categoryFilter.value = ['__all__']
    return
  }
  if (hasAll && val.length > 1) {
    categoryFilter.value = val.filter((v) => v !== '__all__')
  }
  page.value = 1
})

watch([page, pageSize], async () => {
  const nextPendingSelection = pendingSelectionState.value
  pendingSelectionState.value = null
  if (!nextPendingSelection) {
    clearSelection()
  }
  closeAllMenus()
  await loadCurrentPageAnnotations()
  if (nextPendingSelection) {
    applySelectionOrder(nextPendingSelection.ids, {
      anchorId: nextPendingSelection.anchorId,
      focusId: nextPendingSelection.focusId
    })
  }
})

watch(albumColumns, (val) => {
  emit('columns-change', val)
  if (page.value > totalPages.value) {
    page.value = totalPages.value
  }
})

function normalizePage() {
  if (page.value < 1) page.value = 1
  if (page.value > totalPages.value) page.value = totalPages.value
  pageInput.value = page.value
}

function getAutoColor() {
  const usedColors = categories.value.map((cat) => cat.color)
  const nextColor = colorPool.find((color) => !usedColors.includes(color))
  return nextColor || '#4ecdc4'
}

function cloneCategories() {
  return categories.value.map((cat) => ({ ...cat }))
}

function closeCategoryContextMenu() {
  categoryContextMenuVisible.value = false
  contextMenuCategory.value = null
}

function closeAllMenus() {
  closeContextMenu()
  closeCategoryContextMenu()
}

function ensureDefaultMessages(messages) {
  return Array.isArray(messages) && messages.length > 0
    ? messages
    : [{ role: 'system', content: '' }]
}

function emitSelectionChange(source = 'image-selection') {
  if (!props.inline) return
  const ids = Array.from(selectedIds.value)
  if (ids.length === 1) {
    const entry = annotationStore.value[ids[0]]
    if (entry) {
      emit('selection-change', {
        source,
        itemId: ids[0],
        regions: entry.data?.regions || [],
        messages: entry.data?.messages || [{ role: 'system', content: '' }],
        item: items.value.find(i => i.id === ids[0]) || null
      })
      return
    }
  }
  emit('selection-change', { source, itemId: null, regions: [], messages: [], item: null })
}

function mergeCategories(incoming = []) {
  if (!Array.isArray(incoming)) return
  const merged = [...categories.value]
  for (const cat of incoming) {
    if (!cat?.name) continue
    const existing = merged.find((item) => item.name === cat.name)
    if (existing) {
      existing.color = cat.color || existing.color
      existing.lineWidth = cat.lineWidth || existing.lineWidth || 2
      existing.hidden = Boolean(cat.hidden ?? existing.hidden)
    } else {
      merged.push({
        id: cat.id || generateCategoryId(),
        name: cat.name,
        color: cat.color || getAutoColor(),
        lineWidth: cat.lineWidth || 2,
        hidden: Boolean(cat.hidden)
      })
    }
  }
  categories.value = merged
  if (props.inline) emit('categories-change', cloneCategories())
  if (!selectedCategoryName.value && categories.value.length > 0) {
    selectedCategoryName.value = categories.value[0].name
  }
}

function mergeCategoriesFromAnnotation(data = {}) {
  const collected = []
  if (Array.isArray(data.categories)) {
    collected.push(...data.categories)
  }
  if (Array.isArray(data.regions)) {
    data.regions.forEach((region) => {
      if (region?.category) {
        collected.push({
          id: generateCategoryId(),
          name: region.category,
          color: region.color || getAutoColor(),
          lineWidth: region.lineWidth || 2
        })
      }
    })
  }
  mergeCategories(collected)
}

function buildCategoryLabels(regions) {
  if (!Array.isArray(regions) || regions.length === 0) return []
  return regions
    .filter(r => r?.category)
    .map(r => ({
      name: r.category,
      color: r.color || ''
    }))
}

function setAnnotationEntry(itemId, data, source = 'data-update') {
  const regions = Array.isArray(data.regions) ? data.regions : []
  annotationStore.value = {
    ...annotationStore.value,
    [itemId]: {
      data,
      categoryLabel: regions.length > 0 ? regions[0]?.category || '' : '',
      categoryColor: regions.length > 0 ? regions[0]?.color || '' : '',
      categoryLabels: buildCategoryLabels(regions)
    }
  }
  if (selectedIds.value.size === 1 && selectedIds.value.has(itemId)) {
    emitSelectionChange(source)
  }
}

async function loadTaskInfo() {
  if (!props.inline) {
    const res = await getTask(resolvedTaskId.value)
    taskInfo.value = res.data || res
    if (taskInfo.value?.type !== 'image_cls') {
      ElMessage.warning('快速分类仅支持图片分类标注任务')
      router.push(`/annotation/${resolvedTaskId.value}`)
      return false
    }
  }
  return true
}

async function loadAnnotationSettingsData() {
  try {
    const res = await getAnnotationSettings()
    const data = res.data || res || {}
    annotationSettings.value = {
      system_prompts: Array.isArray(data.system_prompts) ? data.system_prompts : [],
      faqs: Array.isArray(data.faqs) ? data.faqs : [],
      video_step: data.video_step || 5,
      playback_speed: data.playback_speed || 1,
      category_templates: Array.isArray(data.category_templates) ? data.category_templates : []
    }
    availableTemplates.value = annotationSettings.value.category_templates
  } catch {
    availableTemplates.value = []
  }
}

async function loadItems() {
  const res = await getTaskItems(resolvedTaskId.value, { pageSize: 99999 })
  const data = res.data || res
  items.value = (data.items || data || []).filter((item) => item.file_type !== 'video')
  const targetItemId = returnItemId.value
  if (targetItemId) {
    const index = items.value.findIndex((item) => String(item.id) === String(targetItemId))
    if (index >= 0) {
      page.value = Math.floor(index / pageSize.value) + 1
    }
  }
  normalizePage()
}

async function fetchAnnotationForItem(item) {
  try {
    const res = await getAnnotation(resolvedTaskId.value, item.id)
    const data = res.data || {}
    mergeCategoriesFromAnnotation(data)
    setAnnotationEntry(item.id, {
      regions: Array.isArray(data.regions) ? data.regions : [],
      messages: ensureDefaultMessages(data.messages),
      status: data.status || '',
      tool_type: data.tool_type || 'rectangle',
      categories: Array.isArray(data.categories) ? data.categories : [],
      image_width: data.image_width || 0,
      image_height: data.image_height || 0
    })
  } catch {
    setAnnotationEntry(item.id, {
      regions: [],
      messages: [{ role: 'system', content: '' }],
      status: '',
      tool_type: 'rectangle',
      categories: cloneCategories(),
      image_width: imageSizeStore.value[item.id]?.width || 0,
      image_height: imageSizeStore.value[item.id]?.height || 0
    })
  }
}

async function loadCurrentPageAnnotations() {
  if (pageItems.value.length === 0) return
  await Promise.all(pageItems.value.map((item) => fetchAnnotationForItem(item)))
}

async function ensureAnnotationData(item) {
  const cached = annotationStore.value[item.id]?.data
  if (cached) return cached
  await fetchAnnotationForItem(item)
  return annotationStore.value[item.id]?.data || {
    regions: [],
    messages: [{ role: 'system', content: '' }],
    status: '',
    tool_type: 'rectangle',
    categories: cloneCategories(),
    image_width: 0,
    image_height: 0
  }
}

async function preloadAlbumCategoryLabels() {
  await Promise.all(items.value.map((item) => ensureAnnotationData(item)))
}

function onImageLoad(itemId, event) {
  const target = event.target
  imageSizeStore.value = {
    ...imageSizeStore.value,
    [itemId]: {
      width: target.naturalWidth || 0,
      height: target.naturalHeight || 0
    }
  }
}

async function loadImageNaturalSize(url) {
  return new Promise((resolve) => {
    const image = new Image()
    image.onload = () => resolve({ width: image.naturalWidth || 0, height: image.naturalHeight || 0 })
    image.onerror = () => resolve({ width: 0, height: 0 })
    image.src = url
  })
}

async function ensureImageSize(item, data) {
  if (data.image_width && data.image_height) {
    return { width: data.image_width, height: data.image_height }
  }
  const cached = imageSizeStore.value[item.id]
  if (cached?.width && cached?.height) {
    return cached
  }
  const loaded = await loadImageNaturalSize(item.url)
  imageSizeStore.value = {
    ...imageSizeStore.value,
    [item.id]: loaded
  }
  return loaded
}

function getSelectedItems() {
  return items.value.filter((item) => selectedIds.value.has(item.id))
}

function applySelectionOrder(nextIds, { anchorId = null, focusId = null } = {}) {
  const uniqueIds = []
  const seenIds = new Set()
  nextIds.forEach((id) => {
    if (id == null || seenIds.has(id)) return
    seenIds.add(id)
    uniqueIds.push(id)
  })
  selectedIds.value = new Set(uniqueIds)
  selectionOrder.value = uniqueIds
  lastClickedId.value = focusId ?? uniqueIds[uniqueIds.length - 1] ?? null
  rangeAnchorId.value = anchorId ?? uniqueIds[0] ?? null
}

function clearSelection() {
  applySelectionOrder([], {})
  lastClickedId.value = null
  rangeAnchorId.value = null
  pendingSelectionState.value = null
  dragSelectionActive.value = false
  dragSelectionMoved.value = false
  dragSelectionAnchorId.value = null
}

function pruneSelectionForVisibleItems() {
  const visibleIdSet = new Set(visibleItems.value.map((item) => item.id))
  const nextOrder = selectionOrder.value.filter((id) => visibleIdSet.has(id))
  applySelectionOrder(nextOrder, {
    anchorId: visibleIdSet.has(rangeAnchorId.value) ? rangeAnchorId.value : (nextOrder[0] || null),
    focusId: visibleIdSet.has(lastClickedId.value) ? lastClickedId.value : (nextOrder[nextOrder.length - 1] || null)
  })
  if (!visibleIdSet.has(lastClickedId.value)) {
    lastClickedId.value = nextOrder[nextOrder.length - 1] || null
  }
}

function setSingleSelection(itemId) {
  applySelectionOrder([itemId], {
    anchorId: itemId,
    focusId: itemId
  })
}

function toggleSelection(itemId) {
  const nextSet = new Set(selectedIds.value)
  let nextOrder = [...selectionOrder.value]
  if (nextSet.has(itemId)) {
    nextSet.delete(itemId)
    nextOrder = nextOrder.filter((id) => id !== itemId)
  } else {
    nextSet.add(itemId)
    nextOrder.push(itemId)
  }
  applySelectionOrder(nextOrder, {
    anchorId: nextSet.has(itemId) ? itemId : (nextOrder[0] || null),
    focusId: nextSet.has(itemId) ? itemId : (nextOrder[nextOrder.length - 1] || null)
  })
}

function buildRangeSelection(anchorId, itemId) {
  const start = visibleItems.value.findIndex((item) => item.id === anchorId)
  const end = visibleItems.value.findIndex((item) => item.id === itemId)
  if (start === -1 || end === -1) {
    return [itemId]
  }
  const [from, to] = start < end ? [start, end] : [end, start]
  return visibleItems.value.slice(from, to + 1).map((item) => item.id)
}

function selectRange(itemId, anchorOverride = null) {
  const anchorId = anchorOverride || rangeAnchorId.value || lastClickedId.value
  if (!anchorId) {
    setSingleSelection(itemId)
    return
  }
  const nextIds = buildRangeSelection(anchorId, itemId)
  applySelectionOrder(nextIds, {
    anchorId,
    focusId: itemId
  })
}

function handleAlbumItemClick(event, item) {
  closeAllMenus()
  if (dragSelectionMoved.value) {
    dragSelectionMoved.value = false
    return
  }
  if (event.shiftKey) {
    selectRange(item.id)
    return
  }
  if (event.ctrlKey || event.metaKey) {
    toggleSelection(item.id)
    return
  }
  setSingleSelection(item.id)
}

function handleAlbumItemMouseDown(event, item) {
  if (event.button !== 0) return
  if (event.ctrlKey || event.metaKey) {
    event.preventDefault()
    return
  }

  dragSelectionActive.value = true
  dragSelectionMoved.value = false

  if (event.shiftKey) {
    const anchorId = rangeAnchorId.value || lastClickedId.value || item.id
    dragSelectionAnchorId.value = anchorId
    selectRange(item.id, anchorId)
    return
  }

  dragSelectionAnchorId.value = item.id
  setSingleSelection(item.id)
}

function handleAlbumItemMouseEnter(item) {
  if (!dragSelectionActive.value || !dragSelectionAnchorId.value) return
  if (lastClickedId.value === item.id) return

  dragSelectionMoved.value = true
  selectRange(item.id, dragSelectionAnchorId.value)
}

function handleWindowMouseUp() {
  dragSelectionActive.value = false
  dragSelectionAnchorId.value = null
}

function openAlbumContextMenu(event, item) {
  if (!selectedIds.value.has(item.id)) {
    setSingleSelection(item.id)
  }
  closeCategoryContextMenu()
  contextMenuPosition.value = { x: event.clientX, y: event.clientY }
  contextMenuVisible.value = true
}

function handleAlbumGridContextMenu(event) {
  if (selectedIds.value.size === 0) {
    closeContextMenu()
    return
  }
  closeCategoryContextMenu()
  contextMenuPosition.value = { x: event.clientX, y: event.clientY }
  contextMenuVisible.value = true
}

function closeContextMenu() {
  contextMenuVisible.value = false
}

function getKeyboardFocusItemId() {
  if (lastClickedId.value && visibleItems.value.some((item) => item.id === lastClickedId.value)) {
    return lastClickedId.value
  }
  const selectedVisible = [...selectionOrder.value].reverse().find((id) => visibleItems.value.some((item) => item.id === id))
  if (selectedVisible) return selectedVisible
  return visibleItems.value[0]?.id || null
}

function moveSelectionByDirection(direction, options = {}) {
  if (pageItems.value.length === 0 || visibleItems.value.length === 0) return false
  const extend = options.extend === true

  const focusId = getKeyboardFocusItemId()
  if (!focusId) return false

  const currentGlobalIndex = visibleItems.value.findIndex((item) => item.id === focusId)
  if (currentGlobalIndex === -1) return false

  let nextGlobalIndex = currentGlobalIndex
  if (direction === 'left') {
    nextGlobalIndex = currentGlobalIndex - 1
  } else if (direction === 'right') {
    nextGlobalIndex = currentGlobalIndex + 1
  } else if (direction === 'up') {
    nextGlobalIndex = currentGlobalIndex - albumColumns.value
  } else if (direction === 'down') {
    nextGlobalIndex = currentGlobalIndex + albumColumns.value
  } else {
    return false
  }

  if (nextGlobalIndex < 0 || nextGlobalIndex >= visibleItems.value.length) return false

  closeAllMenus()
  const targetItem = visibleItems.value[nextGlobalIndex]
  if (!targetItem) return false
  const nextAnchorId = extend ? (rangeAnchorId.value || focusId || targetItem.id) : targetItem.id
  const nextSelectionIds = extend
    ? buildRangeSelection(nextAnchorId, targetItem.id)
    : [targetItem.id]

  const targetPage = Math.floor(nextGlobalIndex / pageSize.value) + 1
  if (targetPage === page.value) {
    applySelectionOrder(nextSelectionIds, {
      anchorId: nextAnchorId,
      focusId: targetItem.id
    })
    return true
  }

  pendingSelectionState.value = {
    ids: nextSelectionIds,
    anchorId: nextAnchorId,
    focusId: targetItem.id
  }
  page.value = targetPage
  return true
}

function prevPage() {
  if (page.value > 1) {
    page.value -= 1
  }
}

function nextPage() {
  if (page.value < totalPages.value) {
    page.value += 1
  }
}

function goToPage() {
  const nextPage = Number(pageInput.value)
  if (!Number.isFinite(nextPage)) {
    pageInput.value = page.value
    return
  }
  page.value = Math.min(totalPages.value, Math.max(1, nextPage))
}

function getCategoryByName(name) {
  return categories.value.find((cat) => cat.name === name)
}

async function ensureCategory(name, color = '') {
  const normalized = String(name || '').trim()
  if (!normalized) {
    return null
  }
  const existing = getCategoryByName(normalized)
  if (existing) {
    return existing
  }
  const category = {
    id: generateCategoryId(),
    name: normalized,
    color: color || getAutoColor(),
    lineWidth: 2,
    hidden: false
  }
  categories.value = [...categories.value, category]
  if (props.inline) emit('categories-change', cloneCategories())
  await persistCategories()
  return category
}

async function persistCategories() {
  await saveTaskCategories(resolvedTaskId.value, cloneCategories())
}

function buildAnnotationSnapshot(data, overrides = {}) {
  return {
    regions: overrides.regions ?? (Array.isArray(data.regions) ? data.regions : []),
    messages: ensureDefaultMessages(overrides.messages ?? data.messages),
    status: overrides.status ?? (data.status || ''),
    tool_type: data.tool_type || 'rectangle',
    categories: overrides.categories ?? cloneCategories(),
    image_width: overrides.image_width ?? (data.image_width || 0),
    image_height: overrides.image_height ?? (data.image_height || 0)
  }
}

async function saveAnnotationSnapshot(item, data, overrides = {}, source = 'data-update') {
  const payload = buildAnnotationSnapshot(data, overrides)
  await saveAnnotation(resolvedTaskId.value, item.id, payload)
  setAnnotationEntry(item.id, payload, source)
}

function getSingleSelectedItem() {
  if (selectedIds.value.size !== 1) return null
  const itemId = selectionOrder.value[0]
  return items.value.find((item) => item.id === itemId) || null
}

async function updateSelectedItemRegions(nextRegions, overrides = {}) {
  const selectedItem = getSingleSelectedItem()
  if (!selectedItem) {
    ElMessage.warning('请先在相册中单选一张图片')
    return false
  }

  const data = await ensureAnnotationData(selectedItem)
  const size = await ensureImageSize(selectedItem, data)
  const regions = Array.isArray(nextRegions)
    ? JSON.parse(JSON.stringify(nextRegions))
    : []

  await saveAnnotationSnapshot(selectedItem, data, {
    regions,
    status: overrides.status ?? (regions.length > 0 ? (data.status || 'annotated') : ''),
    categories: overrides.categories ?? cloneCategories(),
    image_width: overrides.image_width ?? (data.image_width || size.width || 0),
    image_height: overrides.image_height ?? (data.image_height || size.height || 0)
  }, overrides.selectionSource || 'data-update')
  return true
}

async function updateSelectedItemMessages(nextMessages, overrides = {}) {
  const selectedItem = getSingleSelectedItem()
  if (!selectedItem) {
    ElMessage.warning('请先在相册中单选一张图片')
    return false
  }

  const data = await ensureAnnotationData(selectedItem)
  const size = await ensureImageSize(selectedItem, data)
  const messages = ensureDefaultMessages(nextMessages)

  await saveAnnotationSnapshot(selectedItem, data, {
    messages,
    status: overrides.status ?? (data.status || ''),
    categories: overrides.categories ?? cloneCategories(),
    image_width: overrides.image_width ?? (data.image_width || size.width || 0),
    image_height: overrides.image_height ?? (data.image_height || size.height || 0)
  }, overrides.selectionSource || 'messages-update')
  return true
}

async function clearSelectedItemRegions() {
  const selectedItem = getSingleSelectedItem()
  if (!selectedItem) {
    ElMessage.warning('请先在相册中单选一张图片')
    return false
  }

  const data = await ensureAnnotationData(selectedItem)
  const size = await ensureImageSize(selectedItem, data)
  await saveAnnotationSnapshot(selectedItem, data, {
    regions: [],
    messages: [{ role: 'system', content: '' }],
    status: '',
    categories: cloneCategories(),
    image_width: data.image_width || size.width || 0,
    image_height: data.image_height || size.height || 0
  }, 'annotation-change')
  return true
}

function buildWholeImageRegion(category, width, height, previousRegion = null) {
  return {
    id: previousRegion?.id || generateRegionId(),
    type: 'rectangle',
    category: category.name,
    color: category.color,
    lineWidth: category.lineWidth || 2,
    visible: true,
    points: [
      { x: 0, y: 0 },
      { x: width, y: height }
    ],
    messages: Array.isArray(previousRegion?.messages) && previousRegion.messages.length > 0
      ? previousRegion.messages
      : [{ role: 'system', content: '' }]
  }
}

async function applyCategoryToSelected(categoryName) {
  const selectedItems = getSelectedItems()
  if (selectedItems.length === 0) {
    ElMessage.warning('请先选择图片')
    return
  }

  const category = await ensureCategory(categoryName)
  if (!category) {
    ElMessage.warning('请先选择类别')
    return
  }

  closeAllMenus()
  let successCount = 0

  for (const item of selectedItems) {
    const data = await ensureAnnotationData(item)
    const size = await ensureImageSize(item, data)
    if (!size.width || !size.height) {
      continue
    }
    const currentRegions = Array.isArray(data.regions) ? data.regions : []
    const previousRegion = props.multiClassifyMode ? null : (currentRegions[0] || null)
    const region = buildWholeImageRegion(category, size.width, size.height, previousRegion)
    const nextRegions = props.multiClassifyMode
      ? [...currentRegions, { ...region, id: generateRegionId() }]
      : [region]
    await saveAnnotationSnapshot(item, data, {
      regions: nextRegions,
      status: data.status || 'annotated',
      categories: cloneCategories(),
      image_width: size.width,
      image_height: size.height
    }, 'annotation-change')
    successCount += 1
  }

  if (successCount > 0) {
    ElMessage.success(`已完成 ${successCount} 张图片分类`)
  } else {
    ElMessage.warning('所选图片未能完成分类，请确认图片已正常加载')
  }
}

async function handleComplete() {
  await applyCategoryToSelected(selectedCategoryName.value)
}

function openEditLabelDialog() {
  if (selectedIds.value.size === 0) {
    ElMessage.warning('请先选择图片')
    return
  }
  const selectedItems = getSelectedItems()
  const allLabels = []
  selectedItems.forEach((item) => {
    const entry = annotationStore.value[item.id]
    if (entry?.categoryLabels && entry.categoryLabels.length > 0) {
      entry.categoryLabels.forEach(l => allLabels.push(l.name))
    } else if (entry?.categoryLabel) {
      allLabels.push(entry.categoryLabel)
    }
  })
  const uniqueLabels = Array.from(new Set(allLabels.filter(Boolean)))
  editCategoryName.value = uniqueLabels.length === 1
    ? uniqueLabels[0]
    : selectedCategoryName.value
  editLabelDialogVisible.value = true
  closeAllMenus()
}

async function confirmEditLabels() {
  await applyCategoryToSelected(editCategoryName.value)
  editLabelDialogVisible.value = false
}

async function handleClearLabels(options = {}) {
  const selectedItems = getSelectedItems()
  if (selectedItems.length === 0) {
    ElMessage.warning('请先选择图片')
    return { successCount: 0 }
  }

  closeAllMenus()
  let successCount = 0

  for (const item of selectedItems) {
    const data = await ensureAnnotationData(item)
    const size = await ensureImageSize(item, data)
    await saveAnnotationSnapshot(item, data, {
      regions: [],
      messages: [{ role: 'system', content: '' }],
      status: '',
      categories: cloneCategories(),
      image_width: data.image_width || size.width || 0,
      image_height: data.image_height || size.height || 0
    }, 'annotation-change')
    successCount += 1
  }

  if (options.showMessage !== false) {
    ElMessage.success(`已清除 ${successCount} 张图片的分类标签和问答数据`)
  }
  return { successCount }
}

async function handleDeleteSelected() {
  const selectedItems = getSelectedItems()
  if (selectedItems.length === 0) {
    ElMessage.warning('请先选择图片')
    return
  }

  closeAllMenus()
  try {
    await ElMessageBox.confirm(
      `确定删除选中的 ${selectedItems.length} 张图片及其标注数据？此操作不可恢复。`,
      '警告',
      { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  for (const item of selectedItems) {
    await deleteTaskItem(resolvedTaskId.value, item.id)
  }

  const deletedIds = new Set(selectedItems.map((item) => item.id))
  items.value = items.value.filter((item) => !deletedIds.has(item.id))

  const nextStore = { ...annotationStore.value }
  const nextSizeStore = { ...imageSizeStore.value }
  deletedIds.forEach((id) => {
    delete nextStore[id]
    delete nextSizeStore[id]
  })
  annotationStore.value = nextStore
  imageSizeStore.value = nextSizeStore

  if (props.inline) {
    emit('delete-items', Array.from(deletedIds))
  }

  clearSelection()
  normalizePage()
  await loadCurrentPageAnnotations()
  ElMessage.success('删除成功')
}

function openAddCategoryDialog() {
  editingCategory.value = {
    id: '',
    name: '',
    color: getAutoColor(),
    lineWidth: 2
  }
  editCategoryDialogVisible.value = true
}

function openEditCategoryDialog(category) {
  editingCategory.value = {
    id: category.id,
    name: category.name,
    color: category.color,
    lineWidth: category.lineWidth || 2
  }
  editCategoryDialogVisible.value = true
}

function handleCategorySelect(category) {
  selectedCategoryName.value = category.name
  closeCategoryContextMenu()
}

function openCategoryContextMenu(event, category) {
  closeContextMenu()
  contextMenuCategory.value = category
  categoryContextMenuPosition.value = { x: event.clientX, y: event.clientY }
  categoryContextMenuVisible.value = true
}

function editContextMenuCategory() {
  if (!contextMenuCategory.value) return
  openEditCategoryDialog(contextMenuCategory.value)
  closeCategoryContextMenu()
}

function getCategoryHiddenText() {
  return contextMenuCategory.value?.hidden ? '显示' : '隐藏'
}

async function toggleCategoryVisible() {
  const current = contextMenuCategory.value
  if (!current) return
  const index = categories.value.findIndex((cat) => cat.id === current.id)
  if (index < 0) return
  await preloadAlbumCategoryLabels()
  categories.value[index] = {
    ...categories.value[index],
    hidden: !categories.value[index].hidden
  }
  await persistCategories()
  if (props.inline) emit('categories-change', cloneCategories())
  pruneSelectionForVisibleItems()
  normalizePage()
  await loadCurrentPageAnnotations()
  closeCategoryContextMenu()
}

async function syncCategoryRenameAcrossItems(oldName, newCategory) {
  for (const item of items.value) {
    const data = await ensureAnnotationData(item)
    const regions = Array.isArray(data.regions) ? data.regions.map((region) => ({ ...region })) : []
    let changed = false
    regions.forEach((region) => {
      if (region.category === oldName || region.category === newCategory.name) {
        region.category = newCategory.name
        region.color = newCategory.color
        region.lineWidth = newCategory.lineWidth || 2
        changed = true
      }
    })
    if (changed) {
      await saveAnnotationSnapshot(item, data, { regions, categories: cloneCategories() })
    }
  }
}

async function syncCategoryDeleteAcrossItems(categoryName) {
  for (const item of items.value) {
    const data = await ensureAnnotationData(item)
    const currentRegions = Array.isArray(data.regions) ? data.regions : []
    const regions = currentRegions.filter((region) => region.category !== categoryName)
    if (regions.length !== currentRegions.length) {
      await saveAnnotationSnapshot(item, data, {
        regions,
        categories: cloneCategories(),
        status: regions.length > 0 ? data.status || 'annotated' : ''
      })
    }
  }
}

async function confirmEditCategory() {
  const name = editingCategory.value.name.trim()
  if (!name) {
    ElMessage.warning('类别名称不能为空')
    return
  }
  const duplicate = categories.value.find((cat) => cat.name === name)
  if (duplicate && duplicate.id !== editingCategory.value.id) {
    ElMessage.warning('该类别名称已存在')
    return
  }

  if (!editingCategory.value.id) {
    categories.value = [...categories.value, {
      id: generateCategoryId(),
      name,
      color: editingCategory.value.color || getAutoColor(),
      lineWidth: editingCategory.value.lineWidth || 2,
      hidden: false
    }]
    selectedCategoryName.value = name
    await persistCategories()
    if (props.inline) emit('categories-change', cloneCategories())
    editCategoryDialogVisible.value = false
    ElMessage.success('类别添加成功')
    return
  }

  const index = categories.value.findIndex((cat) => cat.id === editingCategory.value.id)
  if (index < 0) {
    editCategoryDialogVisible.value = false
    return
  }
  const oldName = categories.value[index].name
  categories.value[index] = {
    ...categories.value[index],
    name,
    color: editingCategory.value.color || categories.value[index].color,
    lineWidth: editingCategory.value.lineWidth || categories.value[index].lineWidth || 2
  }
  if (selectedCategoryName.value === oldName) {
    selectedCategoryName.value = name
  }
  await persistCategories()
  if (props.inline) emit('categories-change', cloneCategories())
  await syncCategoryRenameAcrossItems(oldName, categories.value[index])
  editCategoryDialogVisible.value = false
  closeCategoryContextMenu()
  ElMessage.success('类别更新成功')
}

async function deleteContextMenuCategory() {
  const current = contextMenuCategory.value
  if (!current) return
  try {
    await ElMessageBox.confirm(`确定删除类别"${current.name}"吗？已打上该类别的图片标签也会同步清除。`, '提示', {
      type: 'warning',
      confirmButtonText: '确定',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  categories.value = categories.value.filter((cat) => cat.id !== current.id)
  if (selectedCategoryName.value === current.name) {
    selectedCategoryName.value = categories.value[0]?.name || ''
  }
  await persistCategories()
  if (props.inline) emit('categories-change', cloneCategories())
  await syncCategoryDeleteAcrossItems(current.name)
  closeCategoryContextMenu()
  ElMessage.success('类别删除成功')
}

function openImportTemplateDialog() {
  selectedTemplateIds.value = []
  importSelectAll.value = false
  importSelectIndeterminate.value = false
  importTemplateDialogVisible.value = true
}

function handleImportSelectAll(val) {
  selectedTemplateIds.value = val ? availableTemplates.value.map((tpl) => tpl.id) : []
  importSelectIndeterminate.value = false
}

function handleImportCheckChange(ids) {
  const total = availableTemplates.value.length
  importSelectAll.value = total > 0 && ids.length === total
  importSelectIndeterminate.value = ids.length > 0 && ids.length < total
}

async function confirmImportTemplates() {
  const existingNames = new Set(categories.value.map((cat) => cat.name))
  const nextCategories = [...categories.value]
  let importedCount = 0
  for (const templateId of selectedTemplateIds.value) {
    const template = availableTemplates.value.find((tpl) => tpl.id === templateId)
    if (!template) continue
    for (const cat of template.categories || []) {
      if (!cat?.name || existingNames.has(cat.name)) continue
      nextCategories.push({
        id: generateCategoryId(),
        name: cat.name,
        color: cat.color || getAutoColor(),
        lineWidth: cat.lineWidth || 2,
        hidden: Boolean(cat.hidden)
      })
      existingNames.add(cat.name)
      importedCount += 1
    }
  }
  categories.value = nextCategories
  if (!selectedCategoryName.value && categories.value.length > 0) {
    selectedCategoryName.value = categories.value[0].name
  }
  await persistCategories()
  if (props.inline) emit('categories-change', cloneCategories())
  importTemplateDialogVisible.value = false
  if (importedCount > 0) {
    ElMessage.success(`成功导入 ${importedCount} 个新类别`)
  } else {
    ElMessage.info('所选模板中的类别均已存在，无需导入')
  }
}

function openSaveTemplateDialog() {
  if (categories.value.length === 0) {
    ElMessage.warning('当前没有类别，请先添加类别')
    return
  }
  newTemplateName.value = ''
  saveTemplateDialogVisible.value = true
}

async function confirmSaveTemplate() {
  const name = newTemplateName.value.trim()
  if (!name) {
    ElMessage.warning('请输入模板名称')
    return
  }
  const nextTemplates = [
    ...availableTemplates.value,
    {
      id: `tpl_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      name,
      categories: cloneCategories()
    }
  ]
  try {
    await saveAnnotationSettings({
      ...annotationSettings.value,
      category_templates: nextTemplates
    })
    annotationSettings.value = {
      ...annotationSettings.value,
      category_templates: nextTemplates
    }
    availableTemplates.value = nextTemplates
    saveTemplateDialogVisible.value = false
    ElMessage.success('类别模板保存成功')
  } catch {
    ElMessage.error('保存模板失败')
  }
}

function isInputElement(target) {
  if (!target) return false
  const tagName = target.tagName
  return ['INPUT', 'TEXTAREA', 'SELECT'].includes(tagName) || target.isContentEditable
}

async function handleKeydown(event) {
  if (isInputElement(event.target)) return
  if (editCategoryDialogVisible.value || importTemplateDialogVisible.value || saveTemplateDialogVisible.value || editLabelDialogVisible.value) return

  if (!props.inline) {
    if (event.key === 'ArrowLeft') {
      if (moveSelectionByDirection('left', { extend: event.shiftKey })) {
        event.preventDefault()
      }
      return
    }
    if (event.key === 'ArrowRight') {
      if (moveSelectionByDirection('right', { extend: event.shiftKey })) {
        event.preventDefault()
      }
      return
    }
    if (event.key === 'ArrowUp') {
      if (moveSelectionByDirection('up', { extend: event.shiftKey })) {
        event.preventDefault()
      }
      return
    }
    if (event.key === 'ArrowDown') {
      if (moveSelectionByDirection('down', { extend: event.shiftKey })) {
        event.preventDefault()
      }
      return
    }
  }

  if (event.key === 'A' || event.key === 'a') {
    event.preventDefault()
    prevPage()
    return
  }
  if (event.key === 'D' || event.key === 'd') {
    event.preventDefault()
    nextPage()
    return
  }
  if (event.key === 'Q' || event.key === 'q') {
    event.preventDefault()
    goToSingleMode()
    return
  }
  if (event.key === 'F' || event.key === 'f') {
    event.preventDefault()
    await handleComplete()
    return
  }
  if (event.key === 'E' || event.key === 'e') {
    event.preventDefault()
    openEditLabelDialog()
    return
  }
  if (event.key === 'Delete' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault()
    await handleDeleteSelected()
    return
  }
  if (event.key === 'Delete') {
    event.preventDefault()
    await handleClearLabels()
  }
}

function goToSettings() {
  router.push('/settings')
}

function goToSingleMode() {
  if (props.inline) {
    emit('close')
  } else {
    const targetId = selectionOrder.value[0] || returnItemId.value || items.value[0]?.id || ''
    router.push(targetId ? `/annotation/${resolvedTaskId.value}/${targetId}` : `/annotation/${resolvedTaskId.value}`)
  }
}

function goBack() {
  const targetId = returnItemId.value || items.value[0]?.id || ''
  router.push(targetId ? `/annotation/${resolvedTaskId.value}/${targetId}` : `/annotation/${resolvedTaskId.value}`)
}

function onItemDblClick(item) {
  emit('item-dblclick', item.id)
}

function navigateToPage(targetPage) {
  if (targetPage >= 1 && targetPage <= totalPages.value) {
    page.value = targetPage
  }
}

// Exposed methods for parent component
defineExpose({
  handleComplete,
  openEditLabelDialog,
  handleClearLabels,
  handleDeleteSelected,
  updateSelectedItemRegions,
  updateSelectedItemMessages,
  clearSelectedItemRegions,
  navigateToPage,
  moveSelectionByDirection,
  prevPage,
  nextPage,
  page,
  totalPages,
  selectedIds,
  clearSelection,
  selectItem: setSingleSelection,
  reloadItems: loadItems,
  reloadAnnotations: loadCurrentPageAnnotations
})

onMounted(async () => {
  if (props.inline) {
    categories.value = props.parentCategories.map(cat => ({ ...cat }))
    if (!selectedCategoryName.value && categories.value.length > 0) {
      selectedCategoryName.value = categories.value[0].name
    }
  } else {
    const isValid = await loadTaskInfo()
    if (!isValid) return
    await loadAnnotationSettingsData()
  }
  await loadItems()
  await loadCurrentPageAnnotations()
  // 如果有 pinnedItemId，自动选中该图片
  if (props.pinnedItemId && props.inline) {
    const pinnedId = String(props.pinnedItemId)
    const found = pageItems.value.find(item => String(item.id) === pinnedId)
    if (found) {
      setSingleSelection(found.id)
    }
  }
  window.addEventListener('keydown', handleKeydown)
  window.addEventListener('click', closeAllMenus)
  window.addEventListener('mouseup', handleWindowMouseUp)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
  window.removeEventListener('click', closeAllMenus)
  window.removeEventListener('mouseup', handleWindowMouseUp)
})
</script>

<style scoped>
:deep(.el-button:focus),
:deep(button:focus-visible),
button:focus-visible {
  outline: none;
  box-shadow: none;
}

/* Inline mode wrapper */
.album-inline-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: #ffffff;
  border-radius: 0;
}

.page-container {
  --page-bg: #eff6f1;
  --panel-bg: rgba(255, 255, 255, 0.96);
  --panel-border: #dddddd;
  --text-color: #333333;
  --green1: #4bb26b;
  --green2: #4bb240;
  --white: #f7fbf8;
  display: flex;
  flex-direction: column;
  height: 100vh;
  min-height: 0;
  padding: 2px;
  gap: 2px;
  box-sizing: border-box;
  background: var(--page-bg);
  color: var(--text-color);
  outline: none;
}

.page-header,
.view-footer,
.view-panel-base,
.view-center {
  background: var(--panel-bg);
  border: 1px solid var(--panel-border);
  border-radius: 5px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #4bb26b;
  color: #ffffff;
  margin: 1px;
  border-radius: 5px;
  height: 40px;
  padding: 15px;
}

.view-header-left,
.view-header-center,
.view-header-right {
  flex: 1;
  display: flex;
  align-items: center;
}

.view-header-center {
  justify-content: center;
  gap: 12px;
  flex-wrap: wrap;
}

.view-header-right {
  justify-content: flex-end;
}

.control-button,
.goback-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent;
  height: 30px;
  font-size: 14px;
  font-weight: 500;
  color: whitesmoke;
  outline: none;
}

.control-button:hover,
.goback-button:hover {
  font-weight: 700;
  background: transparent;
  color: #ffffff;
  transform: translateY(-1px);
}

.status-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  padding: 0 14px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 700;
  color: #ffffff;
}

.status-chip-input {
  width: 30px;
  padding: 0px 0px;
  border: 0px solid rgba(255, 255, 255, 0.3);
  border-radius: 2px;
  background: transparent;
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  text-align: center;
  outline: none;
  appearance: textfield;
}

.status-chip-input::-webkit-inner-spin-button,
.status-chip-input::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}

.status-chip-input:focus {
  border-color: rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.2);
  color: #ffffff;
}

.view-layout {
  flex: 1;
  display: grid;
  min-height: 0;
  gap: 2px;
}

.view-panel-base {
  position: relative;
  min-height: 0;
  padding: 5px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.panel-content {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  gap: 12px;
}

.panel-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
}

.panel-section-fill {
  flex: 1;
  min-height: 0;
}

.view-panel-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color);
  width: 100%;
  justify-content: flex-start;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.view-panel-title > span {
  flex-shrink: 0;
}

.category-title-label {
  cursor: pointer;
}

.category-title-label:hover {
  color: var(--green1);
}

.category-title-actions {
  display: flex;
  align-items: center;
  gap: 0;
}

.category-title-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}

.add-category-btn {
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0px;
  margin-right: 0;
  border-radius: 14px;
  border: none;
  background: transparent;
  color: #666666;
}

.add-category-btn:hover {
  background: #4bb26b;
  color: white;
}

.save-category-btn {
  align-items: right;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0px;
  margin-right: 0;
  border-radius: 14px;
  border: none;
  background: transparent;
  color: #666666;
}

.save-category-btn:hover {
  background: #4bb26b;
  color: white;
}

.data-item {
  flex: 1;
  overflow: auto;
  display: flex;
  flex-direction: column;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  padding: 1px;
}

.data-list-item {
  margin: 0;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 6px;
  border-radius: 4px;
  border: 1px solid var(--panel-border);
  transition: all 0.2s ease;
  cursor: pointer;
}

.data-list-item:hover {
  background: #f0f9f0;
  border-color: #4bb26b;
  color: var(--text-color);
}

.data-list-item.is-selected {
  background: #e8f5e9;
  border-color: #4bb26b;
  color: var(--text-color);
}

.data-list-item.is-hidden-cat {
  opacity: 0.55;
}

.category-info {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
}

.category-color-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 2px solid;
  flex-shrink: 0;
}

.category-name {
  font-size: 13px;
  color: var(--text-color);
  word-break: break-all;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-actions {
  display: flex;
  align-items: center;
}

.category-edit-btn {
  margin: 0;
  padding: 2px;
  width: 28px;
  height: 28px;
  border-radius: 14px;
  border: none;
  background: transparent;
  color: #666;
}

.category-edit-btn:hover {
  background: #4bb26b;
  color: white;
}

.category-empty,
.album-empty {
  font-size: 12px;
  color: #999;
  text-align: center;
  padding: 8px;
}

.panel-toggle-btn {
  width: 16px;
  height: 32px;
  position: absolute;
  top: 50%;
  border: none;
  cursor: pointer;
  border-radius: 4px;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  color: rgba(75, 75, 75, 0.6);
  background: transparent;
}

.panel-toggle-btn:hover {
  background: #666666;
  color: #fff;
}

.panel-toggle-left {
  right: 4px;
}

.panel-collapsed {
  position: relative;
  overflow: hidden;
}

.panel-collapsed .panel-content {
  display: none;
}

.panel-collapsed .panel-toggle-btn {
  position: relative;
  top: auto;
  transform: none;
  margin: auto;
}

.view-center {
  min-width: 0;
  min-height: 0;
  padding: 0px;
  display: flex;
  flex-direction: column;
}

.view-center-base {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: auto;
  border-radius: 0px;
  background: #ffffff;
  padding: 1px;
  border-radius: 5px;
}

.album-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0px;
  margin: 0px;
  flex-wrap: wrap;
  padding: 0px;
  background: #ffffff;
  flex-shrink: 0;
}

.album-toolbar-left,
.album-toolbar-right {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  color: #666666;
  font-size: 12px;
}

.album-toolbar-separator {
  color: #cccccc;
  margin: 0 2px;
  user-select: none;
}

.album-toolbar-meta {
  color: #666666;
  font-size: 12px;
  line-height: 24px;
}

.album-grid-container {
  flex: 1;
  margin: 0px;
  min-height: 0;
  overflow-y: auto;
  background: #fff;
  border-radius: 5px;
  border: 0px solid #ddd;
}

.album-grid {
  display: grid;
  gap: 4px;
  width: 100%;
  align-content: start;
  border-radius: 5px;
  border: 0px solid rgba(75, 178, 107, 0.14);
}

.album-card {
  border-radius: 4px;
  overflow: hidden;
  background: #f9fcfa;
  border: 1px solid rgba(75, 178, 107, 0.14);
  box-shadow: 0 3px 10px rgba(75, 178, 107, 0.08);
  transition: all 0.2s ease;
  cursor: pointer;
}

.album-card:hover {
  border-color: #4bb26b;
  background: #f4faf5;
  box-shadow: 0 6px 14px rgba(75, 178, 107, 0.14);
  transform: translateY(-1px);
}

.album-card.is-selected {
  background: #e6f4e9;
  border-color: #4bb26b;
  box-shadow: 0 0 0 2px rgba(75, 178, 107, 0.18);
}

.album-image-wrapper {
  position: relative;
  aspect-ratio: 4 / 3;
  overflow: hidden;
  background: #edf3ee;
  border-bottom: 1px solid rgba(75, 178, 107, 0.1);
}

.album-image {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
  pointer-events: none;
  user-select: none;
  -webkit-user-drag: none;
  background: #DCDCDC;
}

.album-tag {
  position: absolute;
  top: 0px;
  left: 0px;
  height: 20px;
  padding: 0px 2px;
  border-radius: 0px;
  color: #ffffff;
  font-size: 12px;
  font-weight: 500;
  max-width: calc(100% - 56px);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  z-index: 1;
}

.album-selected-badge {
  position: absolute;
  top: 0px;
  right: 0px;
  width: 20px;
  height: 20px;
  padding: 1px 2px;
  border-radius: 999px;
  background: rgba(75, 178, 107, 0.9);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
}

.album-card-footer {
  padding: 2px 0px;
}

.album-card-name {
  font-size: 11px;
  color: var(--text-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align: center;
}

.category-context-menu {
  position: fixed;
  background: #fff;
  border: 1px solid #ddd;
  border-radius: 6px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
  z-index: 9999;
  padding: 4px 0;
  min-width: 120px;
}

.context-menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  cursor: pointer;
  transition: background 0.2s ease;
  font-size: 14px;
}

.context-menu-item:hover {
  background: #f0f9f0;
}

.context-menu-item.is-disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.context-menu-item-danger {
  color: #f56c6c;
}

.context-menu-item-danger:hover {
  background: #fef0f0;
  color: #f56c6c;
}

.view-footer {
  position: relative;
  padding: 4px;
}

.footer-toggle-btn {
  position: absolute;
  top: -8px;
  left: 50%;
  width: 32px;
  height: 16px;
  font-size: 16px;
  border: none;
  border-radius: 4px;
  color: rgba(75, 75, 75, 0.6);
  background: transparent;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  transform: translateX(-50%);
}

.footer-toggle-btn:hover {
  background: #666666;
  color: #fff;
}

.footer-content {
  padding: 0;
}

.view-footer-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  flex-wrap: wrap;
  position: relative;
}

.footer-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: transparent;
  height: 30px;
  width: 110px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-color);
}

.footer-button:hover {
  font-weight: 700;
  background: transparent;
  color: var(--text-color);
  transform: translateY(-1px);
}

.footer-action {
  min-width: 50px;
  margin: 0px 5px;
}

.footer-right {
  position: absolute;
  right: 16px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 14px;
  color: #666;
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-dialog-content {
  padding: 1px 0;
}

.color-palette {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.color-palette-item {
  width: 30px;
  height: 30px;
  border-radius: 15px;
  cursor: pointer;
  border: 2px solid transparent;
  transition: all 0.2s ease;
}

.color-palette-item:hover {
  transform: scale(1.1);
  border-color: #333;
}

.color-palette-item.is-selected {
  border-color: #409eff;
  box-shadow: 0 0 4px #409eff;
}

:deep(.el-color-picker__trigger) {
  padding: 0;
  border-radius: 15px;
  border: 0px solid transparent;
}

:deep(.album-columns-dropdown .el-select-dropdown__item),
:deep(.album-columns-dropdown .el-select-dropdown__empty),
:deep(.category-filter-dropdown .el-select-dropdown__item),
:deep(.album-toolbar-right .el-select__wrapper),
:deep(.album-toolbar-right .el-select__selected-item) {
  font-size: 12px;
  justify-content: center;
  align-items: center;
  text-align: center;
}
:deep(.album-toolbar-right .el-select__wrapper) {
  padding: 0 6px;
  min-height: 24px;
  height: 24px;
  box-sizing: border-box;
}
:deep(.album-toolbar-right .el-select__tags) {
  max-width: 100%;
  flex-wrap: nowrap;
  overflow: hidden;
  white-space: nowrap;
}

:deep(.album-toolbar-right .el-select__tags-text) {
  white-space: nowrap;
}

:deep(.album-toolbar-right .el-select .el-tag) {
  margin-left: 10px;
  flex-shrink: 0;
  height: 18px;
}

:deep(.album-toolbar-right .el-select .el-tag .el-tag__content) {
  margin-left: 10px;
  font-size: 11px;
}

:deep(.album-toolbar-right .el-select .el-tag .el-tag__close) {
  margin-left: 10px;
}

:deep(.album-toolbar-right .el-select .el-tag .el-tag__close:hover) {
  margin-left: 10px;
}

.import-template-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: #666666;
}

.import-template-empty {
  text-align: center;
  color: #999999;
  padding: 16px 0 8px;
}

.import-template-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 14px;
}

.import-template-item {
  margin-right: 0;
}

.import-tpl-name {
  font-weight: 600;
  color: var(--text-color);
}

.import-tpl-count {
  color: #888888;
  margin-left: 6px;
}

.footer-collapsed {
  top: -2px;
  padding: 0px 0px !important;
  position: relative;
}

.footer-collapsed .footer-content {
  display: none;
}

@media (max-width: 1200px) {
  .album-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
  }
}

@media (max-width: 900px) {
  .view-layout {
    grid-template-columns: 1fr !important;
  }

  .view-panel-base {
    min-height: 220px;
  }

  .album-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
  }

  .footer-right {
    width: 100%;
    margin-left: 0;
    position: static;
    transform: none;
    text-align: center;
  }
}
</style>
