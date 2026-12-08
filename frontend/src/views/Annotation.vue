   <template>
  <div class="page-container" tabindex="0">
    <header class="page-header">
      <div class="view-header-left">
        <el-button class="goback-button" @click="goBack">
          <div style="font-size: 18px;padding-right: 4px"><</div>
          返回
        </el-button>
      </div>
      <div class="view-header-center">
        <template v-if="albumMode">
          <el-button class="control-button" @click="albumPrevPage">
            <div style="font-size: 18px;padding-right: 4px"><</div>
            上一页 (A)
          </el-button>
          <span class="status-chip">
            <input
              class="status-chip-input"
              type="number"
              :min="1"
              :max="albumPageInfo.totalPages"
              :value="albumPageInfo.page"
              @keydown.enter="albumGoToPage($event)"
              @blur="albumGoToPage($event)"
            />
            / <span class="status-chip-input">{{ albumPageInfo.totalPages }}</span>
          </span>
          <el-button class="control-button" @click="albumNextPage">
            下一页 (D)
            <div style="font-size: 18px;padding-right: 4px">></div>
          </el-button>
        </template>
        <template v-else>
        <el-button class="control-button" @click="prevItem">
          <div style="font-size: 18px;padding-right: 4px"><</div>
          上一张 (A)
        </el-button>
        <span class="status-chip" v-if="isFrameVideoTask">
          <input
            class="status-chip-input"
            type="number"
            :min="annotatedFrames.length ? 1 : 0"
            :max="annotatedFrames.length || 1"
            :value="annotatedFrameIndex"
            @keydown.enter="goToVideoFrame($event)"
            @blur="goToVideoFrame($event)"
          />
          / <span class="status-chip-input">{{ annotatedFrames.length }}</span>
        </span>
        <span class="status-chip" v-else>
          <input
            class="status-chip-input"
            type="number"
            :min="1"
            :max="items.length || 1"
            :value="currentIndex + 1"
            @keydown.enter="goToItem($event)"
            @blur="goToItem($event)"
          />
          / <span class="status-chip-input">{{ items.length || 0 }}</span>
        </span>
        <el-button class="control-button" @click="nextItem">
          下一张 (D)
          <div style="font-size: 18px;padding-right: 4px">></div>
        </el-button>
        </template>
      </div>
      <div class="view-header-right">
        <el-button class="control-button" @click="goToSettings">
          <div style="font-size: 18px;">⚙</div>
          标注设置
        </el-button>
      </div>
    </header>

    <div class="view-left" :style="viewGridColumnsStyle">
      <aside class="view-panel-base" :class="{ 'panel-collapsed': leftPanelCollapsed }">
        <button class="panel-toggle-btn panel-toggle-left" @click="leftPanelCollapsed = !leftPanelCollapsed" :title="leftPanelCollapsed ? '展开左面板' : '折叠左面板'">
          {{ leftPanelCollapsed ? '▶' : '◀' }}
        </button>
        <div class="panel-content" v-show="!leftPanelCollapsed">
        <section v-if="canDraw" class="panel-section">
          <div class="view-panel-title">✏️ 标注工具</div>
          <div class="data-item">
            <el-button
                v-for="toolOption in toolOptions"
                :key="toolOption.value"
                class="data-list-item"
                :class="{'is-selected': currentTool === toolOption.value }"
                @click="selectTool(toolOption.value)"
            >
              <img :src="toolOption.icon" class="tool-icon" />
              {{ toolOption.label }}
            </el-button>
          </div>
        </section>

        <section class="panel-section">
          <div class="view-panel-title">
            <span class="category-title-label" title="点击从模板导入类别" @click="openImportTemplateDialog">♊ 标注类别</span>
            <div class="category-title-actions">
              <el-button class="save-category-btn" @click="openSaveTemplateDialog" title="保存为类别模板">
                🖫
              </el-button>
              <el-button class="add-category-btn" @click="openAddCategory" title="添加类别">
                ➕︎
              </el-button>
            </div>
          </div>
          <div class="data-item" @click="closeContextMenu">
            <div
                v-for="cat in categories"
                :key="cat.id"
                class="data-list-item"
                :class="{'is-selected': lastSelectedCategory === cat.name, 'is-hidden-cat': cat.hidden}"
                @click="handleCategorySelect(cat)"
                @dblclick="openEditCategory(cat)"
                @contextmenu.prevent="openContextMenu($event, cat)"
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
                    @click="openEditCategory(cat)"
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
                ref="categoryMenuRef"
                v-if="contextMenuVisible"
                class="category-context-menu"
                :style="{left: contextMenuPosition.x + 'px', top: contextMenuPosition.y + 'px'}"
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
            <div
                ref="regionMenuRef"
                v-if="regionContextMenuVisible"
                class="category-context-menu"
                :style="{left: regionContextMenuPosition.x + 'px', top: regionContextMenuPosition.y + 'px'}"
                @click.stop
            >
              <template v-if="effectiveHasRegionSelected">
                <div class="context-menu-item" @click="editRegionContextMenu">
                  <el-icon>
                    <EditPen/>
                  </el-icon>
                  <span>编辑</span>
                </div>
                <div
                    v-if="canTrackRegion"
                    class="context-menu-item"
                    @click="trackRegionContextMenu"
                >
                  <el-icon>
                    <VideoCamera/>
                  </el-icon>
                  <span>跟踪</span>
                </div>
                <div class="context-menu-item" @click="copyRegionContextMenu">
                  <el-icon>
                    <DocumentChecked/>
                  </el-icon>
                  <span>复制</span>
                </div>
                <div
                    class="context-menu-item"
                    :class="{'is-disabled': !canPasteCurrentRegionList}"
                    @click="canPasteCurrentRegionList && pasteRegionContextMenu()"
                >
                  <el-icon>
                    <DocumentChecked/>
                  </el-icon>
                  <span>粘贴</span>
                </div>
                <div class="context-menu-item" @click="toggleRegionVisible">
                  <el-icon v-if="activeRegionContextMenuRegion && activeRegionContextMenuRegion.visible !== false">
                    <Hide/>
                  </el-icon>
                  <el-icon v-else>
                    <View/>
                  </el-icon>
                  <span>{{ activeRegionContextMenuRegion && activeRegionContextMenuRegion.visible !== false ? '隐藏' : '显示' }}</span>
                </div>
                <div class="context-menu-item context-menu-item-danger" @click="deleteRegionContextMenu">
                  <el-icon>
                    <Delete/>
                  </el-icon>
                  <span>删除</span>
                </div>
              </template>
              <template v-else>
                <div
                    class="context-menu-item"
                    :class="{'is-disabled': !canPasteCurrentRegionList}"
                    @click="canPasteCurrentRegionList && pasteRegionContextMenu()"
                >
                  <el-icon>
                    <DocumentChecked/>
                  </el-icon>
                  <span>粘贴</span>
                </div>
              </template>
            </div>
          </Teleport>
        </section>

        <section class="panel-section panel-section-fill">
          <div class="view-panel-title">
            <span>🔆 标注列表</span>
            <div class="category-title-actions">
              <el-button
                  class="del-data-btn"
                  :disabled="albumMode ? !albumHasSingleSelectedItem : false"
                  @click="handleRegionListClear"
                  :title="albumMode ? '清空当前图片标注列表' : '清空标注列表'"
              >
                <el-icon><Delete/></el-icon>
              </el-button>
            </div>
          </div>
          <div
              class="data-item-end"
              @click="closeAnyRegionContextMenu"
              @contextmenu.prevent="openCurrentRegionContextMenuOnEmpty($event)"
          >
            <!-- 相册模式：显示选中图片的标注并支持列表交互 -->
            <template v-if="albumMode">
              <div
                  v-for="(region, index) in albumSelectedRegions"
                  :key="region.id || `${region.type}-${index}`"
                  class="data-list-item"
                  tabindex="0"
                  :data-album-region-index="index"
                  :class="{ 'is-selected': albumSelectedRegionIndex === index || albumMultiSelectedIndices.has(index), 'is-hidden-region': region.visible === false }"
                  @click="onAlbumRegionListClick($event, index)"
                  @dblclick="openRegionCategoryEditor(index)"
                  @contextmenu.prevent.stop="openCurrentRegionContextMenu($event, index)"
                  @keydown.up.stop.prevent="moveAlbumRegionListSelection('up')"
                  @keydown.down.stop.prevent="moveAlbumRegionListSelection('down')"
              >
                <div class="region-info">
                  <span
                      class="region-color-dot"
                      :style="{ backgroundColor: getCategoryColor(region.category), borderColor: getCategoryColor(region.category) }"
                  >{{ getRegionDataBadge(region) }}</span>
                  <img :src="getRegionTypeIcon(region.type || 'rectangle')" class="region-type-icon" />
                  <span class="region-list-text" :title="region.category || `标注${index + 1}`">{{ region.category || `标注${index + 1}` }}</span>
                </div>
                <div class="region-actions">
                  <el-button
                      class="category-edit-btn"
                      title="置顶"
                      @click.stop="moveAlbumRegionToTop(index)"
                  >
                    <el-icon>
                      <Top/>
                    </el-icon>
                  </el-button>
                </div>
              </div>
            </template>
            <!-- 单图模式：原有交互列表 -->
            <template v-else>
            <div
                v-for="(region, index) in regions"
                :key="region.id || `${region.type}-${index}`"
                class="data-list-item"
                :data-region-index="index"
                :class="{ 'is-selected': selectedRegionIndex === index || multiSelectedIndices.has(index), 'is-dragging': dragIndex === index, 'is-hidden-region': region.visible === false, 'segment-list-item': isVideoSegTask }"
                :draggable="true"
                @click="onRegionListClick($event, index)"
                @dblclick="openRegionCategoryEditor(index)"
                @contextmenu.prevent.stop="openCurrentRegionContextMenu($event, index)"
                @dragstart="onDragStart($event, index)"
                @dragover.prevent="onDragOver($event, index)"
                @drop="onDrop($event, index)"
                @dragend="onDragEnd"
            >
              <template v-if="isVideoSegTask">
                <div class="segment-region-info">
                  <div class="segment-region-main">
                    <span
                        class="region-color-dot"
                        :style="{ backgroundColor: getCategoryColor(region.category), borderColor: getCategoryColor(region.category) }"
                    >{{ getRegionDataBadge(region) }}</span>
                    <span class="segment-region-category" :title="getVideoSegLabel(region, index)">
                      {{ getVideoSegLabel(region, index) }}
                    </span>
                  </div>
                  <div class="segment-region-meta">
                    [<span>{{ formatSegmentTime(region.startTime) }}</span>-
                    <span>{{ formatSegmentTime(region.endTime) }}</span>]&nbsp;
                    <span>{{ formatSegmentDuration(region) }}</span>
                  </div>
                </div>
                <div class="region-actions">
                  <el-button
                      class="category-edit-btn"
                      title="置顶"
                      @click.stop="moveRegionToTop(index)"
                  >
                    <el-icon>
                      <Top/>
                    </el-icon>
                  </el-button>
                </div>
              </template>
              <template v-else>
                <div class="region-info">
                  <span
                      class="region-color-dot"
                      :style="{ backgroundColor: getCategoryColor(region.category), borderColor: getCategoryColor(region.category) }"
                  >{{ getRegionDataBadge(region) }}</span>
                  <img :src="getRegionTypeIcon(region.type)" class="region-type-icon" />
                  <span class="region-list-text" :title="getRegionLabel(region, index)">{{ getRegionLabel(region, index) }}</span>
                </div>
                <div class="region-actions">
                  <el-button
                      class="category-edit-btn"
                      title="置顶"
                      @click.stop="moveRegionToTop(index)"
                  >
                    <el-icon>
                      <Top/>
                    </el-icon>
                  </el-button>
                </div>
              </template>
            </div>
            </template>
          </div>
        </section>
      </div>
      </aside>

      <main class="view-center">
        <div class="view-center-base" @dblclick="onCanvasDblClick">
          <!-- 相册模式 -->
          <ImageClassify
            v-if="albumMode"
            ref="albumRef"
            :inline="true"
            :task-id="taskId"
            :parent-categories="categories"
            :parent-selected-category="lastSelectedCategory"
            :multi-classify-mode="multiClassifyMode"
            :pinned-item-id="currentItem?.id"
            :initial-columns="albumColumns"
            :initial-rows="albumRows"
            @item-dblclick="onAlbumItemDblClick"
            @close="albumMode = false"
            @categories-change="onAlbumCategoriesChange"
            @selected-category-change="onAlbumSelectedCategoryChange"
            @delete-items="onAlbumDeleteItems"
            @page-info-change="albumPageInfo = $event"
            @columns-change="albumColumns = $event"
            @selection-change="onAlbumSelectionChange"
          />
          <template v-else>
          <template v-if="isVideoDetTask">
            <VideoDetPlayer
                ref="videoDetPlayerRef"
                :video-url="currentItem?.url || ''"
                :annotated-frames="annotatedFrames"
                :frame-step="videoStep"
                :playback-speed="playbackSpeed"
                :fps="videoFps"
                :total-frames="videoTotalFrames"
                :before-frame-display="onVideoFrameBeforeDisplay"
                @frame-change="onVideoFrameChange"
                @play-state-change="isVideoPlaying = $event"
            >
              <!--绘图面板-->
              <AnnotationCanvas
                  ref="canvasRef"
                  v-if="currentFrameData"
                  :video-frame="currentFrameData"
                  :regions="canvasRegions"
                  :temp-region-count="tempRegions.length"
                  :tool="currentTool"
                  :categories="categories"
                  :selected-region-index="selectedRegionIndex"
                  :multi-selected-indices="multiSelectedIndices"
                  :current-category="lastSelectedCategory"
                  :interaction-mode="effectiveInteractionMode"
                  :allow-geometry-edit="canDraw"
                  auto-fit-mode="always"
                  :scale="scale"
                  :offset-x="offsetX"
                  :offset-y="offsetY"
                  @update:scale="scale = $event"
                  @update:offsetX="offsetX = $event"
                  @update:offsetY="offsetY = $event"
                  @region-drawn="addNewRegion"
                  @polygon-complete="addNewRegion"
                  @region-selected="onRegionSelected"
                  @region-multi-select="onRegionMultiSelect"
                  @edit-region-category="openEditRegionCategory"
                  @region-context-menu="onRegionContextMenu"
                  @region-edit-end="onRegionEditEnd"
                  @point-delete="onPointDelete"
                  @polygon-split="onPolygonSplit"
                  @edge-add-point="onEdgeAddPoint"
                  @toggle-interaction-mode="toggleInteractionMode"
                  @image-loaded="onCanvasLoaded"
                  :ai-mode="canUseAi && aiMode && aiSubMode === 'ai'"
                  :ai-points="aiPoints"
                  :ai-regions="aiRegions"
                  :ai-predicting="aiPredicting"
                  @ai-point-add="onAiPointAdd"
                  @ai-point-undo="onAiPointUndo"
                  @ai-clear-points="onAiClearPoints"
              />
            </VideoDetPlayer>
          </template>
          <template v-else-if="isVideoSegTask">
            <VideoSegPlayer
                ref="videoSegPlayerRef"
                :video-url="currentItem?.url || ''"
                :playback-speed="playbackSpeed"
                :fps="videoFps"
                :total-frames="videoTotalFrames"
                :segments="regions"
                :selected-segment-index="selectedRegionIndex"
                @play-state-change="isVideoPlaying = $event"
                @select-segment="onVideoSegSegmentSelect"
                @segment-create="onVideoSegCreate"
                @segment-update="onVideoSegUpdate"
                @segment-context-menu="onVideoSegContextMenu"
                @segment-dblclick="openEditRegionCategory"
            />
          </template>
          <!--绘图面板-->
          <AnnotationCanvas
              ref="canvasRef"
              v-else
              :image-url="currentItem?.url || ''"
              :regions="singleImageCanvasRegions"
              :tool="currentTool"
              :categories="categories"
              :selected-region-index="selectedRegionIndex"
              :multi-selected-indices="multiSelectedIndices"
              :current-category="lastSelectedCategory"
              :interaction-mode="effectiveInteractionMode"
              :allow-geometry-edit="canDraw"
              :scale="scale"
              :offset-x="offsetX"
              :offset-y="offsetY"
              @update:scale="scale = $event"
              @update:offsetX="offsetX = $event"
              @update:offsetY="offsetY = $event"
              @region-drawn="addNewRegion"
              @polygon-complete="addNewRegion"
              @region-selected="onRegionSelected"
              @region-multi-select="onRegionMultiSelect"
              @edit-region-category="openEditRegionCategory"
              @region-context-menu="onRegionContextMenu"
              @region-edit-end="onRegionEditEnd"
              @point-delete="onPointDelete"
              @polygon-split="onPolygonSplit"
              @edge-add-point="onEdgeAddPoint"
              @toggle-interaction-mode="toggleInteractionMode"
              @image-loaded="onCanvasLoaded"
              :ai-mode="canUseAi && aiMode && aiSubMode === 'ai'"
              :ai-points="aiPoints"
              :ai-regions="aiRegions"
              :ai-predicting="aiPredicting"
              @ai-point-add="onAiPointAdd"
              @ai-point-undo="onAiPointUndo"
              @ai-clear-points="onAiClearPoints"
          />
          </template>
        </div>
      </main>

      <div
          v-if="showQuestionPanel && !rightPanelCollapsed"
          class="panel-resizer"
          title="拖动调整问答 / JEV 面板宽度"
          @pointerdown="startQaPanelResize"
      ></div>

      <aside v-if="showQuestionPanel" ref="qaAsideRef" class="view-panel-base" :class="{ 'panel-collapsed': rightPanelCollapsed }">
        <button class="panel-toggle-btn panel-toggle-right" @click="rightPanelCollapsed = !rightPanelCollapsed" :title="rightPanelCollapsed ? '展开右面板' : '折叠右面板'">
          {{ rightPanelCollapsed ? '◀' : '▶' }}
        </button>
        <div class="panel-content" v-show="!rightPanelCollapsed">
        <section class="panel-section panel-section-fill panel-section--qa">
          <div class="view-panel-title">
            <span>{{ isJevTask ? '🎯 JEV面板' : '🙆🏻‍♂️ VQA面板' }}</span>
            <span
                class="qa-mode-badge"
                :class="effectiveQaIsTarget ? 'qa-mode-target' : 'qa-mode-image'"
                :title="'点击复制当前面板数据'"
                @click="copyQaPanelData"
            >
              {{ qaModeLabel }}
            </span>
          </div>
          <div class="qa-wrapper">
            <JEVPanel
                v-if="isJevTask"
                :jev="effectiveQaJev"
                :file-name="effectiveQaFileName"
                :is-video-task="isVideoItem"
                @update:jev="onJevUpdate"
            />
            <VQAPanel
                v-else
                ref="qaPanelRef"
                :messages="effectiveQaMessages"
                :file-name="effectiveQaFileName"
                :system-prompt-options="systemPromptOptions"
                :question-options="questionOptions"
                :is-video-task="isVideoItem"
                @update:messages="albumMode ? onAlbumMessagesUpdate($event) : onMessagesUpdate($event)"
                @ai-generate="albumMode ? onAlbumAiGenerate($event) : onAiGenerate($event)"
            />
          </div>
        </section>
      </div>
      </aside>
    </div>
    <!-- 底部栏操作栏按钮 -->
    <footer class="view-footer" :class="{ 'footer-collapsed': footerCollapsed }">
      <button class="footer-toggle-btn" @click="footerCollapsed = !footerCollapsed" :title="footerCollapsed ? '展开底部栏' : '折叠底部栏'">
        {{ footerCollapsed ? '▲' : '▼' }}
      </button>
      <div class="footer-content" v-show="!footerCollapsed">
      <div class="view-footer-actions">
        <!-- AI辅助标注 -->
        <div v-if="canUseAi && !albumMode" class="footer-ai-switch" @click="onAiButtonClick" :title="aiMode ? '退出AI辅助模式' : '进入AI辅助模式'">
          <span class="footer-ai-switch-label">AI</span>
          <span class="footer-ai-switch-track" :class="{ 'is-on': aiMode, 'is-predicting': aiPredicting }">
            <span class="footer-ai-switch-thumb"></span>
          </span>
          <span class="footer-ai-switch-status">{{ aiMode ? (aiPredicting ? '预测中...' : '') : '' }}</span>
        </div>
        <div v-if="isImageClassificationTask" class="footer-ai-switch" @click="multiClassifyMode = !multiClassifyMode" :title="multiClassifyMode ? '切换为单类别标注' : '切换为多类别标注'">
          <span class="footer-ai-switch-label">多类别</span>
          <span class="footer-ai-switch-track" :class="{ 'is-on': multiClassifyMode }">
            <span class="footer-ai-switch-thumb"></span>
          </span>
        </div>

        <!-- 相册模式切换按钮（仅图片分类任务） -->
        <template v-if="isImageClassificationTask">
          <el-button
              v-if="!albumMode"
              class="footer-button footer-action"
              @click="toggleAlbumMode"
          >
            🖼 相册模式(Q)
          </el-button>
          <el-button
              v-else
              class="footer-button footer-action"
              @click="albumMode = false"
          >
            🖼 单图模式(Q)
          </el-button>
        </template>

        <!-- 相册模式专用按钮 -->
        <template v-if="albumMode">
          <el-button
              class="footer-button footer-action"
              :disabled="albumPageInfo.selectedCount === 0"
              @click="albumHandleComplete"
          >
            √ 完成(F)
          </el-button>
          <el-button
              class="footer-button footer-action"
              :disabled="albumPageInfo.selectedCount === 0"
              @click="albumHandleEdit"
          >
            ✎ 修改(E)
          </el-button>

        <el-button
            class="footer-button footer-action"
            @click="handleSaveAction"
        >
          🖫 保存(Ctrl+S)
        </el-button>
          <el-button
              class="footer-button footer-action"
              :disabled="albumPageInfo.selectedCount === 0"
              @click="albumHandleClear"
          >
            🗑 清除(Del)
          </el-button>
        </template>


        <!-- 单图模式按钮（非图片分类任务或单图模式） -->
        <template v-if="!albumMode">
        <el-button
            v-if="canDraw"
            class="footer-button footer-action"
            :class="{ 'is-edit-mode': interactionMode === 'edit' || aiSubMode === 'edit', 'ai-active': aiMode }"
            @click="toggleInteractionMode"
        >
          {{ aiMode ? (aiSubMode === 'ai' ? '🤖 AI' : '🖱️ 编辑') : (interactionMode === 'draw' ? '✐ 绘图' : '🖱️ 编辑') }}(Alt/F)
        </el-button>
        <el-button
            v-if="!isVideoSegTask"
            class="footer-button footer-action"
            :class="{ 'is-ai-confirm': aiMode && aiRegions.length > 0 }"
            :loading="saving"
            @click="onFooterComplete"
            :title="aiMode ? '确认AI预测为正式标注' : '完成当前绘制'"
        >
          {{ saving ? '保存中...' : '√ 完成(F)' }}
        </el-button>
        <el-button
            v-if="!isImageClassificationTask && !isVideoSegTask"
            class="footer-button footer-action"
            @click="cancelCurrentDrawing"
            title="取消当前绘制"
        >
          ✕ 取消(ESC)
        </el-button>

        <el-button
            v-if="isImageClassificationTask"
            class="footer-button footer-action"
            :disabled="regions.length === 0"
            @click="handleSingleImageClassificationEdit"
        >
          ✎ 修改(E)
        </el-button>

        <el-button
            class="footer-button footer-action"
            @click="handleSaveAction"
        >
          🖫 保存(Ctrl+S)
        </el-button>
        <el-button
            class="footer-button footer-action"
            @click="handleClearOrDelete"
        >
          {{ isVideoSegTask ? '🗑 删除分段(Del)' : '🗑 清除(Del)' }}
        </el-button>
        <el-button
            v-if="isVideoSegTask"
            class="footer-button footer-action"
            @click="addVideoSegLeftBoundary"
        >
          [ 左分割线
        </el-button>
        <el-button
            v-if="isVideoSegTask"
            class="footer-button footer-action"
            @click="addVideoSegRightBoundary"
        >
          ] 右分割线
        </el-button>
        <el-button
            v-if="isVideoDetTask || isVideoSegTask"
            class="footer-button footer-action"
            @click="activeVideoPlayerRef?.togglePlay()"
        >
          {{ isVideoPlaying ? '⏸ 暂停(Space)' : '▶ 播放(Space)' }}
        </el-button>
        </template>

        <el-button
            v-if="albumMode || !isVideoItem"
            class="footer-button footer-action"
            :disabled="albumMode ? albumPageInfo.selectedCount === 0 : false"
            @click="handleDeleteItemAction"
        >
          🗑 删图(Ctrl+Del)
        </el-button>
        <!-- <el-button
            v-if="isVideoItem"
            class="footer-button footer-action"
            @click="videoDetPlayerRef?.prevFrame()"
        >
          ◀ 上一帧
        </el-button>
        <el-button
            v-if="isVideoItem"
            class="footer-button footer-action"
            @click="videoDetPlayerRef?.nextFrame()"
        >
          ▶ 下一帧
        </el-button> -->
        <div class="footer-right">
          {{ currentItem?.name || '' }}
        </div>
      </div>
      </div>
    </footer>

    <!-- 选择类别弹窗 -->
    <el-dialog
        v-model="categoryDialogVisible"
        title="请选择标注类别"
        width="400px"
        :close-on-click-modal="false"
        @close="onCategoryDialogClose"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="名称">
            <el-select
                v-model="selectedCategoryName"
                filterable
                allow-create
                default-first-option
                placeholder="请选择或输入类别名称"
                style="width: 100%"
                @change="onCategorySelectChange"
            >
              <el-option
                  v-for="cat in categories"
                  :key="cat.id"
                  :label="cat.name"
                  :value="cat.name"
              >
                <div class="category-option">
                  <span
                      class="category-option-dot"
                      :style="{ backgroundColor: cat.color }"
                  />
                  <span>{{ cat.name }}</span>
                </div>
              </el-option>
            </el-select>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button type="primary" @click="categoryDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCategorySelection">确定</el-button>
      </template>
    </el-dialog>

    <!-- 编辑/添加类别弹窗 -->
    <el-dialog
        v-model="editCategoryDialogVisible"
        :title="editingCategory.id ? '编辑类别' : '添加类别'"
        width="400px"
        :close-on-click-modal="false"
        :style="{
          position: 'fixed',
          margin: '0',
          left: editCategoryDialogPosition.x + 'px',
          top: editCategoryDialogPosition.y + 'px'
        }"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="名称">
            <el-input v-model="editingCategory.name" placeholder="请输入类别名称"/>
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
            <el-color-picker v-model="editingCategory.color" show-alpha/>
          </el-form-item>
          <el-form-item label="线条">
            <el-slider v-model="editingCategory.lineWidth" :min="1" :max="10" :step="1" show-stops/>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="editCategoryDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditCategory">确定</el-button>
      </template>
    </el-dialog>

    <!-- 修改标注类别弹窗 -->
    <el-dialog
        v-model="editRegionCategoryDialogVisible"
        title="修改标注类别"
        width="400px"
        :close-on-click-modal="false"
        :style="{
          position: 'fixed',
          margin: '0',
          left: editRegionCategoryDialogPosition.x + 'px',
          top: editRegionCategoryDialogPosition.y + 'px'
        }"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="类别">
            <el-select
                v-model="editingRegionCategory"
                filterable
                allow-create
                default-first-option
                placeholder="请选择或输入类别名称"
                style="width: 100%"
            >
              <el-option
                  v-for="cat in categories"
                  :key="cat.id"
                  :label="cat.name"
                  :value="cat.name"
              >
                <div class="category-option">
                  <span
                      class="category-option-dot"
                      :style="{ backgroundColor: cat.color }"
                  />
                  <span>{{ cat.name }}</span>
                </div>
              </el-option>
            </el-select>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="editRegionCategoryDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditRegionCategory">确定</el-button>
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
            <el-input
                v-model="newTemplateName"
                placeholder="请输入模板名称"
                maxlength="20"
            />
          </el-form-item>
        </el-form>
        <p class="import-template-desc">
          将当前标注任务的 {{ categories.length }} 个类别保存为一个类别模板，保存后可在其他任务中导入使用。
        </p>
      </div>
      <template #footer>
        <el-button @click="saveTemplateDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmSaveTemplate">
          保存
        </el-button>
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
          <el-checkbox
              v-model="importSelectAll"
              :indeterminate="importSelectIndeterminate"
              @change="handleImportSelectAll"
          >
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
                <span class="import-tpl-count">({{ tpl.categories.length }} 个类别)</span>
              </el-checkbox>
            </div>
          </el-checkbox-group>
        </div>
      </div>
      <template #footer>
        <el-button @click="importTemplateDialogVisible = false">取消</el-button>
        <el-button
            type="primary"
            :disabled="selectedTemplateIds.length === 0"
            @click="confirmImportTemplates"
        >
          导入选中模板
        </el-button>
      </template>
    </el-dialog>
  </div>

  <!-- 类别清理进度遮罩 -->
  <div v-if="cleanupVisible" class="cleanup-overlay">
    <div class="cleanup-dialog">
      <el-progress :percentage="cleanupProgress" :stroke-width="22" :text-inside="true" status="success" />
      <p class="cleanup-text">{{ cleanupMessage }}</p>
      <p class="cleanup-sub">{{ cleanupDetail }}</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, watch, ref, computed, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  EditPen,
  Delete,
  DocumentChecked,
  Top,
  View,
  Hide,
  VideoCamera,
} from '@element-plus/icons-vue'
import AnnotationCanvas from '../components/AnnotationCanvas.vue'
import ImageClassify from '../components/ImageClassify.vue'
import VQAPanel from '../components/VQAPanel.vue'
import JEVPanel from '../components/JEVPanel.vue'
import VideoDetPlayer from '../components/VideoDetPlayer.vue'
import VideoSegPlayer from '../components/VideoSegPlayer.vue'
import { colorPool, defaultAlbumColumns, defaultAlbumRows } from '../utils/constants.js'
import { toolOptions } from '../components/useAnnotationCategories.js'
import { useAnnotationCore, generateCategoryId, generateRegionId, createDefaultJev, hasJevContent } from '../components/useAnnotationCore.js'
import { useAnnotationCategories } from '../components/useAnnotationCategories.js'
import { useAnnotationRegions } from '../components/useAnnotationRegions.js'
import { useAnnotationVideo } from '../components/useAnnotationVideo.js'
import { useAnnotationAI } from '../components/useAnnotationAI.js'
import { useAnnotationKeyboard } from '../components/useAnnotationKeyboard.js'
import { getAnnotation, saveAnnotation as apiSaveAnnotation, generateAnswer as apiGenerateAnswer, syncTaskCategories } from '../api/annotation.js'
import { getTask } from '../api/task.js'
import {
  supportsAiAssist,
  supportsDrawing,
  supportsQuestionPanel,
  supportsTargetQuestion,
  requiresWholeMediaRegion
} from '../utils/taskTypes.js'

// ============================================================
// Composables initialization
// ============================================================
const core = useAnnotationCore()
const cats = useAnnotationCategories(core)
const regionsMod = useAnnotationRegions(core)
const video = useAnnotationVideo(core, regionsMod)
const ai = useAnnotationAI(core, regionsMod, cats, video)
const taskInfo = ref(null)
const multiClassifyMode = ref(false)
const albumMode = ref(false)
const albumRef = ref(null)
const albumPageInfo = ref({ page: 1, totalPages: 1, pageCount: 0, totalItems: 0, selectedCount: 0 })
const albumColumns = ref(defaultAlbumColumns)
const albumRows = ref(defaultAlbumRows)
const albumSelectedItemId = ref(null)
const albumSelectedItem = ref(null)
const albumSelectedRegions = ref([])
const albumSelectedMessages = ref([{ role: 'system', content: '' }])
const albumSelectedItemName = ref('')
const albumSelectedRegionIndex = ref(-1)
const albumMultiSelectedIndices = ref(new Set())
const taskType = computed(() => taskInfo.value?.type || '')
const isImageClassificationTask = computed(() => taskType.value === 'image_cls')
const isJevTask = computed(() => taskType.value === 'image_jev' || taskType.value === 'video_jev' || taskType.value === 'video_seg_jev')
const isVideoDetTask = computed(() => taskType.value === 'video_vqa' || taskType.value === 'video_det' || taskType.value === 'video_jev')
const isVideoSegTask = computed(() => taskType.value === 'video_seg' || taskType.value === 'video_seg_jev')
const isFrameVideoTask = computed(() => isVideoDetTask.value)
const canTrackRegion = computed(() => isFrameVideoTask.value && ai.aiMode.value)
const videoSegPlayerRef = ref(null)
const videoFps = computed(() => {
  const fps = Number(currentItem.value?.fps)
  return Number.isFinite(fps) && fps > 0 ? fps : 30
})
const videoTotalFrames = computed(() => Number(currentItem.value?.total_frames) || 0)
const activeVideoPlayerRef = computed(() => videoSegPlayerRef.value || core.videoDetPlayerRef.value)
const canDraw = computed(() => supportsDrawing(taskType.value))
const canUseAi = computed(() => supportsAiAssist(taskType.value))
const showQuestionPanel = computed(() => supportsQuestionPanel(taskType.value))
const showTargetQuestion = computed(() => supportsTargetQuestion(taskType.value))
const useWholeMediaRegion = computed(() => requiresWholeMediaRegion(taskType.value))
const shouldAutoCreateWholeMediaRegion = computed(() => useWholeMediaRegion.value && !isImageClassificationTask.value)
const effectiveInteractionMode = computed(() => canDraw.value ? interactionMode.value : 'edit')
const albumSelectedTargetRegion = computed(() => {
  if (albumSelectedRegionIndex.value < 0) return null
  return albumSelectedRegions.value[albumSelectedRegionIndex.value] || null
})
const effectiveQaIsTarget = computed(() => {
  if (!showTargetQuestion.value) return false
  if (albumMode.value) {
    return Boolean(albumSelectedTargetRegion.value)
  }
  return selectedRegionIndex.value >= 0
})
const effectiveQaMessages = computed(() => {
  if (albumMode.value) {
    const targetMessages = albumSelectedTargetRegion.value?.messages
    if (effectiveQaIsTarget.value && Array.isArray(targetMessages) && targetMessages.length > 0) {
      return targetMessages
    }
    return albumSelectedMessages.value
  }
  return currentMessages.value
})
const effectiveQaFileName = computed(() => (
  albumMode.value ? albumSelectedItemName.value : (currentItem.value?.name || '')
))
const effectiveQaJev = computed(() => currentJev.value || createDefaultJev())
const qaModeLabel = computed(() => {
  if (isJevTask.value) {
    const isVideoJev = taskType.value === 'video_jev' || taskType.value === 'video_seg_jev'
    if (effectiveQaIsTarget.value) return isVideoJev ? '片段JEV' : '目标JEV'
    return isVideoJev ? '视频JEV' : '图片JEV'
  }
  if (!showTargetQuestion.value) return '整图问答'
  return effectiveQaIsTarget.value ? '目标VQA' : '整图VQA'
})

// 问答 / JEV 面板的复制粘贴（与画图区域的 region 复制粘贴互不干扰）
const qaAsideRef = ref(null)
const qaClipboard = ref(null)
const lastPointerPos = ref({ x: 0, y: 0 })

function onGlobalMouseMove(e) {
  lastPointerPos.value = { x: e.clientX, y: e.clientY }
}

function isMouseOverQaPanel() {
  const el = qaAsideRef.value
  if (!el || rightPanelCollapsed.value) return false
  const rect = el.getBoundingClientRect()
  const { x, y } = lastPointerPos.value
  return x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom
}

function copyQaPanelData() {
  if (!showQuestionPanel.value) {
    ElMessage.warning('当前任务无问答/JEV面板')
    return
  }
  if (isJevTask.value) {
    const jev = JSON.parse(JSON.stringify(effectiveQaJev.value || createDefaultJev()))
    qaClipboard.value = { kind: 'jev', label: qaModeLabel.value, data: jev }
  } else {
    const messages = Array.isArray(effectiveQaMessages.value) && effectiveQaMessages.value.length > 0
      ? JSON.parse(JSON.stringify(effectiveQaMessages.value))
      : [{ role: 'system', content: '' }]
    qaClipboard.value = { kind: 'qa', label: qaModeLabel.value, data: messages }
  }
  ElMessage.success(`已复制${qaModeLabel.value}数据`)
}

function currentQaPanelHasContent() {
  if (isJevTask.value) {
    return hasJevContent(effectiveQaJev.value)
  }
  const messages = effectiveQaMessages.value
  return Array.isArray(messages) && messages.some(m => {
    const content = m && typeof m.content === 'string' ? m.content : ''
    return content.trim() !== ''
  })
}

async function pasteQaPanelData() {
  if (!showQuestionPanel.value) {
    ElMessage.warning('当前任务无问答/JEV面板')
    return
  }
  if (!qaClipboard.value) {
    ElMessage.warning('问答/JEV剪贴板为空，请先复制')
    return
  }
  const clip = qaClipboard.value
  if (isJevTask.value) {
    if (clip.kind !== 'jev') {
      ElMessage.warning('无法将问答数据粘贴到JEV面板')
      return
    }
  } else {
    if (clip.kind !== 'qa') {
      ElMessage.warning('无法将JEV数据粘贴到VQA面板')
      return
    }
  }

  if (currentQaPanelHasContent()) {
    try {
      await ElMessageBox.confirm(
        `当前「${qaModeLabel.value}」已有内容，是否覆盖？`,
        '覆盖确认',
        { type: 'warning', confirmButtonText: '覆盖', cancelButtonText: '取消' }
      )
    } catch (e) {
      return
    }
  }

  if (isJevTask.value) {
    onJevUpdate(JSON.parse(JSON.stringify(clip.data)))
  } else {
    const messages = JSON.parse(JSON.stringify(clip.data))
    if (albumMode.value) {
      await onAlbumMessagesUpdate(messages)
    } else {
      await onMessagesUpdate(messages)
    }
  }
  ElMessage.success(`已粘贴${qaModeLabel.value}数据`)
}

function getCurrentQaRegion() {
  if (core.isVideoItem.value) {
    return video.getRegionByCanvasIndex(selectedRegionIndex.value)
  }
  return regions.value[selectedRegionIndex.value]
}

function onJevUpdate(newJev) {
  const jev = newJev && typeof newJev === 'object' ? newJev : createDefaultJev()
  if (showTargetQuestion.value && selectedRegionIndex.value >= 0) {
    const region = getCurrentQaRegion()
    if (region) {
      region.jev = jev
      core.syncAnnotationsFromRegions()
      currentJev.value = jev
      return
    }
  }
  annotationData.value.jev = jev
  currentJev.value = jev
}

function updateAnswerInMessages(messages, index, answer) {
  const nextMessages = Array.isArray(messages)
    ? JSON.parse(JSON.stringify(messages))
    : [{ role: 'system', content: '' }]
  let qaIndex = 0
  for (let i = 0; i < nextMessages.length; i++) {
    const msg = nextMessages[i]
    if (msg.role !== 'user') continue
    if (qaIndex === index) {
      if (i + 1 < nextMessages.length && nextMessages[i + 1].role === 'assistant') {
        nextMessages[i + 1].content = answer
      } else {
        nextMessages.splice(i + 1, 0, { role: 'assistant', content: answer })
      }
      return nextMessages
    }
    qaIndex++
  }
  return nextMessages
}
const QA_PANEL_MIN_WIDTH = 350
const CANVAS_MIN_WIDTH = 775
const rightPanelWidth = ref(350)

const viewGridColumnsStyle = computed(() => {
  const leftWidth = leftPanelCollapsed.value ? '20px' : '180px'
  if (!showQuestionPanel.value) {
    return { gridTemplateColumns: `${leftWidth} minmax(0, 1fr) 0px` }
  }
  if (rightPanelCollapsed.value) {
    return { gridTemplateColumns: `${leftWidth} minmax(0, 1fr) 20px` }
  }
  return { gridTemplateColumns: `${leftWidth} minmax(0, 1fr) 6px ${rightPanelWidth.value}px` }
})

function startQaPanelResize(event) {
  if (event.button !== 0) return
  const container = event.currentTarget.parentElement
  if (!container) return
  event.preventDefault()
  const containerRect = container.getBoundingClientRect()
  const startX = event.clientX
  const startWidth = rightPanelWidth.value
  const leftWidth = (leftPanelCollapsed.value ? 20 : 180) + 8
  const maxWidth = Math.max(QA_PANEL_MIN_WIDTH, containerRect.width - leftWidth - CANVAS_MIN_WIDTH)

  const onMove = (moveEvent) => {
    const next = startWidth + startX - moveEvent.clientX
    rightPanelWidth.value = Math.min(maxWidth, Math.max(QA_PANEL_MIN_WIDTH, Math.round(next)))
  }
  const onUp = () => {
    window.removeEventListener('pointermove', onMove)
    window.removeEventListener('pointerup', onUp)
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
  }

  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
}
const singleImageCanvasRegions = computed(() => (
  isImageClassificationTask.value ? [] : regions.value
))
async function classifyCompleteAction() {
  if (!cats.lastSelectedCategory.value) {
    ElMessage.warning('请先在左侧选择一个标注类别')
    return
  }
  const cat = cats.getCategoryByName(cats.lastSelectedCategory.value)
  if (!cat) return

  // 确保有图片尺寸：优先使用已缓存的尺寸，兜底从 canvas 获取
  let width = annotationData.value.imageWidth
  let height = annotationData.value.imageHeight
  if (!width || !height) {
    const size = core.canvasRef.value?.getSourceSize?.()
    if (size && size.width && size.height) {
      width = size.width
      height = size.height
      annotationData.value.imageWidth = width
      annotationData.value.imageHeight = height
    }
  }
  if (!width || !height) {
    ElMessage.warning('图片尚未加载完成，请稍后再试')
    return
  }

  if (multiClassifyMode.value) {
    addImageClassificationRegion(cat)
  } else {
    upsertImageClassificationRegion(cat)
  }
  await saveAnnotation(true)
}
const kb = useAnnotationKeyboard(core, regionsMod, cats, video, ai, {
  canToggleInteractionMode: () => canDraw.value,
  canUseRegionMessages: () => showTargetQuestion.value && selectedRegionIndex.value >= 0,
  confirmEditCategory: () => confirmEditCategory(),
  goToQuickClassify: () => goToQuickClassify(),
  getActiveVideoPlayer: () => activeVideoPlayerRef.value,
  useVideoFrameNavigation: () => isFrameVideoTask.value,
  saveAnnotationAction: (showMessage = true, nextStatus = 'annotated', saveOpts = {}) => saveAnnotation(showMessage, nextStatus, saveOpts),
  clearOrDeleteAction: () => handleClearOrDelete(),
  isVideoSegTask: () => isVideoSegTask.value,
  onVideoSegLeftBoundary: () => addVideoSegLeftBoundary(),
  onVideoSegRightBoundary: () => addVideoSegRightBoundary(),
  onVideoSegNudge: (direction) => nudgeSelectedVideoSeg(direction),
  getVideoFps: () => core.videoFps.value,
  isImageClassificationTask: () => isImageClassificationTask.value,
  onRegionListArrow: (direction) => moveRegionListSelection(direction),
  classifyCompleteAction: () => classifyCompleteAction(),
  editCurrentAnnotationAction: () => {
    if (!albumMode.value && isImageClassificationTask.value) {
      handleSingleImageClassificationEdit()
    }
  },
  shouldUseQaClipboard: () => showQuestionPanel.value && isMouseOverQaPanel(),
  copyQaPanelAction: () => copyQaPanelData(),
  pasteQaPanelAction: () => pasteQaPanelData()
})

async function fetchTaskInfo() {
  try {
    const res = await getTask(core.taskId.value)
    taskInfo.value = res.data || res
  } catch {
    taskInfo.value = null
  }
}

function createWholeMediaRegion(width, height) {
  const activeCategory = cats.getCategoryByName(cats.lastSelectedCategory.value) || cats.categories.value[0]
  return {
    id: generateRegionId(),
    type: 'rectangle',
    category: activeCategory?.name || '',
    color: activeCategory?.color || '#4ecdc4',
    lineWidth: activeCategory?.lineWidth || 2,
    visible: true,
    points: [
      { x: 0, y: 0 },
      { x: width, y: height }
    ],
    messages: [{ role: 'system', content: '' }]
  }
}

function ensureWholeMediaRegion(width, height) {
  if (!shouldAutoCreateWholeMediaRegion.value || !width || !height || regions.value.length > 0) {
    return
  }
  regions.value = [createWholeMediaRegion(width, height)]
  core.syncAnnotationsFromRegions()
  selectedRegionIndex.value = -1
  multiSelectedIndices.value = new Set()
}

function upsertImageClassificationRegion(cat) {
  if (!isImageClassificationTask.value) return

  const width = annotationData.value.imageWidth
  const height = annotationData.value.imageHeight
  if (!width || !height) return

  const region = {
    id: regions.value[0]?.id || generateRegionId(),
    type: 'rectangle',
    category: cat.name,
    color: cat.color,
    lineWidth: cat.lineWidth || 2,
    visible: true,
    points: [
      { x: 0, y: 0 },
      { x: width, y: height }
    ],
    messages: regions.value[0]?.messages || [{ role: 'system', content: '' }]
  }

  regions.value = [region]
  core.syncAnnotationsFromRegions()
  selectedRegionIndex.value = -1
  multiSelectedIndices.value = new Set()
}

function addImageClassificationRegion(cat) {
  if (!isImageClassificationTask.value) return

  const width = annotationData.value.imageWidth
  const height = annotationData.value.imageHeight
  if (!width || !height) return

  const region = {
    id: generateRegionId(),
    type: 'rectangle',
    category: cat.name,
    color: cat.color,
    lineWidth: cat.lineWidth || 2,
    visible: true,
    points: [
      { x: 0, y: 0 },
      { x: width, y: height }
    ],
    messages: [{ role: 'system', content: '' }]
  }

  regions.value = [...regions.value, region]
  core.syncAnnotationsFromRegions()
  selectedRegionIndex.value = regions.value.length - 1
  multiSelectedIndices.value = new Set()
}

function ensureWholeMediaRegionFromAnnotationSize() {
  ensureWholeMediaRegion(annotationData.value.imageWidth, annotationData.value.imageHeight)
}

function onCanvasLoaded(size) {
  onImageLoaded(size)
  ensureWholeMediaRegion(size.width, size.height)
}

const VIDEO_SEG_TYPE = 'video_segment'

function normalizeSegmentTime(value, fallback = 0) {
  const num = Number(value)
  return Number.isFinite(num) ? Math.max(0, num) : fallback
}

function normalizeVideoSegRegion(region) {
  const startTime = normalizeSegmentTime(region?.startTime)
  const endTime = Math.max(startTime, normalizeSegmentTime(region?.endTime, startTime))
  const fps = Number(videoFps.value) || 30
  return {
    ...region,
    type: region?.type || VIDEO_SEG_TYPE,
    startTime,
    endTime,
    startFrame: Math.round(startTime * fps),
    endFrame: Math.round(endTime * fps),
    points: Array.isArray(region?.points) ? region.points : [],
    visible: region?.visible !== false,
    messages: Array.isArray(region?.messages) && region.messages.length > 0
      ? region.messages
      : [{ role: 'system', content: '' }]
  }
}

function sortVideoSegRegions(regionList) {
  return (regionList || [])
    .map(region => normalizeVideoSegRegion(region))
    .sort((a, b) => {
      if (a.startTime !== b.startTime) return a.startTime - b.startTime
      return a.endTime - b.endTime
    })
}

function formatSegmentTime(value) {
  const safe = normalizeSegmentTime(value)
  const minutes = Math.floor(safe / 60)
  const seconds = Math.floor(safe % 60)
  const hundredths = Math.floor((safe % 1) * 100)
  return `${minutes}:${seconds.toString().padStart(2, '0')}.${hundredths.toString().padStart(2, '0')}`
}

function getVideoSegLabel(region, index) {
  return region?.category || `分段${index + 1}`
}

// 标注列表中标记该标注是否填写过问答(VQA)数据
function hasRegionVqaContent(region) {
  if (!region || !Array.isArray(region.messages)) return false
  return region.messages.some(msg => (
    msg && ((msg.role && msg.role !== 'system') || String(msg.content || '').trim() !== '')
  ))
}

// 标注列表颜色圆点内的数据标记：Q=有问答数据，J=有JEV数据
function getRegionDataBadge(region) {
  if (hasRegionVqaContent(region)) return 'Q'
  if (hasJevContent(region?.jev)) return 'J'
  return ''
}

function formatSegmentDuration(region) {
  const duration = Math.max(normalizeSegmentTime(region?.endTime) - normalizeSegmentTime(region?.startTime), 0)
  return `${duration.toFixed(2)}s`
}

function useFrameVideoStorage() {
  return core.isVideoItem.value && !isVideoSegTask.value
}

function syncVideoSegRegions(nextRegions, selectedId = '') {
  regions.value = sortVideoSegRegions(nextRegions)
  core.syncAnnotationsFromRegions()
  if (selectedId) {
    selectedRegionIndex.value = regions.value.findIndex(region => region.id === selectedId)
  }
}

async function autoSaveVideoSeg() {
  try {
    await saveAnnotation(false)
  } catch {
    ElMessage.error('自动保存失败，请手动点击保存按钮')
  }
}

// 防抖自动保存：连续 A/D 微调分段时合并为一次保存：默认1s
let videoSegSaveTimer = null
function scheduleVideoSegSave(delay = 1000) {
  if (videoSegSaveTimer) clearTimeout(videoSegSaveTimer)
  videoSegSaveTimer = setTimeout(() => {
    videoSegSaveTimer = null
    void autoSaveVideoSeg()
  }, delay)
}
function flushVideoSegSave() {
  if (!videoSegSaveTimer) return
  clearTimeout(videoSegSaveTimer)
  videoSegSaveTimer = null
  void autoSaveVideoSeg()
}
function cancelVideoSegSave() {
  if (!videoSegSaveTimer) return
  clearTimeout(videoSegSaveTimer)
  videoSegSaveTimer = null
}

function onVideoSegSegmentSelect(index) {
  if (index < 0) {
    selectedRegionIndex.value = -1
    multiSelectedIndices.value = new Set()
    kb.syncCurrentMessagesFromSource()
    return
  }
  regionsMod.selectRegion(index)
  kb.syncCurrentMessagesFromSource()
}

function onVideoSegContextMenu({ index, x, y }) {
  regionsMod.onRegionContextMenu({ index, x, y })
}

async function onVideoSegCreate({ startTime, endTime }) {
  if (!lastSelectedCategory.value) {
    ElMessage.warning('请先在左侧选择标注类别')
    return
  }
  const category = cats.getCategoryByName(lastSelectedCategory.value)
  const newRegion = normalizeVideoSegRegion({
    id: generateRegionId(),
    type: VIDEO_SEG_TYPE,
    category: lastSelectedCategory.value,
    color: category?.color || '#4ecdc4',
    lineWidth: category?.lineWidth || 2,
    visible: true,
    startTime,
    endTime,
    messages: [{ role: 'system', content: '' }]
  })

  regionsMod.pushHistory()
  syncVideoSegRegions([...regions.value, newRegion], newRegion.id)
  multiSelectedIndices.value = new Set()
  kb.syncCurrentMessagesFromSource()
  await autoSaveVideoSeg()
}

async function onVideoSegUpdate({ index, startTime, endTime }) {
  const target = regions.value[index]
  if (!target) return

  regionsMod.pushHistory()
  const updated = normalizeVideoSegRegion({
    ...target,
    startTime,
    endTime
  })
  const nextRegions = [...regions.value]
  nextRegions[index] = updated
  syncVideoSegRegions(nextRegions, updated.id)
  multiSelectedIndices.value = new Set()
  kb.syncCurrentMessagesFromSource()
  scheduleVideoSegSave()
}

function addVideoSegLeftBoundary() {
  // 已选中分段时，[ 用于选中该分段的左侧分割线
  if (selectedRegionIndex.value >= 0 && videoSegPlayerRef.value?.selectBoundary('start')) {
    return
  }
  if (!lastSelectedCategory.value) {
    ElMessage.warning('请先在左侧选择标注类别')
    return
  }
  videoSegPlayerRef.value?.addLeftBoundary()
}

function addVideoSegRightBoundary() {
  // 已选中分段时，] 用于选中该分段的右侧分割线
  if (selectedRegionIndex.value >= 0 && videoSegPlayerRef.value?.selectBoundary('end')) {
    return
  }
  if (!lastSelectedCategory.value) {
    ElMessage.warning('请先在左侧选择标注类别')
    return
  }
  videoSegPlayerRef.value?.addRightBoundary()
}

// A/D 移动选中的分割线/整段；返回是否已处理（存在选中目标）
function nudgeSelectedVideoSeg(direction) {
  if (!isVideoSegTask.value) return false
  if (selectedRegionIndex.value < 0) return false
  return videoSegPlayerRef.value?.nudgeSelection(direction) === true
}

async function deleteSelectedVideoSegments() {
  const indices = regionsMod.getSelectedRegionIndices()
  if (indices.length === 0) {
    ElMessage.info('请先选中要删除的分段')
    return
  }

  const indexSet = new Set(indices)
  regionsMod.pushHistory()
  regions.value = regions.value.filter((_, index) => !indexSet.has(index))
  core.syncAnnotationsFromRegions()
  selectedRegionIndex.value = -1
  multiSelectedIndices.value = new Set()
  kb.syncCurrentMessagesFromSource()
  await autoSaveVideoSeg()
  ElMessage.success(indices.length > 1 ? `已删除 ${indices.length} 个分段` : '分段已删除')
}

function handleCategorySelect(cat) {
  selectCategory(cat)
}

// Wire up canvas region helpers for video mode
regionsMod.setCanvasRegionHelpers(
  (idx) => video.getRegionByCanvasIndex(idx),
  (idx) => video.removeRegionByCanvasIndex(idx)
)

// ============================================================
// Destructure for template access (all refs remain reactive)
// ============================================================
// Core
const {
  taskId, items, currentIndex, currentItem, isVideoItem,
  annotationData, regions, currentMessages, currentJev,
  systemPromptOptions, questionOptions, videoStep, playbackSpeed,
  currentTool, scale, offsetX, offsetY,
  selectedRegionIndex, multiSelectedIndices, regionClipboard,
  interactionMode,
  leftPanelCollapsed, rightPanelCollapsed, footerCollapsed,
  saving, isNavigating,
  qaPanelRef, canvasRef, videoDetPlayerRef
} = core

// Categories
const {
  categories, lastSelectedCategory,
  categoryDialogVisible, selectedCategoryName, newCategoryColor, newCategoryLineWidth, pendingTool,
  editCategoryDialogVisible, editingCategory, editCategoryDialogPosition,
  importTemplateDialogVisible, availableTemplates, selectedTemplateIds,
  importSelectAll, importSelectIndeterminate,
  saveTemplateDialogVisible, newTemplateName,
  getCategoryColor, getRegionTypeIcon, getRegionLabel,
  selectTool, onCategorySelectChange, confirmCategorySelection, onCategoryDialogClose,
  openEditCategory, openAddCategory, selectCategory, confirmEditCategory: _confirmEditCat,
  openImportTemplateDialog, handleImportSelectAll, handleImportCheckChange, confirmImportTemplates,
  openSaveTemplateDialog
} = cats

// Regions
const {
  historyStack, historyIndex,
  regionContextMenuIndex, regionContextMenuVisible, regionContextMenuPosition,
  regionMenuRef,
  contextMenuCategory, contextMenuVisible, contextMenuPosition, categoryMenuRef,
  editRegionCategoryDialogVisible, editingRegionIndex, editingRegionCategory,
  editRegionCategoryDialogPosition, positionEditRegionCategoryDialog,
  dragIndex, dragOverIndex,
  hasRegionSelected, hasClipboard,
  openContextMenu, closeContextMenu,
  openRegionContextMenu, openRegionContextMenuOnEmpty, onRegionContextMenu,
  closeRegionContextMenu,
  onRegionSelected, selectRegion, onRegionListClick, onRegionMultiSelect,
  onRegionEditEnd,
  undo, redo,
  removeRegion, moveRegionToTop,
  copySelectedRegions, pasteRegions, deleteSelectedRegion,
  onDragStart, onDragOver, onDrop, onDragEnd,
  onPointDelete, onPolygonSplit, onEdgeAddPoint,
  openEditRegionCategory,
  onImageLoaded,
  allCategoryRegionsHidden
} = regionsMod

// Video
const {
  currentFrameData, annotatedFrames, tempRegions, isVideoPlaying,
  frameAnnotationMap, annotatedFrameIndex, canvasRegions,
  onVideoFrameChange
} = video

// AI
const {
  aiMode, aiSubMode, aiPoints, aiRegions, aiPredicting,
  onAiPointAdd, onAiPointUndo, onAiClearPoints, onAiClear, onVideoFrameBeforeDisplay,
} = ai

// Keyboard/Nav
const {
  toggleInteractionMode,
  prevItem, nextItem, goToItem, goToVideoFrame,
  onMessagesUpdate, onAiGenerate
} = kb

const albumHasSingleSelectedItem = computed(() => Boolean(albumSelectedItemId.value))
const activeRegionContextMenuRegion = computed(() => {
  const index = regionContextMenuIndex.value
  if (index < 0) return null
  return albumMode.value
    ? albumSelectedRegions.value[index] || null
    : regions.value[index] || null
})
const effectiveHasRegionSelected = computed(() => {
  if (albumMode.value) {
    return getAlbumSelectedRegionIndices().length > 0
  }
  return hasRegionSelected.value
})
const canPasteCurrentRegionList = computed(() => {
  if (!hasClipboard.value) return false
  return albumMode.value ? albumHasSingleSelectedItem.value : true
})

// ============================================================
// Cross-module wrappers
// ============================================================

function cloneAlbumRegions(regionList = albumSelectedRegions.value) {
  return JSON.parse(JSON.stringify(regionList || []))
}

function getAlbumSelectedRegionIndices() {
  const indices = [...albumMultiSelectedIndices.value]
  if (albumSelectedRegionIndex.value >= 0 && !albumMultiSelectedIndices.value.has(albumSelectedRegionIndex.value)) {
    indices.push(albumSelectedRegionIndex.value)
  }
  return indices
    .filter(index => index >= 0 && index < albumSelectedRegions.value.length)
    .sort((a, b) => a - b)
}

function resetAlbumRegionSelection() {
  albumSelectedRegionIndex.value = -1
  albumMultiSelectedIndices.value = new Set()
}

function setAlbumSingleRegionSelection(index) {
  albumSelectedRegionIndex.value = index
  albumMultiSelectedIndices.value = new Set()
}

function toggleAlbumRegionSelection(index) {
  const nextSet = new Set(albumMultiSelectedIndices.value)
  if (albumSelectedRegionIndex.value >= 0) {
    nextSet.add(albumSelectedRegionIndex.value)
  }
  if (nextSet.has(index)) {
    nextSet.delete(index)
  } else {
    nextSet.add(index)
  }
  albumMultiSelectedIndices.value = nextSet
  albumSelectedRegionIndex.value = -1
}

function closeAnyRegionContextMenu() {
  closeRegionContextMenu()
}

function openCurrentRegionContextMenu(event, index) {
  if (albumMode.value) {
    event.preventDefault()
    setAlbumSingleRegionSelection(index)
    regionContextMenuIndex.value = index
    regionContextMenuPosition.value = { x: event.clientX, y: event.clientY }
    regionContextMenuVisible.value = true
    return
  }
  openRegionContextMenu(event, index)
}

function openCurrentRegionContextMenuOnEmpty(event) {
  if (albumMode.value) {
    event.preventDefault()
    resetAlbumRegionSelection()
    regionContextMenuIndex.value = -1
    regionContextMenuPosition.value = { x: event.clientX, y: event.clientY }
    regionContextMenuVisible.value = true
    return
  }
  openRegionContextMenuOnEmpty(event)
}

function openRegionCategoryEditor(index) {
  if (albumMode.value) {
    const region = albumSelectedRegions.value[index]
    if (!region) return
    editingRegionIndex.value = index
    editingRegionCategory.value = region.category || ''
    positionEditRegionCategoryDialog()
    editRegionCategoryDialogVisible.value = true
    return
  }
  openEditRegionCategory(index)
}

function onAlbumRegionListClick(event, index) {
  if (event.ctrlKey || event.metaKey) {
    toggleAlbumRegionSelection(index)
    return
  }
  setAlbumSingleRegionSelection(index)
}

function moveRegionListSelection(direction) {
  if (albumMode.value || rightPanelCollapsed.value) return false
  const list = regions.value
  if (!list.length) return true
  const current = selectedRegionIndex.value
  const lastIndex = list.length - 1
  let next
  if (current < 0 || current > lastIndex) {
    next = direction === 'up' ? lastIndex : 0
  } else {
    next = direction === 'up' ? Math.max(0, current - 1) : Math.min(lastIndex, current + 1)
  }
  selectRegion(next)
  nextTick(() => {
    const el = document.querySelector(`.data-list-item[data-region-index="${next}"]`)
    el?.scrollIntoView({ block: 'nearest' })
  })
  return true
}

function moveAlbumRegionListSelection(direction) {
  const list = albumSelectedRegions.value
  if (!list.length) return
  const current = albumSelectedRegionIndex.value
  const lastIndex = list.length - 1
  let next
  if (current < 0 || current > lastIndex) {
    next = direction === 'up' ? lastIndex : 0
  } else {
    next = direction === 'up' ? Math.max(0, current - 1) : Math.min(lastIndex, current + 1)
  }
  setAlbumSingleRegionSelection(next)
  nextTick(() => {
    const el = document.querySelector(`.data-list-item[data-album-region-index="${next}"]`)
    el?.scrollIntoView({ block: 'nearest' })
    el?.focus()
  })
}

async function handleRegionListClear() {
  if (albumMode.value) {
    await handleAlbumClearAnnotations({ singleOnly: true })
    return
  }
  await clearAllRegions()
}

async function moveAlbumRegionToTop(index) {
  if (index <= 0 || index >= albumSelectedRegions.value.length) return
  const nextRegions = cloneAlbumRegions()
  const selectedIds = getAlbumSelectedRegionIndices()
    .map(selectedIndex => albumSelectedRegions.value[selectedIndex]?.id)
    .filter(Boolean)
  const moved = nextRegions.splice(index, 1)[0]
  nextRegions.unshift(moved)
  const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
    categories: cloneTaskCategories()
  })
  if (success === false) return
  albumSelectedRegions.value = nextRegions
  const selectedIndices = selectedIds
    .map((id) => nextRegions.findIndex(region => region.id === id))
    .filter(selectedIndex => selectedIndex >= 0)
  if (selectedIndices.length > 0) {
    albumSelectedRegionIndex.value = selectedIndices[0]
    albumMultiSelectedIndices.value = new Set(selectedIndices.slice(1))
  } else {
    setAlbumSingleRegionSelection(0)
  }
  ElMessage.success('已置顶')
}

// addNewRegion: routes to video or image mode
function addNewRegion(region) {
  if (isJevTask.value && region && !region.jev) {
    region.jev = createDefaultJev()
  }
  if (core.isVideoItem.value) {
    video.addNewRegionVideo(region, cats.lastSelectedCategory.value, cats.getCategoryByName)
  } else {
    regionsMod.addNewRegion(region, cats.lastSelectedCategory.value, cats.getCategoryByName)
  }
}

// ============================================================
// 未保存数据追踪
// ============================================================
const annotationDirty = ref(false)
let annotationVersion = 0

function markAnnotationDirty() {
  annotationVersion += 1
  annotationDirty.value = true
}

watch(
  [() => annotationData.value.messages, () => annotationData.value.jev, video.frameAnnotationMap],
  markAnnotationDirty,
  { deep: true }
)

// 帧级视频任务切换帧会整体替换 regions，但数据未真正修改，这里跳过
watch(regions, () => {
  if (isFrameVideoTask.value) return
  markAnnotationDirty()
}, { deep: true })

// saveAnnotation wrapper
async function saveAnnotation(showMessage = true, nextStatus = 'annotated') {
  if (isVideoSegTask.value) {
    regions.value = sortVideoSegRegions(regions.value)
    core.syncAnnotationsFromRegions()
    // 等待深度监听触发后再记录版本，避免排序本身被误判为用户修改
    await nextTick()
    const versionAtStart = annotationVersion
    await core.saveAnnotation(showMessage, nextStatus, {
      categories: cats.categories.value
    })
    if (annotationVersion === versionAtStart) {
      annotationDirty.value = false
    }
    return
  }
  const versionAtStart = annotationVersion
  await core.saveAnnotation(showMessage, nextStatus, {
    isVideoItem: () => useFrameVideoStorage(),
    frameAnnotationMap: video.frameAnnotationMap.value,
    getFrameList: (map) => video.getVideoSaveFrames(map),
    categories: cats.categories.value
  })
  if (annotationVersion === versionAtStart) {
    annotationDirty.value = false
  }
  if (core.isVideoItem.value && nextStatus !== 'annotated') {
    // update annotatedFrames after save
  }
}

// silentSave used during navigation
async function silentSave() { await saveAnnotation(false) }

// deleteCurrentItem wrapper
async function deleteCurrentItem() {
  await core.deleteCurrentItem({
    isVideoItem: () => useFrameVideoStorage(),
    clearAllRegions: () => clearAllRegions()
  })
  await nextTick()
  annotationDirty.value = false
}

async function handleSaveAction() {
  if (albumMode.value) {
    await albumHandleSave()
    return
  }
  await saveAnnotation(true)
}

async function handleDeleteItemAction() {
  if (albumMode.value) {
    await albumHandleDelete()
    return
  }
  await deleteCurrentItem()
}

function handleSingleImageClassificationEdit() {
  const selectedIndices = regionsMod.getSelectedRegionIndices?.() || []
  if (selectedIndices.length === 1) {
    openRegionCategoryEditor(selectedIndices[0])
    return
  }
  if (selectedIndices.length > 1) {
    ElMessage.warning('请先单选一个分类标签再修改')
    return
  }
  if (regions.value.length === 1) {
    openRegionCategoryEditor(0)
    return
  }
  if (regions.value.length > 1) {
    ElMessage.warning('请先在左侧标注列表中选中一个分类标签')
    return
  }
  ElMessage.warning('当前图片暂无分类标签可修改')
}

// clearAllRegions wrapper
async function clearAllRegions() {
  if (isVideoSegTask.value) {
    await core.clearAllRegions()
    kb.syncCurrentMessagesFromSource()
    return
  }
  await core.clearAllRegions({
    isVideoItem: () => useFrameVideoStorage(),
    currentFrameData: video.currentFrameData,
    frameAnnotationMap: video.frameAnnotationMap,
    tempRegionsLength: video.tempRegions.value.length,
    clearTempRegions: () => { video.tempRegions.value = [] },
    onClearVideoFrame: (cf) => {
      if (cf !== undefined && cf !== null) {
        delete video.frameAnnotationMap.value[cf]
        video.annotatedFrames.value = video.getVideoSaveFrames(video.frameAnnotationMap.value)
      }
    }
  })
  ensureWholeMediaRegionFromAnnotationSize()
  regionsMod.historyStack.value = [JSON.parse(JSON.stringify(core.regions.value))]
  regionsMod.historyIndex.value = 0
  kb.syncCurrentMessagesFromSource()
  if (core.isVideoItem.value) {
    await saveAnnotation(false)
  }
}

// handleClearOrDelete wrapper
async function handleClearOrDelete() {
  if (isVideoSegTask.value) {
    await deleteSelectedVideoSegments()
    return
  }
  await regionsMod.handleClearOrDelete(() => clearAllRegions())
  ensureWholeMediaRegionFromAnnotationSize()
}

function cloneTaskCategories() {
  return categories.value.map(cat => ({ ...cat }))
}

function applyCategoryEditToRegions(regionList, change) {
  if (!Array.isArray(regionList)) return false

  let modified = false
  for (const region of regionList) {
    if (!region || typeof region !== 'object') continue

    if (region.category === change.oldName) {
      region.category = change.newCategory.name
      modified = true
    }

    if (region.category === change.newCategory.name) {
      if (region.color !== change.newCategory.color) {
        region.color = change.newCategory.color
        modified = true
      }
      if (region.lineWidth !== change.newCategory.lineWidth) {
        region.lineWidth = change.newCategory.lineWidth
        modified = true
      }
    }
  }

  return modified
}

function getSortedVideoFrames(frameMap) {
  return Object.keys(frameMap)
    .map(frame => Number(frame))
    .filter(Number.isFinite)
    .sort((a, b) => a - b)
}

async function syncEditedCategoryAcrossAllItems(change) {
  if (!change || change.action !== 'edit') return

  const taskIdVal = core.taskId.value
  const categoriesSnapshot = cloneTaskCategories()

  cleanupVisible.value = true
  cleanupProgress.value = 0
  cleanupMessage.value = `正在同步类别 "${change.oldName}" 的修改...`
  cleanupDetail.value = ''

  try {
    // 1. 更新当前项的本地 regions
    if (isFrameVideoTask.value) {
      for (const frameRegions of Object.values(video.frameAnnotationMap.value)) {
        applyCategoryEditToRegions(frameRegions, change)
      }
      const currentFrame = video.currentFrameData.value?.frame
      if (currentFrame !== undefined && currentFrame !== null) {
        const frameKey = String(currentFrame)
        if (regions.value.length > 0) {
          video.frameAnnotationMap.value[frameKey] = JSON.parse(JSON.stringify(regions.value))
        } else {
          delete video.frameAnnotationMap.value[frameKey]
        }
      }
      video.annotatedFrames.value = video.getVideoSaveFrames(video.frameAnnotationMap.value)
    } else {
      applyCategoryEditToRegions(regions.value, change)
      core.syncAnnotationsFromRegions()
    }

    // 2. 保存当前项
    await saveAnnotation(false)

    // 3. 批量同步其他所有项（后端单次请求完成）
    cleanupProgress.value = 50
    cleanupDetail.value = '正在批量同步所有标注项...'

    const res = await syncTaskCategories(taskIdVal, {
      oldName: change.oldName,
      newCategory: change.newCategory,
      categories: categoriesSnapshot
    })

    const affectedCount = (res.data?.affectedCount || 0) + 1
    cleanupProgress.value = 100
    ElMessage.success(`已同步 ${affectedCount} 个数据项的类别修改`)
  } catch (e) {
    ElMessage.warning('批量同步失败，当前项已保存，其他项可手动刷新后同步')
  } finally {
    cleanupVisible.value = false
  }
}

// confirmEditCategory wrapper
async function confirmEditCategory() {
  const result = await cats.confirmEditCategory({
    pushHistory: regionsMod.pushHistory,
    syncAnnotationsFromRegions: core.syncAnnotationsFromRegions
  })
  await syncEditedCategoryAcrossAllItems(result)
}

// Region edit wrapper
async function confirmEditRegionCategory() {
  if (albumMode.value) {
    const categoryName = editingRegionCategory.value?.trim()
    if (!categoryName) {
      ElMessage.warning('类别名称不能为空')
      return
    }
    const nextRegions = cloneAlbumRegions()
    const region = nextRegions[editingRegionIndex.value]
    if (!region) {
      editRegionCategoryDialogVisible.value = false
      editingRegionIndex.value = -1
      editingRegionCategory.value = ''
      return
    }
    let category = cats.getCategoryByName(categoryName)
    if (!category) {
      category = {
        id: generateCategoryId(),
        name: categoryName,
        color: cats.getAutoColor(),
        lineWidth: 2
      }
      cats.categories.value.push(category)
    }
    region.category = categoryName
    region.color = category.color
    region.lineWidth = category.lineWidth
    const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
      categories: cloneTaskCategories()
    })
    if (success === false) return
    albumSelectedRegions.value = nextRegions
    editRegionCategoryDialogVisible.value = false
    editingRegionIndex.value = -1
    editingRegionCategory.value = ''
    ElMessage.success('标注类别已更新')
    return
  }
  regionsMod.confirmEditRegionCategory(cats.getCategoryByName, cats.getAutoColor)
  // Auto-create category if needed
  const categoryName = regionsMod.editingRegionCategory.value?.trim()
  if (categoryName && !cats.getCategoryByName(categoryName)) {
    const newCat = {
      id: generateCategoryId(),
      name: categoryName,
      color: cats.getAutoColor(),
      lineWidth: 2
    }
    cats.categories.value.push(newCat)
  }
  if (isVideoSegTask.value) {
    void autoSaveVideoSeg()
  }
}

// Context menu wrappers
function editContextMenuCategory() {
  regionsMod.editContextMenuCategory(cats.openEditCategory)
}

function editRegionContextMenu() {
  if (regionContextMenuIndex.value >= 0) {
    openRegionCategoryEditor(regionContextMenuIndex.value)
  }
  closeAnyRegionContextMenu()
}

function copyRegionContextMenu() {
  if (albumMode.value) {
    const indices = getAlbumSelectedRegionIndices()
    if (indices.length === 0) {
      ElMessage.warning('请先选中目标')
      return
    }
    regionClipboard.value = indices.map(index => JSON.parse(JSON.stringify(albumSelectedRegions.value[index])))
    closeAnyRegionContextMenu()
    ElMessage.success(`已复制 ${indices.length} 个目标`)
    return
  }
  regionsMod.closeRegionContextMenu()
  regionsMod.copySelectedRegions()
}

function trackRegionContextMenu() {
  const idx = regionsMod.regionContextMenuIndex.value
  if (idx < 0) {
    regionsMod.closeRegionContextMenu()
    return
  }
  const region = video.getRegionByCanvasIndex(idx)
  regionsMod.closeRegionContextMenu()
  if (region) {
    ai.onTrackRegion(region)
  }
}

async function pasteRegionContextMenu() {
  if (albumMode.value) {
    if (!albumHasSingleSelectedItem.value) {
      ElMessage.warning('请先在相册中单选一张图片')
      return
    }
    if (!regionClipboard.value || regionClipboard.value.length === 0) {
      ElMessage.warning('剪贴板为空')
      return
    }
    const nextRegions = cloneAlbumRegions()
    regionClipboard.value.forEach((cloned) => {
      const region = JSON.parse(JSON.stringify(cloned))
      region.id = generateRegionId()
      nextRegions.unshift(region)
    })
    const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
      categories: cloneTaskCategories()
    })
    if (success === false) return
    albumSelectedRegions.value = nextRegions
    albumSelectedRegionIndex.value = 0
    albumMultiSelectedIndices.value = new Set()
    closeAnyRegionContextMenu()
    ElMessage.success(`已粘贴 ${regionClipboard.value.length} 个目标`)
    return
  }
  regionsMod.closeRegionContextMenu()
  regionsMod.pasteRegions()
}

async function toggleRegionVisible() {
  if (albumMode.value) {
    const index = regionContextMenuIndex.value
    if (index < 0) return
    const nextRegions = cloneAlbumRegions()
    const region = nextRegions[index]
    if (!region) return
    region.visible = region.visible === false ? true : false
    const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
      categories: cloneTaskCategories()
    })
    if (success === false) return
    albumSelectedRegions.value = nextRegions
    closeAnyRegionContextMenu()
    return
  }
  regionsMod.toggleRegionVisible()
}
function toggleCategoryVisible() {
  regionsMod.toggleCategoryVisible({
    categories: cats.categories,
    persistFn: () => cats.persistCategories()
  })
}
function getCategoryHiddenText() {
  const catName = regionsMod.contextMenuCategory.value?.name || ''
  const cat = cats.categories.value.find(c => c.name === catName)
  return cat?.hidden ? '显示' : '隐藏'
}

// ============================================================
// Category cleanup state
// ============================================================
const cleanupVisible = ref(false)
const cleanupProgress = ref(0)
const cleanupMessage = ref('')
const cleanupDetail = ref('')

async function deleteContextMenuCategory() {
  const categoryName = regionsMod.contextMenuCategory.value?.name || ''
  const existed = cats.categories.value.some(c => c.name === categoryName)
  await regionsMod.deleteContextMenuCategory({
    pushHistory: regionsMod.pushHistory,
    categories: cats.categories,
    lastSelectedCategory: cats.lastSelectedCategory,
    onAfter: () => cats.persistCategories()
  })
  // 确认类别确实被删除（非取消操作）
  const stillExists = cats.categories.value.some(c => c.name === categoryName)
  if (existed && !stillExists && categoryName) {
    await cleanupCategoryFromAllItems(categoryName)
  }
  ensureWholeMediaRegionFromAnnotationSize()
}

async function cleanupCategoryFromAllItems(categoryName) {
  const taskIdVal = core.taskId.value
  const allItems = core.items.value
  const currentIdx = core.currentIndex.value
  const categoriesSnapshot = cloneTaskCategories()

  // Step 1: 清理当前视频的 frameAnnotationMap（当前帧已在 deleteContextMenuCategory 中处理）
  if (isFrameVideoTask.value) {
    const frameMap = video.frameAnnotationMap.value
    const currentFrame = video.currentFrameData.value?.frame
    let modified = false
    for (const [frame, regions] of Object.entries(frameMap)) {
      if (currentFrame !== undefined && String(frame) === String(currentFrame)) continue
      if (!Array.isArray(regions)) continue
      const filtered = regions.filter(r => r.category !== categoryName)
      if (filtered.length !== regions.length) {
        modified = true
        if (filtered.length > 0) {
          frameMap[frame] = filtered
        } else {
          delete frameMap[frame]
        }
      }
    }
    // 当前帧也需要同步 frameAnnotationMap
    if (currentFrame !== undefined && currentFrame !== null) {
      const cf = String(currentFrame)
      const currentRegions = regions.value.filter(r => r.category !== categoryName)
      if (currentRegions.length > 0) {
        frameMap[cf] = [...currentRegions]
      } else {
        delete frameMap[cf]
      }
      modified = true
    }
    if (modified) {
      video.annotatedFrames.value = video.getVideoSaveFrames(frameMap)
      await saveAnnotation(false)
    }
  }

  // Step 2: 遍历其他 item，清理对应类别标注
  const otherItems = []
  for (let i = 0; i < allItems.length; i++) {
    if (i !== currentIdx) otherItems.push(allItems[i])
  }
  if (otherItems.length === 0) return

  cleanupVisible.value = true
  cleanupProgress.value = 0
  cleanupMessage.value = `正在清理 "${categoryName}" 的标注数据...`
  cleanupDetail.value = ''

  const total = otherItems.length
  let affectedCount = 0

  for (let i = 0; i < otherItems.length; i++) {
    const item = otherItems[i]
    cleanupDetail.value = `正在处理: ${item.file_name || item.id} (${i + 1}/${total})`

    try {
      const res = await getAnnotation(taskIdVal, item.id)
      const data = res.data || {}
      const useFrameMapStorage = !isVideoSegTask.value && item.file_type === 'video'

      if (useFrameMapStorage) {
        const frameMap = typeof data.regions === 'object' && !Array.isArray(data.regions)
          ? Object.fromEntries(Object.entries(data.regions).filter(([, v]) => Array.isArray(v)))
          : {}
        let modified = false
        const remainingFrames = []
        for (const [frame, regions] of Object.entries(frameMap)) {
          if (!Array.isArray(regions)) continue
          const filtered = regions.filter(r => r.category !== categoryName)
          if (filtered.length !== regions.length) {
            modified = true
          }
          if (filtered.length > 0) {
            frameMap[frame] = filtered
            remainingFrames.push(Number(frame))
          } else {
            delete frameMap[frame]
          }
        }
        if (modified) {
          await apiSaveAnnotation(taskIdVal, item.id, {
            regions: frameMap,
            messages: data.messages || [],
            jev: data.jev,
            status: data.status || 'annotated',
            tool_type: data.tool_type || '',
            categories: categoriesSnapshot,
            image_width: data.image_width || 0,
            image_height: data.image_height || 0,
            frames: remainingFrames.sort((a, b) => a - b)
          })
          affectedCount++
        }
      } else {
        const regions = Array.isArray(data.regions) ? data.regions : []
        const filtered = regions.filter(r => r.category !== categoryName)
        if (filtered.length !== regions.length) {
          await apiSaveAnnotation(taskIdVal, item.id, {
            regions: filtered,
            messages: data.messages || [],
            jev: data.jev,
            status: data.status || 'annotated',
            tool_type: data.tool_type || '',
            categories: categoriesSnapshot,
            image_width: data.image_width || 0,
            image_height: data.image_height || 0
          })
          affectedCount++
        }
      }
    } catch {
      // 跳过失败的 item
    }
    cleanupProgress.value = Math.round(((i + 1) / total) * 100)
  }

  cleanupVisible.value = false
  ElMessage.success(`已从 ${affectedCount} 个数据项中清理 "${categoryName}" 标注`)
}

async function deleteRegionContextMenu() {
  if (albumMode.value) {
    const index = regionContextMenuIndex.value
    if (index < 0) return
    try {
      await ElMessageBox.confirm('确定删除该标注吗？', '删除确认', {
        confirmButtonText: '确定删除', cancelButtonText: '取消', type: 'warning'
      })
    } catch {
      closeAnyRegionContextMenu()
      return
    }
    const nextRegions = cloneAlbumRegions()
    nextRegions.splice(index, 1)
    const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
      status: nextRegions.length > 0 ? 'annotated' : '',
      categories: cloneTaskCategories()
    })
    if (success === false) return
    albumSelectedRegions.value = nextRegions
    albumSelectedRegionIndex.value = -1
    albumMultiSelectedIndices.value = new Set()
    closeAnyRegionContextMenu()
    ElMessage.success('标注已删除')
    return
  }
  const beforeLength = regions.value.length
  await regionsMod.deleteRegionContextMenu(regionsMod.pushHistory)
  if (isVideoSegTask.value && regions.value.length !== beforeLength) {
    kb.syncCurrentMessagesFromSource()
    await autoSaveVideoSeg()
  }
  ensureWholeMediaRegionFromAnnotationSize()
}

// AI wrappers
async function onAiButtonClick() {
  if (!canUseAi.value) return
  await ai.onAiButtonClick()
}

// Footer complete wrapper
async function onFooterComplete() {
  const hasAiToConfirm = ai.aiMode.value && ai.aiRegions.value.length > 0
  const isDrawingOnCanvas = core.canvasRef.value?.isInDrawing?.() || false

  // 第一次按 F：优先完成/确认待处理的标注，并保存为正式标注（不切换模式）
  if (hasAiToConfirm || isDrawingOnCanvas) {
    if (hasAiToConfirm) {
      ai.onAiConfirm(cats.lastSelectedCategory.value, cats.getCategoryByName)
    } else {
      core.canvasRef.value?.completeCurrentDrawing()
    }
    // 视频模式下标注已直接转为正式标注，保存当前帧
    if (core.isVideoItem.value) {
      try {
        await saveAnnotation(false)
      } catch {
        ElMessage.error('自动保存失败，请手动点击保存按钮')
      }
    }
    return
  }

  // 图片分类标注：点击完成按钮，自动生成整图标注并保存
  if (isImageClassificationTask.value) {
    await classifyCompleteAction()
    return
  }

  // 没有待处理的标注时（再次按 F）：切换"编辑"与"绘图/AI"模式（相当于按 Alt）
  if (canDraw.value) {
    toggleInteractionMode()
  }
}

// Cancel drawing wrapper
function cancelCurrentDrawing() {
  if (ai.aiMode.value) {
    ai.onAiClear()
  }
  if (core.isVideoItem.value) {
    video.tempRegions.value = []
  }
  core.canvasRef.value?.cancelCurrentDrawing()
}

// Save template wrapper
async function confirmSaveTemplate() {
  await cats.confirmSaveTemplate(
    core.systemPromptOptions.value,
    core.questionOptions.value,
    core.videoStep.value,
    core.playbackSpeed.value
  )
}

// Navigation wrappers
async function goToSettings() {
  if (ai.aiMode.value) {
    sessionStorage.setItem('annotation_ai_mode', '1')
  }
  if (core.isVideoItem.value && video.currentFrameData.value) {
    const key = `video_resume_${core.taskId.value}_${core.currentItem.value?.id}`
    sessionStorage.setItem(key, String(video.currentFrameData.value.frame))
  }
  await core.goToSettings(silentSave)
}

function toggleAlbumMode() {
  if (!isImageClassificationTask.value) {
    return
  }
  // 先保存当前标注
  silentSave().then(() => {
    albumMode.value = true
  })
}

function onAlbumItemDblClick(itemId) {
  // 从相册模式切换到单图模式，导航到被双击的图片
  albumMode.value = false
  const index = items.value.findIndex((item) => String(item.id) === String(itemId))
  if (index >= 0) {
    core.currentIndex.value = index
  }
}

function onAlbumCategoriesChange(newCategories) {
  // 同步相册模式的类别变更到单图模式
  if (Array.isArray(newCategories)) {
    const existingMap = new Map(cats.categories.value.map(c => [c.name, c]))
    const merged = newCategories.map(nc => {
      const existing = existingMap.get(nc.name)
      if (existing) return { ...existing, ...nc, id: existing.id }
      return nc
    })
    // 添加新的类别
    for (const nc of newCategories) {
      if (!existingMap.has(nc.name)) {
        merged.push(nc)
      }
    }
    cats.categories.value = merged
  }
}

function onAlbumSelectedCategoryChange(categoryName) {
  cats.lastSelectedCategory.value = categoryName
}

function onAlbumDeleteItems(deletedIds) {
  const deletedSet = new Set(deletedIds)
  core.items.value = core.items.value.filter((item) => !deletedSet.has(item.id))
  // 如果当前图片被删除，尝试导航到下一个
  if (deletedSet.has(core.currentItem.value?.id)) {
    core.currentIndex.value = Math.min(core.currentIndex.value, core.items.value.length - 1)
  }
}

async function onAlbumMessagesUpdate(newMessages) {
  if (!albumSelectedItemId.value) {
    ElMessage.warning('请先在相册中单选一张图片')
    return
  }

  if (effectiveQaIsTarget.value && albumSelectedRegionIndex.value >= 0) {
    const nextRegions = cloneAlbumRegions()
    const targetRegion = nextRegions[albumSelectedRegionIndex.value]
    if (!targetRegion) return
    targetRegion.messages = Array.isArray(newMessages) && newMessages.length > 0
      ? JSON.parse(JSON.stringify(newMessages))
      : [{ role: 'system', content: '' }]
    const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
      categories: cloneTaskCategories()
    })
    if (success === false) return
    albumSelectedRegions.value = nextRegions
    return
  }

  const normalizedMessages = Array.isArray(newMessages) && newMessages.length > 0
    ? JSON.parse(JSON.stringify(newMessages))
    : [{ role: 'system', content: '' }]
  const success = await albumRef.value?.updateSelectedItemMessages?.(normalizedMessages, {
    categories: cloneTaskCategories()
  })
  if (success === false) return
  albumSelectedMessages.value = normalizedMessages
}

async function onAlbumAiGenerate({ index, qa, messages }) {
  if (!qa.question) {
    ElMessage.warning('请先输入问题')
    qaPanelRef.value?.setLoading(index, false)
    return
  }

  if (!albumSelectedItem.value?.url) {
    ElMessage.warning('请先在相册中单选一张图片')
    qaPanelRef.value?.setLoading(index, false)
    return
  }

  const isTargetContext = effectiveQaIsTarget.value
  const targetIndex = albumSelectedRegionIndex.value

  try {
    const res = await apiGenerateAnswer({
      question: qa.question,
      systemPrompt: qa.system_prompt,
      messages,
      imageUrl: albumSelectedItem.value.url
    })
    const answer = res.data?.answer || ''
    const nextMessages = updateAnswerInMessages(messages, index, answer)

    if (isTargetContext && targetIndex >= 0) {
      const nextRegions = cloneAlbumRegions()
      const targetRegion = nextRegions[targetIndex]
      if (!targetRegion) {
        ElMessage.warning('当前目标已不存在，请重新选择')
        return
      }
      targetRegion.messages = nextMessages
      const success = await albumRef.value?.updateSelectedItemRegions?.(nextRegions, {
        categories: cloneTaskCategories()
      })
      if (success === false) return
      albumSelectedRegions.value = nextRegions
    } else {
      const success = await albumRef.value?.updateSelectedItemMessages?.(nextMessages, {
        categories: cloneTaskCategories()
      })
      if (success === false) return
      albumSelectedMessages.value = nextMessages
    }

    ElMessage.success('生成成功')
  } catch (e) {
    ElMessage.error(e?.message || '生成失败')
  } finally {
    qaPanelRef.value?.setLoading(index, false)
  }
}

function onAlbumSelectionChange(data) {
  const source = data.source || 'image-selection'
  const nextItemId = data.itemId ?? null
  const sameItem = String(albumSelectedItemId.value ?? '') === String(nextItemId ?? '')
  albumSelectedItemId.value = nextItemId
  albumSelectedItem.value = data.item || null
  albumSelectedRegions.value = data.regions || []
  albumSelectedMessages.value = Array.isArray(data.messages) && data.messages.length > 0
    ? data.messages
    : [{ role: 'system', content: '' }]
  albumSelectedItemName.value = data.item?.file_name || data.item?.name || ''
  if (source === 'image-selection' || source === 'annotation-change' || !sameItem) {
    resetAlbumRegionSelection()
  } else {
    if (albumSelectedRegionIndex.value >= albumSelectedRegions.value.length) {
      albumSelectedRegionIndex.value = -1
    }
    albumMultiSelectedIndices.value = new Set(
      [...albumMultiSelectedIndices.value].filter(index => index >= 0 && index < albumSelectedRegions.value.length)
    )
  }
  if (!nextItemId) {
    resetAlbumRegionSelection()
  }
  closeAnyRegionContextMenu()
}

function albumPrevPage() {
  albumRef.value?.prevPage()
}

function albumNextPage() {
  albumRef.value?.nextPage()
}

function albumGoToPage(event) {
  const targetPage = Number(event.target.value)
  if (Number.isFinite(targetPage)) {
    albumRef.value?.navigateToPage(targetPage)
  }
}

function albumHandleComplete() {
  albumRef.value?.handleComplete()
}

function albumHandleEdit() {
  albumRef.value?.openEditLabelDialog()
}

async function albumHandleSave() {
  await cats.persistCategories()
  ElMessage.success('相册模式数据已保存')
}

async function handleAlbumClearAnnotations({ singleOnly = false } = {}) {
  const selectedCount = albumPageInfo.value.selectedCount || 0
  if (singleOnly) {
    if (!albumHasSingleSelectedItem.value || selectedCount !== 1) {
      ElMessage.warning('请先在相册中单选一张图片')
      return
    }
  } else if (selectedCount === 0) {
    ElMessage.warning('请先选择图片')
    return
  }

  const confirmText = singleOnly
    ? '确定清除当前图片的分类标注、目标问答和整图问答吗？此操作不会删除标注类别。'
    : `确定清除所选 ${selectedCount} 张图片的分类标注、目标问答和整图问答吗？此操作不会删除标注类别。`
  const successText = singleOnly
    ? '当前图片的分类标注和问答数据已清除'
    : `已清除 ${selectedCount} 张图片的分类标注和问答数据`

  try {
    await ElMessageBox.confirm(confirmText, '清除标注数据', {
      type: 'warning',
      confirmButtonText: '确定清除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  const result = await albumRef.value?.handleClearLabels?.({ showMessage: false })
  if (result?.successCount > 0) {
    albumSelectedMessages.value = [{ role: 'system', content: '' }]
    resetAlbumRegionSelection()
    closeAnyRegionContextMenu()
    ElMessage.success(successText)
  }
}

async function albumHandleClear() {
  await handleAlbumClearAnnotations()
}

async function albumHandleDelete() {
  await albumRef.value?.handleDeleteSelected?.()
}

function goToQuickClassify() {
  if (!isImageClassificationTask.value) {
    return
  }
  // 优先使用内联相册模式，直接在当前页面切换
  toggleAlbumMode()
}

async function goBack() {
  await core.goBack(silentSave)
}

// Watch selectedRegionIndex for message sync
watch(core.selectedRegionIndex, () => { kb.syncCurrentMessagesFromSource() }, { immediate: true })
watch(() => core.taskId.value, async () => {
  await fetchTaskInfo()
}, { immediate: true })
watch(canDraw, (val) => {
  if (!val) {
    interactionMode.value = 'edit'
  }
}, { immediate: true })

watch(albumMode, async (val) => {
  if (!val && isImageClassificationTask.value) {
    // 从相册模式切换回单图模式时，重新加载当前图片的标注数据
    core.loadAnnotation({
      isVideoItem: () => useFrameVideoStorage(),
      onCategoriesLoaded: (data, frameMap) => cats.initCategoriesFromData(data, frameMap),
      onHistoryInit: (snapshot) => {
        regionsMod.historyStack.value = [snapshot]
        regionsMod.historyIndex.value = 0
      }
    })
    ensureWholeMediaRegionFromAnnotationSize()
    kb.syncCurrentMessagesFromSource()
    await nextTick()
    annotationDirty.value = false
  }
})

// Watch currentIndex to reload annotation
watch(core.currentIndex, async () => {
  // 切换文件前导航逻辑已完成保存，取消挂起的分段防抖保存，避免旧数据写入新文件
  cancelVideoSegSave()
  // 立即清空标注数据，防止快速切换时旧数据残留到新图片
  regions.value = []
  annotationData.value.messages = []
  annotationData.value.jev = createDefaultJev()
  currentJev.value = createDefaultJev()
  try {
    const result = await core.loadAnnotation({
      isVideoItem: () => useFrameVideoStorage(),
      onCategoriesLoaded: (data, frameMap) => cats.initCategoriesFromData(data, frameMap),
      onHistoryInit: (snapshot) => {
        regionsMod.historyStack.value = [snapshot]
        regionsMod.historyIndex.value = 0
      }
    })
    if (result && isFrameVideoTask.value) {
      video.annotatedFrames.value = result.videoFrames || []
      video.frameAnnotationMap.value = result.videoFrameMap || {}
    } else if (isVideoSegTask.value) {
      regions.value = sortVideoSegRegions(regions.value)
      core.syncAnnotationsFromRegions()
    }
    ensureWholeMediaRegionFromAnnotationSize()
    kb.syncCurrentMessagesFromSource()
  } finally {
    // 导航完成，释放锁
    await nextTick()
    annotationDirty.value = false
    isNavigating.value = false
  }
})

// Watch item URL
watch(() => core.currentItem.value?.url, (url) => {
  if (url) console.log('[Annotation] 当前图片 URL:', url)
})

// Video frame watch
video.setupFrameWatch(() => cats.applyCategoryVisibility())

// ============================================================
// Lifecycle
// ============================================================
function isInputElement(target) {
  if (!target) return false
  const tagName = target.tagName
  return ['INPUT', 'TEXTAREA', 'SELECT'].includes(tagName) || target.isContentEditable
}

function onAlbumKeyDown(event) {
  if (!albumMode.value) return
  if (isInputElement(event.target)) return

  let handled = true

  if ((event.ctrlKey || event.metaKey) && (event.key === 'S' || event.key === 's')) {
    event.preventDefault()
    albumHandleSave()
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    albumRef.value?.moveSelectionByDirection?.('left', { extend: event.shiftKey })
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    albumRef.value?.moveSelectionByDirection?.('right', { extend: event.shiftKey })
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    albumRef.value?.moveSelectionByDirection?.('up', { extend: event.shiftKey })
  } else if (event.key === 'ArrowDown') {
    event.preventDefault()
    albumRef.value?.moveSelectionByDirection?.('down', { extend: event.shiftKey })
  } else if (event.key === 'A' || event.key === 'a') {
    event.preventDefault()
    albumPrevPage()
  } else if (event.key === 'D' || event.key === 'd') {
    event.preventDefault()
    albumNextPage()
  } else if (event.key === 'Q' || event.key === 'q') {
    event.preventDefault()
    albumMode.value = false
  } else if (event.key === 'F' || event.key === 'f') {
    event.preventDefault()
    albumHandleComplete()
  } else if (event.key === 'E' || event.key === 'e') {
    event.preventDefault()
    albumHandleEdit()
  } else if (event.key === 'Delete' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault()
    albumHandleDelete()
  } else if (event.key === 'Delete') {
    event.preventDefault()
    albumHandleClear()
  } else if (event.key === 'Escape') {
    event.preventDefault()
    albumMode.value = false
  } else {
    handled = false
  }

  if (handled) {
    event.stopImmediatePropagation()
  }
}

function onCanvasDblClick() {
  // 单图模式下双击图片Canvas切换到相册模式（仅图片分类任务）
  if (!albumMode.value && isImageClassificationTask.value) {
    toggleAlbumMode()
  }
}

// ============================================================
// 刷新/关闭页面时的未保存数据保护
// ============================================================
let allowUnload = false
let unloadPromptTimer = null
let savePromptOpen = false

function hasUnsavedAnnotation() {
  return annotationDirty.value && !albumMode.value && Boolean(core.currentItem.value)
}

function buildUnloadSavePayload() {
  const base = {
    messages: annotationData.value.messages,
    jev: annotationData.value.jev,
    status: 'annotated',
    tool_type: core.currentTool.value,
    categories: cats.categories.value,
    image_width: annotationData.value.imageWidth,
    image_height: annotationData.value.imageHeight
  }
  if (isVideoSegTask.value) {
    return { ...base, regions: sortVideoSegRegions(regions.value) }
  }
  if (useFrameVideoStorage()) {
    const frameMap = video.frameAnnotationMap.value
    return {
      ...base,
      regions: { ...frameMap },
      frames: video.getVideoSaveFrames(frameMap)
    }
  }
  return { ...base, regions: regions.value }
}

// 页面真正离开前用 keepalive 请求兜底保存，避免用户确认离开后数据丢失
function flushUnloadSave() {
  const item = core.currentItem.value
  if (!item) return
  const token = localStorage.getItem('token')
  const url = `/api/annotations/tasks/${core.taskId.value}/items/${item.id}/annotation`
  try {
    fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {})
      },
      body: JSON.stringify(buildUnloadSavePayload()),
      keepalive: true
    }).catch(() => {})
  } catch {
    // 请求体超过 keepalive 限制等异常时静默忽略
  }
}

function onBeforeUnload(event) {
  if (allowUnload || !hasUnsavedAnnotation()) return
  event.preventDefault()
  event.returnValue = ''
  // 若用户在原生确认框中选择留在页面，再弹自定义保存框
  if (unloadPromptTimer) clearTimeout(unloadPromptTimer)
  unloadPromptTimer = setTimeout(() => {
    unloadPromptTimer = null
    if (document.visibilityState === 'visible') {
      void promptSaveAfterStay()
    }
  }, 200)
}

function onPageHide() {
  if (allowUnload || !hasUnsavedAnnotation()) return
  flushUnloadSave()
}

async function promptSaveBeforeRefresh() {
  if (savePromptOpen || !hasUnsavedAnnotation()) return
  savePromptOpen = true
  try {
    await ElMessageBox.confirm('检测到未保存的标注数据，是否保存后刷新？', '保存确认', {
      confirmButtonText: '保存并刷新',
      cancelButtonText: '直接刷新',
      distinguishCancelAndClose: true,
      type: 'warning'
    })
    try {
      await saveAnnotation(false)
    } catch {
      ElMessage.error('保存失败，已取消刷新')
      return
    }
    allowUnload = true
    window.location.reload()
  } catch (action) {
    if (action === 'cancel') {
      allowUnload = true
      window.location.reload()
    }
  } finally {
    savePromptOpen = false
  }
}

async function promptSaveAfterStay() {
  if (savePromptOpen || !hasUnsavedAnnotation()) return
  savePromptOpen = true
  try {
    await ElMessageBox.confirm('检测到未保存的标注数据，是否立即保存？', '保存确认', {
      confirmButtonText: '保存',
      cancelButtonText: '不保存',
      type: 'warning'
    })
    await saveAnnotation(true)
  } catch {
    // 用户选择不保存
  } finally {
    savePromptOpen = false
  }
}

function onRefreshKeyDown(event) {
  const isRefresh = event.key === 'F5'
    || ((event.ctrlKey || event.metaKey) && (event.key === 'r' || event.key === 'R'))
  if (!isRefresh || !hasUnsavedAnnotation()) return
  event.preventDefault()
  if (!savePromptOpen) {
    void promptSaveBeforeRefresh()
  }
}

onMounted(async () => {
  const templates = await core.loadSettings()
  cats.availableTemplates.value = templates
  await core.loadItems()
  const result = await core.loadAnnotation({
    isVideoItem: () => useFrameVideoStorage(),
    onCategoriesLoaded: (data, frameMap) => cats.initCategoriesFromData(data, frameMap),
    onHistoryInit: (snapshot) => {
      regionsMod.historyStack.value = [snapshot]
      regionsMod.historyIndex.value = 0
    }
  })
  if (result && isFrameVideoTask.value) {
    video.annotatedFrames.value = result.videoFrames || []
    video.frameAnnotationMap.value = result.videoFrameMap || {}
  } else if (isVideoSegTask.value) {
    regions.value = sortVideoSegRegions(regions.value)
    core.syncAnnotationsFromRegions()
  }
  ensureWholeMediaRegionFromAnnotationSize()
  kb.syncCurrentMessagesFromSource()

  window.addEventListener('keydown', onAlbumKeyDown)
  window.addEventListener('keydown', kb.onKeyDown)
  window.addEventListener('keydown', ai.onAiKeyDown)
  window.addEventListener('keyup', kb.onKeyUp)
  window.addEventListener('mousemove', onGlobalMouseMove)
  document.addEventListener('click', regionsMod.closeAllContextMenus)
  window.addEventListener('beforeunload', onBeforeUnload)
  window.addEventListener('pagehide', onPageHide)
  window.addEventListener('keydown', onRefreshKeyDown)

  video.resumePlaybackPosition(core.taskId.value, core.currentItem.value)

  // 从「标注设置」页面返回时恢复 AI 模式状态
  await ai.restoreAiMode()

  await nextTick()
  annotationDirty.value = false
})

onUnmounted(() => {
  flushVideoSegSave()
  if (unloadPromptTimer) {
    clearTimeout(unloadPromptTimer)
    unloadPromptTimer = null
  }
  window.removeEventListener('keydown', kb.onKeyDown)
  window.removeEventListener('keydown', ai.onAiKeyDown)
  window.removeEventListener('keydown', onAlbumKeyDown)
  window.removeEventListener('keyup', kb.onKeyUp)
  window.removeEventListener('mousemove', onGlobalMouseMove)
  window.removeEventListener('beforeunload', onBeforeUnload)
  window.removeEventListener('pagehide', onPageHide)
  window.removeEventListener('keydown', onRefreshKeyDown)
  document.removeEventListener('click', regionsMod.closeAllContextMenus)
})
</script>

<style scoped>
/*顶部导航栏*/

:deep(.el-button:focus-visible),
:deep(.el-button:focus),
:deep(button:focus-visible),
button:focus-visible {
  outline: none;
  box-shadow: none;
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
  color: white;
  margin: 1px;
  border-radius: 5px;
  height: 40px;
  padding: 15px;
}

.view-header-left,
.view-header-right {
  display: flex;
  align-items: center;
  flex: 1;
}

.view-header-right {
  justify-content: flex-end;
}

.view-header-center {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: center;
}

.view-left {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 180px minmax(0, 1fr) 6px 350px;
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

.panel-resizer {
  position: relative;
  align-self: stretch;
  width: 2px;
  border-radius: 3px;
  cursor: col-resize;
  touch-action: none;
  background: transparent;
  transition: background 0.15s ease;
}

.panel-resizer::after {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 1px;
  height: 36px;
  border-radius: 1px;
  background: rgba(75,178,107, 0.5);
}

.panel-resizer:hover {
  background: rgba(75,178,107, 1.0);
}

.panel-resizer:hover::after {
  background: rgba(75,178,107, 1.0);
}

.panel-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
}

.panel-section-fill {
  flex: 1;
}

.panel-section--qa {
  overflow: hidden;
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
  transition: color 0.2s ease;
}

.category-title-label:hover {
  color: #4bb26b;
}

.view-footer-actions {
  display: flex;
  gap: 2px;
}

.goback-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent; /* 改为透明 */
  height: 30px;
  font-size: 14px;
  font-weight: 500;
  color: whitesmoke;
}

.goback-button:hover {
  font-weight: 700;
  background: transparent; /* 改为透明 */
  color: #ffffff;
  transform: translateY(-1px);
}

.control-button {
  margin: 0;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: transparent; /* 改为透明 */
  height: 30px;
  font-size: 14px;
  font-weight: 500;
  color: whitesmoke;
  outline: none;
}

.control-button:hover {
  font-weight: 700;
  background: transparent; /* 改为透明 */
  color: #ffffff;
  transform: translateY(-1px);
}

.control-button.is-active {
  background: #218a4a;
  color: #ffffff;
  border-color: #218a4a;
}


.control-button :deep(.el-icon) {
  margin-right: 6px;
}

.del-data-btn,
.add-category-btn {
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0px;
  margin-right: 0px;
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


.del-data-btn:hover {
  border-color: #b63e3e;
  background: #b63e3e;
  color: #fdecec;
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

.context-menu-item-danger {
  color: #f56c6c;
}

.context-menu-item-danger:hover {
  background: #fef0f0;
  color: #f56c6c;
}

.context-menu-item.is-disabled {
  color: #c0c0c0;
  cursor: not-allowed;
}

.context-menu-item.is-disabled:hover {
  background: transparent;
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
  gap: 2px;
  flex-shrink: 0;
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

.category-empty {
  font-size: 12px;
  color: #999;
  text-align: center;
  padding: 8px;
}

.category-title-actions {
  display: flex;
  align-items: center;
  gap: 0;
}

.category-title-actions :deep(.el-button) {
  margin-left: 0 !important;
  margin-right: 0 !important;
}

.import-template-desc {
  font-size: 13px;
  color: #666;
  margin: 0 0 12px 0;
  line-height: 1.6;
}

.import-template-empty {
  font-size: 13px;
  color: #999;
  text-align: center;
  padding: 20px;
}

.import-template-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.import-template-item {
  padding-left: 8px;
}

.import-tpl-name {
  font-weight: 500;
  color: #333;
  margin-right: 4px;
}

.import-tpl-count {
  font-size: 12px;
  color: #999;
}

/* 类别选择弹窗 */
.category-dialog-content {
  padding: 1px 0;
}

.category-option {
  display: flex;
  align-items: center;
  gap: 8px;
}

.category-option-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  display: inline-block;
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

/*标注区域列表*/
.data-item-end,
.data-item {
  flex: 1;
  overflow: auto;
  display: flex;
  flex-direction: column;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  padding: 1px 1px 1px 1px;
}
.data-item {
  min-height: 180px;
  max-height: 250px;
}
.data-item-end {
  min-height: 200px;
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
}

.data-list-item.segment-list-item {
  height: auto;
  align-items: stretch;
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
  opacity: 0.45;
}

.data-list-item.is-hidden-cat .category-color-dot {
  filter: grayscale(100%);
}

.data-list-item.is-hidden-cat:hover {
  opacity: 0.7;
}

.data-list-item.is-hidden-region {
  opacity: 0.45;
}

.data-list-item.is-hidden-region:hover {
  opacity: 0.7;
}

.tool-icon {
  width: 14px;
  height: 12px;
  margin-right: 6px;
  flex-shrink: 0;
}

.region-info {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
}

.region-color-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 2px solid;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 10px;
  font-weight: bold;
  line-height: 1;
  text-shadow: 0 0 12px currentColor;
}

.region-type-icon {
  width: 14px;
  height: 12px;
  flex-shrink: 0;
}

.label-list-item:hover .region-type-icon {
  color: #ffffff;
}

.label-list-item.is-selected .region-type-icon {
  color: #666;
}

.label-list-item.is-selected:hover .region-type-icon {
  color: #ffffff;
}

.region-list-text {
  font-size: 13px;
  color: var(--text-color);
  word-break: break-all;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.label-list-item:hover .region-list-text {
  color: #ffffff;
}

.label-list-item.is-selected .region-list-text {
  color: var(--text-color);
}

.label-list-item.is-selected:hover .region-list-text {
  color: #ffffff;
}

.region-actions {
  display: flex;
  gap: 5px;
  margin: 0px;
  padding: 0px;
  flex-shrink: 0;
}

.segment-region-info {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.segment-region-main {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.segment-region-category {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.segment-region-meta {
  display: flex;
  gap: 0px;
  padding-left: 16px;
  font-size: 12px;
  color: #666666;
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
  overflow: hidden;
  border-radius: 5px;
  background: #DCDCDC;
}

.qa-wrapper {
  flex: 1;
  min-height: 0;
  overflow: auto;
  border-radius: 12px;
  background: var(--white);
}

.qa-panel-subtitle {
  font-size: 12px;
  font-weight: 400;
  color: #666;
  margin-left: 8px;
}

.qa-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 20px;
  text-align: center;
}

.qa-empty-text {
  font-size: 14px;
  color: #666;
  margin-bottom: 8px;
}

.qa-empty-hint {
  font-size: 12px;
  color: #999;
}

.qa-mode-badge {
  font-size: 11px;
  font-weight: 500;
  padding: 2px 8px;
  border-radius: 10px;
  margin-left: 8px;
  cursor: pointer;
  user-select: none;
}

.qa-mode-image {
  background: #e8f5e9;
  color: #2e7d32;
}

.qa-mode-target {
  background: #e3f2fd;
  color: #1565c0;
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
  background: transparent; /* 改为透明 */
  height: 30px;
  width: 110px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-color);
}

.footer-button:hover {
  font-weight: 700;
  background: transparent; /* 改为透明 */
  color: var(--text-color);
  transform: translateY(-1px);
}

.footer-button.is-active {
  background: #218a4a;
  color: #ffffff;
  border-color: #218a4a;
}


.footer-action {
  min-width: 50px;
  margin: 0px 5px;
}


.view-footer {
  position: relative;
  padding: 4px;
}

.view-footer-actions {
  justify-content: center;
  flex-wrap: wrap;
  position: relative;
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

/* ========================================
   面板折叠
   ======================================== */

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

.panel-toggle-right {
  left: -4px;
}

.panel-content {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  gap: 6px;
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
}

.footer-toggle-btn:hover {
  background: #666666;
  color: #fff;
}

.footer-collapsed {
  top: -2px;
  padding: 0px 0px !important;
  position: relative;
}

.footer-collapsed .footer-content {
  display: none;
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

@media (max-width: 1440px) {
  .view-left {
    grid-template-columns: 200px minmax(0, 1fr) 340px;
  }
}

@media (max-width: 1180px) {
  .page-container {
    height: auto;
    min-height: 100vh;
  }

  .page-header {
    flex-direction: column;
    align-items: stretch;
  }

  .view-left {
    grid-template-columns: 1fr;
  }

  .view-center {
    min-height: 320px;
  }
}

/* ========================================
   AI辅助标注样式
   ======================================== */

.footer-ai-switch {
  position: absolute;
  left: 1px;
  top: 50%;
  transform: translateY(-50%);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 8px;
  height: 28px;
  border-radius: 6px;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s;
}

.footer-ai-switch:hover {
  background: rgba(75, 178, 107, 0.08);
}

.footer-ai-switch-label {
  font-size: 13px;
  font-weight: 600;
  color: #666;
  letter-spacing: 0.5px;
  line-height: 1;
}

.footer-ai-switch-track {
  position: relative;
  width: 36px;
  height: 20px;
  border-radius: 10px;
  background: #c8c8c8;
  transition: background 0.25s;
  flex-shrink: 0;
}

.footer-ai-switch-track.is-on {
  background: #4bb26b;
}

.footer-ai-switch-track.is-predicting {
  background: #ff8c00;
}

.footer-ai-switch-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
  transition: transform 0.25s;
}

.footer-ai-switch-track.is-on .footer-ai-switch-thumb,
.footer-ai-switch-track.is-predicting .footer-ai-switch-thumb {
  transform: translateX(16px);
}

.footer-ai-switch-status {
  font-size: 12px;
  font-weight: 600;
  color: #999;
  min-width: 28px;
  text-align: center;
}

.footer-ai-switch-track.is-on ~ .footer-ai-switch-status {
  color: #4bb26b;
}

.footer-ai-switch-track.is-predicting ~ .footer-ai-switch-status {
  color: #ff8c00;
}

.ai-active,
.is-ai-confirm {
  font-weight: 700;
}

.is-ai-confirm:hover {
  background: rgba(0, 200, 100, 0.25) !important;
}

/* 类别清理进度遮罩 */
.cleanup-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.cleanup-dialog {
  background: #fff;
  padding: 36px 48px;
  border-radius: 12px;
  min-width: 460px;
  text-align: center;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.18);
}

.cleanup-text {
  margin-top: 18px;
  font-size: 15px;
  color: #303133;
  font-weight: 500;
}

.cleanup-sub {
  margin-top: 8px;
  font-size: 13px;
  color: #909399;
}

</style>
