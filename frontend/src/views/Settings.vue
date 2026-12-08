<template>
  <div class="settings-view">
    <header class="settings-view-header">
      <div class="header-left">
        <el-button class="goback-button" @click="goBack">
          <div style="font-size: 18px;padding-right: 4px"><</div>返回
        </el-button>
      </div>
      <div class="view-header-center">
        <span class="status-chip"><div style="font-size: 18px;">⚙</div>标注设置</span>
      </div>
      <div class="header-right"></div>
    </header>

    <div class="settings-view-body">
      <el-alert
          class="settings-alert"
          type="success"
          :closable="false"
          show-icon
          title="这些设置会保存到数据库，下次进入标注页面会自动加载。"
      />
      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="categoryExpanded = !categoryExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': categoryExpanded }"><ArrowRight /></el-icon>
            <span>♊ 标注类别</span>
          </div>
          <el-button class="restore-section-btn" size="small" @click.stop="restoreCategoryTemplates">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="categoryExpanded">
        <div class="panel-section-subtitle">管理类别模板，每个模板包含一组类别定义，标注时可快速切换使用。</div>

        <div class="template-list">
          <div
              v-for="(tpl, tplIdx) in categoryTemplates"
              :key="tpl.id"
              class="template-item"
              :class="getTemplateCardClass(tplIdx)"
              draggable="true"
              @dragstart="handleTemplateDragStart(tplIdx)"
              @dragover.prevent="handleTemplateDragOver($event, tplIdx)"
              @drop="handleTemplateDrop(tplIdx)"
              @dragend="handleTemplateDragEnd"
          >
            <div class="template-item-header" @click="toggleTemplateCollapse(tplIdx)">
              <div class="template-item-left">
                <button
                    type="button"
                    class="drag-handle"
                    title="拖拽排序"
                    aria-label="拖拽排序"
                >
                  <span></span>
                  <span></span>
                  <span></span>
                </button>
                <template v-if="tpl.editingName">
                  <el-input
                      v-model="tpl.tempName"
                      size="small"
                      maxlength="20"
                      class="template-name-input"
                      placeholder="模板名称"
                      style="width: 160px"
                      @click.stop
                  />
                  <el-button class="control-button" type="primary" size="small" @click.stop="saveTemplateName(tplIdx)">
                    <el-icon><Check/></el-icon>
                  </el-button>
                  <el-button class="control-button" size="small" @click.stop="cancelTemplateName(tplIdx)">
                    <el-icon><Close/></el-icon>
                  </el-button>
                </template>
                <template v-else>
                  <span class="template-name" @dblclick.stop="editTemplateName(tplIdx)">{{ tpl.name }}</span>
                  <span class="template-category-count">({{ tpl.categories.length }})</span>
                </template>
              </div>
              <div class="template-item-actions">
                <el-button class="control-button" size="small" @click.stop="addCategoryToTemplate(tplIdx)">
                  <el-icon><Plus/></el-icon>
                  添加
                  </el-button>
                <el-button class="control-button" size="small" @click.stop="copyTemplate(tplIdx)">
                  <el-icon><CopyDocument/></el-icon>
                  复制
                </el-button>
                <el-button class="control-button" type="primary" size="small" @click.stop="editTemplateName(tplIdx)">
                  <el-icon><Edit/></el-icon>
                  编辑
                </el-button>
                <el-button class="control-button is-danger" size="small" @click.stop="removeTemplate(tplIdx)">
                  <el-icon><Delete/></el-icon>
                  删除
                </el-button>
              </div>
            </div>

            <div v-if="tpl.categories.length === 0" class="template-empty">
              暂无类别，点击「添加类别」创建
            </div>
            <div v-else class="template-categories-wrapper">
              <div v-show="!tpl.collapsed" class="template-categories-list">
                <div
                    v-for="(cat, catIdx) in tpl.categories"
                    :key="cat.id"
                    class="template-category-item"
                >
                  <div class="template-category-item-main" @click="openEditCategoryInTemplate(tplIdx, cat)">
                    <span class="category-chip-index">{{ catIdx + 1 }}</span>
                    <span
                        class="category-color-dot"
                        :style="{ backgroundColor: cat.color, borderColor: cat.color }"
                    />
                    <span class="category-chip-name">{{ cat.name }}</span>
                    <span class="category-chip-line">线宽: {{ cat.lineWidth }}</span>
                  </div>
                  <el-button
                      class="control-button is-danger"
                      size="small"
                      @click.stop="removeCategoryFromTemplate(tplIdx, cat)"
                  >
                    <el-icon><Delete/></el-icon>
                  </el-button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <el-button class="control-button add-button" @click="addTemplate">
          <el-icon><Plus/></el-icon>
          新建模板
        </el-button>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="samExpanded = !samExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': samExpanded }"><ArrowRight /></el-icon>
            <span>🤖 辅助标注</span>
          </div>
          <el-button v-if="isAdmin" class="restore-section-btn" size="small" @click.stop="restoreSamModels">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="samExpanded">
        <div class="panel-section-subtitle">请选择一个模型用于AI辅助标注。</div>
        <div v-if="!isAdmin" style="margin-bottom: 12px;">
          <el-alert type="info" :closable="false" show-icon title="辅助标注模型仅管理员可修改，当前为只读模式。" />
        </div>
        <div class="settings-list"> 
          <div v-if="samLoading" class="sam-status-loading">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>正在加载模型，请稍候...</span>
          </div>
          <div v-else-if="samModels.length === 0" class="sam-status-empty">
            未检测到可用的SAM模型文件，请确认模型文件已放置在 backend/data/models 目录下。
          </div>
          <div v-else class="sam-model-list">
            <div
                v-for="model in samModels"
                :key="model.name"
                class="sam-model-item"
                :class="{ 'is-selected': samSelectedModel === model.name, 'is-loaded': samLoadedModel === model.name, 'is-readonly': !isAdmin }"
                @click="isAdmin && (samSelectedModel = model.name)"
            >
              <div class="sam-model-name">
                {{ model.display_name }}
                <span v-if="samLoadedModel === model.name" class="sam-loaded-tag">已加载</span>
              </div>
              <div class="sam-model-provider">{{ formatSamModelMeta(model) }}</div>
              <div v-if="model.description" class="sam-model-desc">{{ model.description }}</div>
            </div>
          <div class="settings-form" style="margin-top: 0px;">
            <div class="settings-form-item">
              <span class="settings-form-label">轮廓精度</span>
              <el-input-number v-model="samEpsilon" :min="0.00001" :max="1.0" :step="0.00001" :precision="5" size="small"/>
              <span class="settings-form-tip">控制多边形近似精度，值越小精度越高（默认 0.001）</span>
            </div>
        </div>
          </div>
        </div>
        <el-button
            v-if="samModels.length > 0 && isAdmin"
            class="control-button add-button"
            type="primary"
            :disabled="!samSelectedModel || samLoading"
            :loading="samLoading"
            @click="initSamInSettings"
        >
          初始AI模型
        </el-button>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="videoExpanded = !videoExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': videoExpanded }"><ArrowRight /></el-icon>
            <span>🎬 视频参数</span>
          </div>
          <el-button class="restore-section-btn" size="small" @click.stop="restoreVideoSettings">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="videoExpanded">
        <div class="panel-section-subtitle">设置快进/快退步长、抽帧频率、播放速度等参数。</div>
        <div class="settings-form">
          <div class="settings-form-item">
            <span class="settings-form-label">进退步长</span>
            <el-input-number v-model="videoStep" :min="1" :max="60" :step="1" size="small"/>
            <span class="settings-form-tip">设置快进/快退步长，默认5帧</span>
          </div>
          <div class="settings-form-item">
            <span class="settings-form-label">抽帧频率</span>
            <el-input-number v-model="videoFps" :min="0.5" :max="12" :step="0.5" :precision="1" size="small"/>
            <span class="settings-form-tip">设置抽帧频率FPS，默认2帧</span>
          </div>
          <div class="settings-form-item">
            <span class="settings-form-label">播放速度</span>
            <el-input-number v-model="playbackSpeed" :min="0.1" :max="3" :step="0.1" :precision="1" size="small"/>
            <span class="settings-form-tip">设置播放默认速度，默认1x</span>
          </div>
        </div>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="vqaExpanded = !vqaExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': vqaExpanded }"><ArrowRight /></el-icon>
            <span>🙆🏻‍♂️ VQA模型</span>
          </div>
          <el-button class="restore-section-btn" size="small" @click.stop="restoreVqaConfig">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="vqaExpanded">
        <div class="panel-section-subtitle">配置视觉问答（VQA）功能使用的 AI 模型，支持 OpenAI 兼容接口。
        </div>
        <div class="panel-section-subtitle">
          API密钥申请地址：
          <a href="https://api-docs.deepseek.com/zh-cn/" target="_blank">DeepSeek</a> | 
          <a href="https://bailian.console.aliyun.com/cn-beijing" target="_blank">Qwen大模型</a> | 
          <a href="https://platform.kimi.com" target="_blank">Kimi大模型</a>
        </div>
        <div class="settings-form vqa-config-form">
          <div class="settings-form-item">
            <span class="settings-form-label">选择模型</span>
            <el-select
              v-model="vqaModelName"
              size="small"
              style="width: 100%"
              filterable
              allow-create
              placeholder="选择或输入模型名称"
              @change="onVqaModelChange"
            >
              <el-option
                v-for="m in vqaPresetModels"
                :key="m.name"
                :label="m.label"
                :value="m.name"
              />
            </el-select>
          </div>
          <div class="settings-form-item">
            <span class="settings-form-label">API地址</span>
            <el-input
              v-model="vqaApiUrl"
              size="small"
              style="width: 100%"
              placeholder="请输入 API 地址"
            />
          </div>
          <div class="settings-form-item">
            <span class="settings-form-label">API密钥</span>
            <el-input
              v-model="vqaApiKey"
              size="small"
              type="password"
              show-password
              autocomplete="new-password"
              style="width: 100%"
              placeholder="请输入 API 密钥"
            />
          </div>
        </div>

        <div class="vqa-test-result" v-if="vqaTestResult">
          <el-alert
            :title="vqaTestResult.message"
            :type="vqaTestResult.success ? 'success' : 'error'"
            :closable="false"
            show-icon
          >
            <template v-if="vqaTestResult.success && vqaTestResult.response">
              <div class="vqa-test-response">模型返回: {{ vqaTestResult.response }}</div>
            </template>
          </el-alert>
        </div>

        <div class="vqa-config-actions">
          <el-button
            class="control-button add-button"
            type="warning"
            :loading="vqaTesting"
            @click="testVqaConnection"
          >
            <el-icon><Connection /></el-icon>
            测试连接
          </el-button>
          <el-button
            class="control-button add-button"
            type="primary"
            :loading="vqaSaving"
            @click="saveVqaConfig"
          >
            <el-icon><Check /></el-icon>
            保存配置
          </el-button>
        </div>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="faqExpanded = !faqExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': faqExpanded }"><ArrowRight /></el-icon>
            <span>❓ VQA问题</span>
          </div>
          <el-button class="restore-section-btn" size="small" @click.stop="restoreFaqs">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="faqExpanded">
        <div class="panel-section-subtitle">作为问题模板快速复用，支持增删改。</div>
        <div class="settings-list">
          <div
              v-for="(row, index) in faqs"
              :key="`faq-${index}`"
              class="settings-list-item"
              :class="getDragCardClass('faq', index)"
              draggable="true"
              @dragstart="handleDragStart('faq', index)"
              @dragover.prevent="handleDragOver($event, 'faq', index)"
              @drop="handleDrop('faq', index)"
              @dragend="handleDragEnd"
          >
            <div class="settings-list-item-header">
              <div class="settings-list-item-left">
                <button
                    type="button"
                    class="drag-handle"
                    title="拖拽排序"
                    aria-label="拖拽排序"
                >
                  <span></span>
                  <span></span>
                  <span></span>
                </button>
                <span class="settings-list-item-index">{{ index + 1 }}</span>
              </div>
              <div class="settings-list-item-actions">
                <template v-if="row.editing">
                  <el-button class="control-button" type="primary" size="small" @click="saveFaq(index)">
                    <el-icon>
                      <Check/>
                    </el-icon>
                    保存
                  </el-button>
                  <el-button class="control-button" size="small" @click="cancelFaq(index)">
                    <el-icon>
                      <Close/>
                    </el-icon>
                    取消
                  </el-button>
                </template>
                <template v-else>
                  <el-button class="control-button" type="primary" size="small" @click="editFaq(index)">
                    <el-icon>
                      <Edit/>
                    </el-icon>
                    编辑
                  </el-button>
                  <el-button class="control-button is-danger" size="small" @click="removeFaq(index)">
                    <el-icon>
                      <Delete/>
                    </el-icon>
                    删除
                  </el-button>
                </template>
              </div>
            </div>

            <el-input
                v-if="row.editing"
                v-model="row.tempValue"
                type="textarea"
                :rows="3"
                maxlength="120"
                show-word-limit
                placeholder="请输入常见问题"
                class="settings-input"
            />
            <div v-else class="settings-list-item-content">{{ row.value }}</div>
          </div>
        </div>
        <el-button class="control-button add-button" @click="addFaq">
          <el-icon>
            <Plus/>
          </el-icon>
          添加问题
        </el-button>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="jevTemplateExpanded = !jevTemplateExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': jevTemplateExpanded }"><ArrowRight /></el-icon>
            <span>🎯 JEV模板</span>
          </div>
        </div>
        <template v-if="jevTemplateExpanded">
        <div class="panel-section-subtitle">配置全局 JEV 任务模板，标注时可在 JEV 面板一键导入。</div>
        <div v-if="jevTemplates.length === 0" class="template-empty">
          暂无模板，点击「新建模板」创建
        </div>
        <div v-else class="template-list">
          <div
              v-for="(tpl, tplIdx) in jevTemplates"
              :key="tpl.id"
              class="template-item"
          >
            <div class="template-item-header" @click="toggleJevTemplateCollapse(tplIdx)">
              <div class="template-item-left">
                <template v-if="tpl.editingName">
                  <el-input
                      v-model="tpl.tempName"
                      size="small"
                      maxlength="30"
                      class="template-name-input"
                      placeholder="模板名称"
                      style="width: 160px"
                      @click.stop
                  />
                  <el-button class="control-button" type="primary" size="small" @click.stop="saveJevTemplateName(tplIdx)">
                    <el-icon><Check/></el-icon>
                  </el-button>
                  <el-button class="control-button" size="small" @click.stop="cancelJevTemplateName(tplIdx)">
                    <el-icon><Close/></el-icon>
                  </el-button>
                </template>
                <template v-else>
                  <span class="template-name" @dblclick.stop="editJevTemplateName(tplIdx)">{{ tpl.name }}</span>
                  <span class="template-category-count">({{ tpl.jev.question.length }} 个任务)</span>
                </template>
              </div>
              <div class="template-item-actions">
                <el-button class="control-button" size="small" @click.stop="exportJevTemplate(tplIdx)">
                  <el-icon><Download/></el-icon>
                  导出
                </el-button>
                <el-button class="control-button" size="small" @click.stop="copyJevTemplate(tplIdx)">
                  <el-icon><CopyDocument/></el-icon>
                  复制
                </el-button>
                <el-button class="control-button" type="primary" size="small" @click.stop="editJevTemplateName(tplIdx)">
                  <el-icon><Edit/></el-icon>
                  编辑
                </el-button>
                <el-button class="control-button is-danger" size="small" @click.stop="removeJevTemplate(tplIdx)">
                  <el-icon><Delete/></el-icon>
                  删除
                </el-button>
              </div>
            </div>
            <div v-show="!tpl.collapsed" class="jev-template-editor">
              <JEVPanel :jev="tpl.jev" :show-import="false" @update:jev="updateJevTemplate(tplIdx, $event)" />
            </div>
          </div>
        </div>
        <div class="jev-template-actions">
          <el-button class="control-button add-button" @click="addJevTemplate">
            <el-icon><Plus/></el-icon>
            新建模板
          </el-button>
          <el-button class="control-button add-button" @click="triggerJevTemplateImport">
            <el-icon><Upload/></el-icon>
            导入模板
          </el-button>
          <input
              ref="jevTemplateFileInput"
              type="file"
              accept=".json,application/json"
              class="jev-template-file-input"
              @change="handleJevTemplateFileChange"
          />
        </div>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="promptExpanded = !promptExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': promptExpanded }"><ArrowRight /></el-icon>
            <span>💬 系统提示词</span>
          </div>
          <el-button class="restore-section-btn" size="small" @click.stop="restoreSystemPrompts">
            <el-icon><RefreshLeft/></el-icon>
            恢复默认
          </el-button>
        </div>
        <template v-if="promptExpanded">
        <div class="panel-section-subtitle">用于约束 AI 回答风格与标注标准，支持增删改。</div>
        <div class="settings-list">
          <div
              v-for="(row, index) in systemPrompts"
              :key="`prompt-${index}`"
              class="settings-list-item"
              :class="getDragCardClass('prompt', index)"
              draggable="true"
              @dragstart="handleDragStart('prompt', index)"
              @dragover.prevent="handleDragOver($event, 'prompt', index)"
              @drop="handleDrop('prompt', index)"
              @dragend="handleDragEnd"
          >
            <div class="settings-list-item-header">
              <div class="settings-list-item-left">
                <button
                    type="button"
                    class="drag-handle"
                    title="拖拽排序"
                    aria-label="拖拽排序"
                >
                  <span></span>
                  <span></span>
                  <span></span>
                </button>
                <span class="settings-list-item-index">{{ index + 1 }}</span>
              </div>
              <div class="settings-list-item-actions">
                <template v-if="row.editing">
                  <el-button class="control-button" type="primary" size="small" @click="savePrompt(index)">
                    <el-icon>
                      <Check/>
                    </el-icon>
                    保存
                  </el-button>
                  <el-button class="control-button" size="small" @click="cancelPrompt(index)">
                    <el-icon>
                      <Close/>
                    </el-icon>
                    取消
                  </el-button>
                </template>
                <template v-else>
                  <el-button class="control-button" type="primary" size="small" @click="editPrompt(index)">
                    <el-icon>
                      <Edit/>
                    </el-icon>
                    编辑
                  </el-button>
                  <el-button class="control-button is-danger" size="small" @click="removePrompt(index)">
                    <el-icon>
                      <Delete/>
                    </el-icon>
                    删除
                  </el-button>
                </template>
              </div>
            </div>

            <el-input
                v-if="row.editing"
                v-model="row.tempValue"
                type="textarea"
                :rows="4"
                maxlength="300"
                show-word-limit
                placeholder="请输入系统提示词"
                class="settings-input"
            />
            <div v-else class="settings-list-item-content">{{ row.value }}</div>
          </div>
        </div>
        <el-button class="control-button add-button" @click="addPrompt">
          <el-icon>
            <Plus/>
          </el-icon>
          添加提示词
        </el-button>
        </template>
      </section>

      <section class="panel-section">
        <div class="view-panel-title panel-collapse-title" @click="shortcutExpanded = !shortcutExpanded">
          <div style="display: flex; align-items: center; gap: 6px;">
            <el-icon class="collapse-arrow" :class="{ 'collapse-arrow--open': shortcutExpanded }"><ArrowRight /></el-icon>
            <span>⌨️ 操作快捷键</span>
          </div>
        </div>
        <template v-if="shortcutExpanded">
        <div class="panel-section-subtitle">标注页面支持的所有操作及对应快捷键、鼠标操作一览。</div>
        <div class="settings-list">
          <table class="shortcut-table">
            <thead>
              <tr>
                <th style="width: 200px;">操作名称</th>
                <th>操作说明</th>
                <th style="width: 260px;">快捷键</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>保存标注</td>
                <td>保存当前标注项的数据；相册模式下保存类别列表</td>
                <td><kbd>Ctrl</kbd> + <kbd>S</kbd></td>
              </tr>
              <tr>
                <td>复制</td>
                <td>复制选中的标注区域；鼠标位于问答/JEV 面板时复制面板内容</td>
                <td><kbd>Ctrl</kbd> + <kbd>C</kbd></td>
              </tr>
              <tr>
                <td>粘贴</td>
                <td>粘贴标注区域；鼠标位于问答/JEV 面板时粘贴面板内容</td>
                <td><kbd>Ctrl</kbd> + <kbd>V</kbd></td>
              </tr>
              <tr>
                <td>撤销</td>
                <td>撤销上一步标注操作；绘制或 AI 选点过程中撤回上一个点</td>
                <td><kbd>Ctrl</kbd> + <kbd>Z</kbd></td>
              </tr>
              <tr>
                <td>重做</td>
                <td>恢复被撤销的操作</td>
                <td><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Z</kbd></td>
              </tr>
              <tr>
                <td>删除标注</td>
                <td>删除选中的标注；未选中时清空当前图片/当前视频帧的标注（图片会同时清空整图问答/JEV，需二次确认）</td>
                <td><kbd>Delete</kbd></td>
              </tr>
              <tr>
                <td>取消当前绘制</td>
                <td>取消正在进行的绘制或 AI 预测</td>
                <td><kbd>Esc</kbd></td>
              </tr>
              <tr>
                <td>删除当前标注项</td>
                <td>删除当前图片标注项；相册模式下删除选中的图片</td>
                <td><kbd>Ctrl</kbd> + <kbd>Delete</kbd></td>
              </tr>
              <tr>
                <td>完成 / 确认</td>
                <td>完成绘制、确认 AI 预测；图片分类任务中完成分类并保存；无待处理内容时切换编辑/绘图模式</td>
                <td><kbd>F</kbd></td>
              </tr>
              <tr>
                <td>选中上一条标注</td>
                <td>在标注列表中向上选中一条；相册模式需先点击列表项使其获得焦点</td>
                <td><kbd>↑</kbd></td>
              </tr>
              <tr>
                <td>选中下一条标注</td>
                <td>在标注列表中向下选中一条；相册模式需先点击列表项使其获得焦点</td>
                <td><kbd>↓</kbd></td>
              </tr>
              <tr>
                <td>上一张 / 上一帧</td>
                <td>切换到上一张图片或上一帧；视频分段任务选中分段/分割线时向左微调</td>
                <td><kbd>A</kbd></td>
              </tr>
              <tr>
                <td>下一张 / 下一帧</td>
                <td>切换到下一张图片或下一帧；视频分段任务选中分段/分割线时向右微调</td>
                <td><kbd>D</kbd></td>
              </tr>
              <tr>
                <td>快速分类</td>
                <td>对当前图片进行快速分类标注；相册模式下返回单图分类</td>
                <td><kbd>Q</kbd></td>
              </tr>
              <tr>
                <td>编辑当前标注</td>
                <td>图片分类任务中编辑当前标签；相册模式下编辑选中图片的标签</td>
                <td><kbd>E</kbd></td>
              </tr>
              <tr>
                <td>切换交互模式</td>
                <td>松开 Alt 在编辑/绘图模式间切换；无待处理内容时也可按 F 切换</td>
                <td><kbd>Alt</kbd></td>
              </tr>
              <tr>
                <td>选择标注</td>
                <td>左键点击画布中的标注或标注列表项进行选中；点击空白处取消选中</td>
                <td><kbd>左键点击</kbd></td>
              </tr>
              <tr>
                <td>多选标注</td>
                <td>在画布或标注列表中多选标注</td>
                <td><kbd>Ctrl</kbd>/<kbd>⌘</kbd> + <kbd>左键点击</kbd></td>
              </tr>
              <tr>
                <td>拖拽顶点</td>
                <td>编辑模式下拖拽标注顶点，调整矩形/多边形/多线段形状</td>
                <td><kbd>左键拖拽顶点</kbd></td>
              </tr>
              <tr>
                <td>移动标注</td>
                <td>拖拽已选中的标注；多选时一起移动</td>
                <td><kbd>Ctrl</kbd>/<kbd>⌘</kbd> + <kbd>左键拖拽标注</kbd></td>
              </tr>
              <tr>
                <td>删除顶点</td>
                <td>鼠标悬停在标注顶点上时删除该顶点</td>
                <td><kbd>Backspace</kbd></td>
              </tr>
              <tr>
                <td>撤回绘制点</td>
                <td>绘制、多边形分割或 AI 选点过程中撤回上一个点</td>
                <td><kbd>W</kbd> / <kbd>Backspace</kbd></td>
              </tr>
              <tr>
                <td>分割多边形</td>
                <td>按住 Shift 点击多边形顶点作为起点，左键可添加分割路径点，点击另一顶点完成分割；右键撤销上一个点，无点时退出分割</td>
                <td><kbd>Shift</kbd> + <kbd>左键点击顶点</kbd></td>
              </tr>
              <tr>
                <td>边上插入顶点</td>
                <td>按住 Shift 点击多边形/多线段的边，在点击位置插入顶点并可直接拖拽调整</td>
                <td><kbd>Shift</kbd> + <kbd>左键点击边</kbd></td>
              </tr>
              <tr>
                <td>编辑标注类别</td>
                <td>双击画布中的标注或标注列表项，打开类别编辑弹窗</td>
                <td><kbd>双击标注</kbd></td>
              </tr>
              <tr>
                <td>标注右键菜单</td>
                <td>右键点击标注，打开编辑/跟踪/复制/粘贴/显隐/删除菜单</td>
                <td><kbd>右键点击标注</kbd></td>
              </tr>
              <tr>
                <td>空白处右键菜单</td>
                <td>右键点击画布空白处，打开空白区域操作菜单</td>
                <td><kbd>右键点击空白</kbd></td>
              </tr>
              <tr>
                <td>绘制矩形</td>
                <td>绘图模式下左键点击起点，再点击终点完成矩形</td>
                <td><kbd>左键点击 ×2</kbd></td>
              </tr>
              <tr>
                <td>绘制多边形 / 多线段</td>
                <td>逐点左键点击添加顶点，右键完成绘制（多边形至少 3 点，多线段至少 2 点）</td>
                <td><kbd>左键逐点点击</kbd> / <kbd>右键完成</kbd></td>
              </tr>
              <tr>
                <td>缩放画布</td>
                <td>以鼠标位置为中心缩放画布</td>
                <td><kbd>鼠标滚轮</kbd></td>
              </tr>
              <tr>
                <td>平移画布</td>
                <td>按住 Alt 左键拖拽，或按住鼠标中键拖拽</td>
                <td><kbd>Alt</kbd> + <kbd>左键拖拽</kbd> / <kbd>中键拖拽</kbd></td>
              </tr>
              <tr>
                <td>适应窗口</td>
                <td>将画布缩放并居中，适配当前视口</td>
                <td><kbd>鼠标中键双击</kbd></td>
              </tr>
              <tr>
                <td>AI 正/负样本点</td>
                <td>AI 模式下左键添加正样本点，右键添加负样本点</td>
                <td><kbd>左键</kbd> / <kbd>右键点击</kbd></td>
              </tr>
              <tr>
                <td>相册模式导航</td>
                <td>方向键切换选中图片，Shift + 方向键扩展多选；A/D 切换上一页/下一页</td>
                <td><kbd>←</kbd> <kbd>→</kbd> <kbd>↑</kbd> <kbd>↓</kbd> / <kbd>A</kbd> <kbd>D</kbd></td>
              </tr>
              <tr>
                <td>相册模式操作</td>
                <td>F 完成、E 编辑、Delete 清空标签、Ctrl+Delete 删除选中图片、Q 或 Esc 返回单图</td>
                <td><kbd>F</kbd> / <kbd>E</kbd> / <kbd>Delete</kbd> / <kbd>Ctrl</kbd>+<kbd>Delete</kbd> / <kbd>Q</kbd> / <kbd>Esc</kbd></td>
              </tr>
              <tr>
                <td>视频播放 / 暂停</td>
                <td>播放或暂停当前视频</td>
                <td><kbd>Space</kbd></td>
              </tr>
              <tr>
                <td>视频上一帧 / 下一帧</td>
                <td>视频模式下逐帧后退 / 前进</td>
                <td><kbd>←</kbd> / <kbd>→</kbd></td>
              </tr>
              <tr>
                <td>视频分割边界</td>
                <td>视频分割任务中标记当前时间点为左边界 / 右边界</td>
                <td><kbd>[</kbd> / <kbd>]</kbd></td>
              </tr>
              <tr>
                <td>对话框确认</td>
                <td>各类弹窗对话框中确认操作</td>
                <td><kbd>Enter</kbd></td>
              </tr>
              <tr>
                <td>对话框关闭</td>
                <td>各类弹窗对话框中关闭 / 取消</td>
                <td><kbd>Delete</kbd></td>
              </tr>
              <tr>
                <td>刷新页面</td>
                <td>有未保存标注时弹出「保存并刷新 / 直接刷新 / 取消」</td>
                <td><kbd>Ctrl</kbd> + <kbd>R</kbd> / <kbd>F5</kbd></td>
              </tr>
            </tbody>
          </table>
        </div>
        </template>
      </section>
    </div>

    <el-dialog
        v-model="categoryEditDialogVisible"
        :title="editingCat.id ? '编辑类别' : '添加类别'"
        width="400px"
        :close-on-click-modal="false"
    >
      <div class="category-dialog-content">
        <el-form label-width="40px">
          <el-form-item label="名称">
            <el-input v-model="editingCat.name" placeholder="请输入类别名称"/>
          </el-form-item>
          <el-form-item label="颜色">
            <div class="color-palette">
              <div
                  v-for="color in colorPool"
                  :key="color"
                  class="color-palette-item"
                  :style="{ backgroundColor: color }"
                  :class="{ 'is-selected': editingCat.color === color }"
                  @click="editingCat.color = color"
              />
            </div>
            <el-color-picker v-model="editingCat.color" show-alpha/>
          </el-form-item>
          <el-form-item label="线条">
            <el-slider v-model="editingCat.lineWidth" :min="1" :max="10" :step="1" show-stops/>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="categoryEditDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEditCategory">确定</el-button>
      </template>
    </el-dialog>

    <footer class="view-footer">
      <div class="view-footer-actions">
        <el-button class="control-button footer-action" size="large" @click="restoreDefaults">
          <el-icon>
            <RefreshLeft/>
          </el-icon>
          恢复默认配置
        </el-button>
      </div>
    </footer>
  </div>
</template>

<script setup>
import {ref, computed, onMounted, onUnmounted, watch} from 'vue'
import {useRouter} from 'vue-router'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  ArrowLeft,
  Plus,
  Delete,
  Edit,
  Check,
  Close,
  RefreshLeft, Setting,
  CopyDocument,
  Download,
  Loading,
  Connection,
  ArrowRight,
  Upload,
} from '@element-plus/icons-vue'
import {getAnnotationSettings, saveAnnotationSettings, getAnnotationDefaults} from '../api/annotation.js'
import {getSamModels, initSamModel, getSamStatus} from '../api/sam.js'
import {getVqaModelConfig, saveVqaModelConfig, testVqaModel} from '../api/ai.js'
import { colorPool } from '../utils/constants.js'
import { useUserStore } from '../stores/user.js'
import JEVPanel from '../components/JEVPanel.vue'

const router = useRouter()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.userInfo?.role === 'admin')

const defaults = ref(null)

async function fetchDefaults() {
  try {
    const res = await getAnnotationDefaults()
    defaults.value = res.data || {}
  } catch {
    defaults.value = {}
    ElMessage.error('加载默认配置失败')
  }
}

const systemPrompts = ref([])
const faqs = ref([])
const categoryTemplates = ref([])
const jevTemplates = ref([])
const jevTemplateFileInput = ref(null)
const videoStep = ref(5)
const playbackSpeed = ref(1)
const videoFps = ref(2)
const saving = ref(false)
const dragState = ref({
  type: '',
  index: -1,
  overIndex: -1,
  position: ''
})

const categoryEditDialogVisible = ref(false)
const editingTemplateIndex = ref(-1)
const editingCat = ref({id: '', name: '', color: '', lineWidth: 2})

// 折叠状态
const categoryExpanded = ref(false)
const promptExpanded = ref(false)
const faqExpanded = ref(false)
const jevTemplateExpanded = ref(false)
const vqaExpanded = ref(false)
const samExpanded = ref(false)
const videoExpanded = ref(false)
const shortcutExpanded = ref(true)

const samModels = ref([])
const samSelectedModel = ref('')
const samLoadedModel = ref('')
const samLoading = ref(false)
const samEpsilon = ref(0.001)

const vqaModelName = ref('qwen3-vl-plus')
const vqaApiUrl = ref('')
const vqaApiKey = ref('')
const vqaPresetModels = ref([])
const vqaSaving = ref(false)
const vqaTesting = ref(false)
const vqaTestResult = ref(null)

const templateDragState = ref({
  index: -1,
  overIndex: -1,
  position: ''
})

function generateId(prefix) {
  return prefix + '_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
}

function getAutoColor(usedColors) {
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

function goBack() {
  router.back()
}

function normalizeTextItems(items, fallback) {
  const source = Array.isArray(items) ? items : fallback
  const normalized = source
      .map(v => String(v || '').trim())
      .filter((v, index, arr) => v && arr.indexOf(v) === index)

  return normalized.length ? normalized : fallback
}

function createEditableItems(items, fallback) {
  return normalizeTextItems(items, fallback).map(v => ({
    value: v,
    editing: false,
    tempValue: v
  }))
}

function moveItem(listRef, fromIndex, toIndex) {
  if (fromIndex === toIndex || fromIndex < 0 || toIndex < 0) {
    return
  }

  const newList = [...listRef.value]
  const [movedItem] = newList.splice(fromIndex, 1)
  newList.splice(toIndex, 0, movedItem)
  listRef.value = newList
}

function handleDragStart(type, index) {
  dragState.value = {type, index, overIndex: -1, position: ''}
}

function handleDragOver(event, type, index) {
  if (dragState.value.type !== type) {
    return
  }

  const rect = event.currentTarget.getBoundingClientRect()
  const offsetY = event.clientY - rect.top
  const position = offsetY < rect.height / 2 ? 'before' : 'after'

  dragState.value = {
    ...dragState.value,
    overIndex: index,
    position
  }
}

function getDragCardClass(type, index) {
  return {
    'is-dragging': dragState.value.type === type && dragState.value.index === index,
    'is-drop-before':
        dragState.value.type === type &&
        dragState.value.overIndex === index &&
        dragState.value.index !== index &&
        dragState.value.position === 'before',
    'is-drop-after':
        dragState.value.type === type &&
        dragState.value.overIndex === index &&
        dragState.value.index !== index &&
        dragState.value.position === 'after'
  }
}

function handleDrop(type, index) {
  if (dragState.value.type !== type) {
    dragState.value = {type: '', index: -1, overIndex: -1, position: ''}
    return
  }

  const {index: fromIndex, position} = dragState.value
  let targetIndex = index

  if (position === 'after') {
    targetIndex = fromIndex < index ? index : index + 1
  } else if (fromIndex < index) {
    targetIndex = index - 1
  }

  if (type === 'prompt') {
    moveItem(systemPrompts, fromIndex, targetIndex)
  } else if (type === 'faq') {
    moveItem(faqs, fromIndex, targetIndex)
  }

  dragState.value = {type: '', index: -1, overIndex: -1, position: ''}
  autoSaveSettings()
}

function handleDragEnd() {
  dragState.value = {type: '', index: -1, overIndex: -1, position: ''}
}

function handleTemplateDragStart(index) {
  templateDragState.value = {index, overIndex: -1, position: ''}
}

function handleTemplateDragOver(event, index) {
  const rect = event.currentTarget.getBoundingClientRect()
  const offsetY = event.clientY - rect.top
  const position = offsetY < rect.height / 2 ? 'before' : 'after'
  templateDragState.value = {
    ...templateDragState.value,
    overIndex: index,
    position
  }
}

function getTemplateCardClass(index) {
  return {
    'is-dragging': templateDragState.value.index === index,
    'is-drop-before':
        templateDragState.value.overIndex === index &&
        templateDragState.value.index !== index &&
        templateDragState.value.position === 'before',
    'is-drop-after':
        templateDragState.value.overIndex === index &&
        templateDragState.value.index !== index &&
        templateDragState.value.position === 'after'
  }
}

function handleTemplateDrop(index) {
  const {index: fromIndex, position} = templateDragState.value
  let targetIndex = index
  if (position === 'after') {
    targetIndex = fromIndex < index ? index : index + 1
  } else if (fromIndex < index) {
    targetIndex = index - 1
  }
  moveItem(categoryTemplates, fromIndex, targetIndex)
  templateDragState.value = {index: -1, overIndex: -1, position: ''}
  autoSaveSettings()
}

function handleTemplateDragEnd() {
  templateDragState.value = {index: -1, overIndex: -1, position: ''}
}

function addTemplate() {
  categoryTemplates.value.push({
    id: generateId('tpl'),
    name: '新模板',
    categories: [],
    editingName: false,
    tempName: '',
    collapsed: true
  })
  autoSaveSettings()
}

function copyTemplate(index) {
  const tpl = categoryTemplates.value[index]
  const newTpl = {
    id: generateId('tpl'),
    name: tpl.name + ' (副本)',
    categories: tpl.categories.map(cat => ({
      ...cat,
      id: generateId('cat')
    })),
    editingName: false,
    tempName: '',
    collapsed: true
  }
  categoryTemplates.value.push(newTpl)
  autoSaveSettings()
  ElMessage.success('模板已复制')
}

function toggleTemplateCollapse(index) {
  categoryTemplates.value[index].collapsed = !categoryTemplates.value[index].collapsed
}

function editTemplateName(index) {
  const tpl = categoryTemplates.value[index]
  tpl.tempName = tpl.name
  tpl.editingName = true
}

function saveTemplateName(index) {
  const tpl = categoryTemplates.value[index]
  const val = tpl.tempName?.trim()
  if (!val) {
    ElMessage.warning('模板名称不能为空')
    return
  }
  tpl.name = val
  tpl.editingName = false
  autoSaveSettings()
}

function cancelTemplateName(index) {
  const tpl = categoryTemplates.value[index]
  tpl.editingName = false
}

// ---------- JEV 任务模板 ----------

function normalizeJevData(jev) {
  const source = jev && typeof jev === 'object' && !Array.isArray(jev) ? jev : {}
  let state = source.state && typeof source.state === 'object' && !Array.isArray(source.state)
    ? source.state
    : {}
  if (Object.keys(state).length === 0) {
    state = {task: ''}
  }
  const question = Array.isArray(source.question) ? JSON.parse(JSON.stringify(source.question)) : []
  return {state, question}
}

function normalizeJevTemplates(templates) {
  if (!Array.isArray(templates)) return []
  return templates.map(tpl => ({
    id: tpl?.id || generateId('jevtpl'),
    name: tpl?.name || '未命名模板',
    jev: normalizeJevData(tpl?.jev),
    editingName: false,
    tempName: '',
    collapsed: true
  }))
}

function addJevTemplate() {
  jevTemplates.value.push({
    id: generateId('jevtpl'),
    name: `JEV模板${jevTemplates.value.length + 1}`,
    jev: {state: {task: ''}, question: []},
    editingName: false,
    tempName: '',
    collapsed: false
  })
  autoSaveSettings()
}

function triggerJevTemplateImport() {
  jevTemplateFileInput.value?.click()
}

async function handleJevTemplateFileChange(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return

  let parsed
  try {
    parsed = JSON.parse(await file.text())
  } catch {
    ElMessage.error('JSON 文件解析失败，请检查文件格式')
    return
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    ElMessage.error('JSON 格式不正确，需为包含 state 与 question 的对象')
    return
  }
  if (!parsed.state && !Array.isArray(parsed.question)) {
    ElMessage.error('JSON 格式不正确，需包含 state 与 question 字段')
    return
  }

  jevTemplates.value.push({
    id: generateId('jevtpl'),
    name: file.name.replace(/\.json$/i, '') || `JEV模板${jevTemplates.value.length + 1}`,
    jev: normalizeJevData(parsed),
    editingName: false,
    tempName: '',
    collapsed: false
  })
  await autoSaveSettings(true)
  ElMessage.success('模板导入成功')
}

function exportJevTemplate(index) {
  const tpl = jevTemplates.value[index]
  if (!tpl) return
  const data = JSON.parse(JSON.stringify(tpl.jev))
  const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'})
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  const safeName = (tpl.name || 'JEV模板').replace(/[\\/:*?"<>|]/g, '_')
  a.href = url
  a.download = `${safeName}.json`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
  ElMessage.success('模板已导出')
}

function copyJevTemplate(index) {
  const tpl = jevTemplates.value[index]
  jevTemplates.value.push({
    id: generateId('jevtpl'),
    name: tpl.name + ' (副本)',
    jev: JSON.parse(JSON.stringify(tpl.jev)),
    editingName: false,
    tempName: '',
    collapsed: true
  })
  autoSaveSettings()
  ElMessage.success('模板已复制')
}

function toggleJevTemplateCollapse(index) {
  const tpl = jevTemplates.value[index]
  tpl.collapsed = !tpl.collapsed
}

function editJevTemplateName(index) {
  const tpl = jevTemplates.value[index]
  tpl.tempName = tpl.name
  tpl.editingName = true
}

function saveJevTemplateName(index) {
  const tpl = jevTemplates.value[index]
  const val = tpl.tempName?.trim()
  if (!val) {
    ElMessage.warning('模板名称不能为空')
    return
  }
  tpl.name = val
  tpl.editingName = false
  autoSaveSettings()
}

function cancelJevTemplateName(index) {
  jevTemplates.value[index].editingName = false
}

async function removeJevTemplate(index) {
  try {
    await ElMessageBox.confirm('确定删除该 JEV 模板？', '提示', {type: 'warning'})
    jevTemplates.value.splice(index, 1)
    await autoSaveSettings()
  } catch {}
}

function updateJevTemplate(index, jev) {
  const tpl = jevTemplates.value[index]
  if (!tpl) return
  tpl.jev = jev
  debounceJevTemplateSave()
}

let jevTemplateSaveTimer = null
function debounceJevTemplateSave() {
  if (!videoSettingsLoaded) return
  if (jevTemplateSaveTimer) clearTimeout(jevTemplateSaveTimer)
  jevTemplateSaveTimer = setTimeout(() => {
    autoSaveSettings(true)
  }, 600)
}

async function removeTemplate(index) {
  try {
    await ElMessageBox.confirm('确定删除该模板？', '提示', {type: 'warning'})
    categoryTemplates.value.splice(index, 1)
    await autoSaveSettings()
  } catch {}
}

function addCategoryToTemplate(index) {
  const tpl = categoryTemplates.value[index]
  editingTemplateIndex.value = index
  const usedColors = tpl.categories.map(c => c.color)
  editingCat.value = {
    id: '',
    name: '',
    color: getAutoColor(usedColors),
    lineWidth: 2
  }
  categoryEditDialogVisible.value = true
}

function openEditCategoryInTemplate(tplIdx, cat) {
  editingTemplateIndex.value = tplIdx
  editingCat.value = {
    id: cat.id,
    name: cat.name,
    color: cat.color,
    lineWidth: cat.lineWidth
  }
  categoryEditDialogVisible.value = true
}

function confirmEditCategory() {
  if (!editingCat.value.name || !editingCat.value.name.trim()) {
    ElMessage.warning('类别名称不能为空')
    return
  }

  const tpl = categoryTemplates.value[editingTemplateIndex.value]
  if (!tpl) return

  const newName = editingCat.value.name.trim()

  const existingCat = tpl.categories.find(c => c.name === newName && c.id !== editingCat.value.id)
  if (existingCat) {
    ElMessage.warning('该类别名称在本模板中已存在')
    return
  }

  if (editingCat.value.id) {
    const cat = tpl.categories.find(c => c.id === editingCat.value.id)
    if (cat) {
      cat.name = newName
      cat.color = editingCat.value.color
      cat.lineWidth = editingCat.value.lineWidth
      ElMessage.success('类别更新成功')
    }
  } else {
    tpl.categories.push({
      id: generateId('cat'),
      name: newName,
      color: editingCat.value.color,
      lineWidth: editingCat.value.lineWidth
    })
    ElMessage.success('类别添加成功')
  }

  categoryEditDialogVisible.value = false
  editingTemplateIndex.value = -1
  autoSaveSettings()
}

async function removeCategoryFromTemplate(tplIdx, cat) {
  try {
    await ElMessageBox.confirm(`确定删除类别「${cat.name}」？`, '提示', {type: 'warning'})
    const tpl = categoryTemplates.value[tplIdx]
    const idx = tpl.categories.findIndex(c => c.id === cat.id)
    if (idx >= 0) {
      tpl.categories.splice(idx, 1)
    }
    await autoSaveSettings()
    ElMessage.success('类别已删除')
  } catch {}
}

function addPrompt() {
  systemPrompts.value.push({value: '', editing: true, tempValue: ''})
}

function editPrompt(index) {
  const row = systemPrompts.value[index]
  row.tempValue = row.value
  row.editing = true
}

async function savePrompt(index) {
  const row = systemPrompts.value[index]
  const val = row.tempValue?.trim()
  if (!val) {
    ElMessage.warning('内容不能为空')
    return
  }
  row.value = val
  row.editing = false
  await autoSaveSettings()
}

function cancelPrompt(index) {
  const row = systemPrompts.value[index]
  if (!row.value) {
    systemPrompts.value.splice(index, 1)
  } else {
    row.editing = false
    row.tempValue = row.value
  }
}

async function removePrompt(index) {
  try {
    await ElMessageBox.confirm('确定删除该提示词？', '提示', {type: 'warning'})
  } catch {
    return
  }
  systemPrompts.value.splice(index, 1)
  await autoSaveSettings()
}

function addFaq() {
  faqs.value.push({value: '', editing: true, tempValue: ''})
}

function editFaq(index) {
  const row = faqs.value[index]
  row.tempValue = row.value
  row.editing = true
}

async function saveFaq(index) {
  const row = faqs.value[index]
  const val = row.tempValue?.trim()
  if (!val) {
    ElMessage.warning('内容不能为空')
    return
  }
  row.value = val
  row.editing = false
  await autoSaveSettings()
}

function cancelFaq(index) {
  const row = faqs.value[index]
  if (!row.value) {
    faqs.value.splice(index, 1)
  } else {
    row.editing = false
    row.tempValue = row.value
  }
}

async function removeFaq(index) {
  try {
    await ElMessageBox.confirm('确定删除该问题？', '提示', {type: 'warning'})
  } catch {
    return
  }
  faqs.value.splice(index, 1)
  await autoSaveSettings()
}

async function loadSettings() {
  try {
    const res = await getAnnotationSettings()
    const data = res.data || {}
    const d = defaults.value || {}
    systemPrompts.value = createEditableItems(data.system_prompts, d.system_prompts || [])
    faqs.value = createEditableItems(data.faqs, d.faqs || [])
    videoStep.value = data.video_step || 5
    playbackSpeed.value = data.playback_speed || 1
    videoFps.value = data.video_fps || 2
    samEpsilon.value = data.sam_epsilon !== undefined ? data.sam_epsilon : 0.001
    categoryTemplates.value = normalizeCategoryTemplates(data.category_templates, d.category_templates || [])
    jevTemplates.value = normalizeJevTemplates(data.jev_templates)
    videoSettingsLoaded = true
  } catch {
    videoSettingsLoaded = true
    ElMessage.error('加载设置失败')
  }
}

function normalizeCategoryTemplates(templates, fallback) {
  if (!Array.isArray(templates) || templates.length === 0) {
    return JSON.parse(JSON.stringify(fallback))
  }
  return templates.map(tpl => ({
    id: tpl.id || generateId('tpl'),
    name: tpl.name || '未命名模板',
    categories: Array.isArray(tpl.categories) ? tpl.categories.map(cat => ({
      id: cat.id || generateId('cat'),
      name: cat.name || '',
      color: cat.color || '#4ecdc4',
      lineWidth: cat.lineWidth || 2
    })) : [],
    editingName: false,
    tempName: '',
    collapsed: true
  }))
}

async function autoSaveSettings(silent = false) {
  try {
    const cleanTemplates = categoryTemplates.value.map(tpl => ({
      id: tpl.id,
      name: tpl.name,
      categories: tpl.categories.map(cat => ({
        id: cat.id,
        name: cat.name,
        color: cat.color,
        lineWidth: cat.lineWidth
      }))
    }))
    const d = defaults.value || {}
    const cleanJevTemplates = jevTemplates.value.map(tpl => ({
      id: tpl.id,
      name: tpl.name,
      jev: tpl.jev
    }))
    await saveAnnotationSettings({
      system_prompts: normalizeTextItems(systemPrompts.value.map(r => r.value), d.system_prompts || []),
      faqs: normalizeTextItems(faqs.value.map(r => r.value), d.faqs || []),
      video_step: videoStep.value,
      playback_speed: playbackSpeed.value,
      video_fps: videoFps.value,
      sam_epsilon: samEpsilon.value,
      category_templates: cleanTemplates,
      jev_templates: cleanJevTemplates
    })
    if (!silent) ElMessage.success('设置已自动保存')
  } catch {
    ElMessage.error('自动保存失败')
  }
}

async function restoreDefaults() {
  try {
    await ElMessageBox.confirm(
        '恢复默认配置将清空当前所有自定义设置，确定要继续吗？',
        '确认恢复默认配置',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        }
    )
    const d = defaults.value || {}
    systemPrompts.value = createEditableItems(d.system_prompts || [], d.system_prompts || [])
    faqs.value = createEditableItems(d.faqs || [], d.faqs || [])
    categoryTemplates.value = JSON.parse(JSON.stringify((d.category_templates || []).map(tpl => ({
      ...tpl,
      editingName: false,
      tempName: '',
      collapsed: true
    }))))
    jevTemplates.value = normalizeJevTemplates(d.jev_templates)
    videoStep.value = 5
    playbackSpeed.value = 1
    videoFps.value = 2
    samEpsilon.value = 0.001
    await autoSaveSettings()
    ElMessage.success('已恢复默认配置')
  } catch {
  }
}

async function restoreCategoryTemplates() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将清空当前所有类别模板，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    const d = defaults.value || {}
    categoryTemplates.value = JSON.parse(JSON.stringify((d.category_templates || []).map(tpl => ({
      ...tpl,
      editingName: false,
      tempName: '',
      collapsed: true
    }))))
    await autoSaveSettings()
    ElMessage.success('类别模板已恢复默认')
  } catch {}
}

async function restoreSystemPrompts() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将清空当前所有系统提示词，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    const d = defaults.value || {}
    systemPrompts.value = createEditableItems(d.system_prompts || [], d.system_prompts || [])
    await autoSaveSettings()
    ElMessage.success('系统提示词已恢复默认')
  } catch {}
}

async function restoreFaqs() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将清空当前所有常见问题，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    const d = defaults.value || {}
    faqs.value = createEditableItems(d.faqs || [], d.faqs || [])
    await autoSaveSettings()
    ElMessage.success('常见问题已恢复默认')
  } catch {}
}

async function restoreSamModels() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将重新扫描模型文件，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    samSelectedModel.value = ''
    samLoadedModel.value = ''
    await loadSamModels()
    ElMessage.success('AI模型列表已刷新')
  } catch {}
}

async function restoreVideoSettings() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将视频步长设为5帧、播放速度设为1x、问答帧率设为2FPS，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    videoStep.value = 5
    playbackSpeed.value = 1
    videoFps.value = 2
    await autoSaveSettings()
    ElMessage.success('视频参数已恢复默认')
  } catch {}
}

async function loadSamModels() {
  try {
    const res = await getSamModels()
    if (res.success && res.data) {
      samModels.value = res.data.models || []
      if (res.data.loaded) {
        samLoadedModel.value = res.data.loaded_model
        samSelectedModel.value = res.data.loaded_model
      } else if (samModels.value.length > 0) {
        samSelectedModel.value = samModels.value[0].name
      }
    }
  } catch {}
}

function formatSamModelMeta(model) {
  const capabilities = []
  if (model?.supports_image) capabilities.push('图像')
  if (model?.supports_video) capabilities.push('视频')
  const capabilityText = capabilities.length > 0 ? capabilities.join('+') : '未知能力'
  const apiMode = model?.api_mode === 'stream' ? '流式接口' : '兼容接口'
  return `${model?.provider || 'unknown'} · ${model?.type || 'unknown'} · ${capabilityText} · ${apiMode}`
}

async function initSamInSettings() {
  if (!samSelectedModel.value) return
  samLoading.value = true
  try {
    const res = await initSamModel(samSelectedModel.value)
    if (res.success) {
      samLoadedModel.value = samSelectedModel.value
      ElMessage.success('SAM模型初始化成功')
    } else {
      ElMessage.error(res.message || '模型初始化失败')
    }
  } catch (e) {
    ElMessage.error('模型初始化失败: ' + (e.message || '未知错误'))
  } finally {
    samLoading.value = false
  }
}

// ---------- VQA 模型配置 ----------

async function loadVqaConfig() {
  try {
    const res = await getVqaModelConfig()
    const data = res.data || {}
    const d = defaults.value || {}
    const fallback = d.vqa_preset_models || []
    vqaModelName.value = data.model_name || 'qwen3-vl-plus'
    vqaApiUrl.value = data.api_url || ''
    vqaApiKey.value = data.api_key || ''
    vqaPresetModels.value = data.preset_models || fallback
  } catch {
    const fallback = (defaults.value || {}).vqa_preset_models || []
    vqaPresetModels.value = fallback
    ElMessage.error('加载VQA模型配置失败')
  }
}

function onVqaModelChange(modelName) {
  const preset = vqaPresetModels.value.find(m => m.name === modelName)
  if (preset) {
    vqaApiUrl.value = preset.default_api_url
  }
}

async function saveVqaConfig() {
  if (!vqaModelName.value) {
    ElMessage.warning('请选择模型')
    return
  }
  vqaSaving.value = true
  try {
    await saveVqaModelConfig({
      model_name: vqaModelName.value,
      api_url: vqaApiUrl.value,
      api_key: vqaApiKey.value,
    })
    ElMessage.success('VQA模型配置保存成功')
  } catch (e) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    vqaSaving.value = false
  }
}

async function testVqaConnection() {
  if (!vqaApiUrl.value || !vqaApiKey.value) {
    ElMessage.warning('请先填写 API 地址和密钥')
    return
  }
  vqaTesting.value = true
  vqaTestResult.value = null
  try {
    const res = await testVqaModel({
      api_url: vqaApiUrl.value,
      api_key: vqaApiKey.value,
      model_name: vqaModelName.value,
    })
    vqaTestResult.value = {
      success: true,
      message: '连接测试成功',
      response: res.data?.response || '',
    }
  } catch (e) {
    vqaTestResult.value = {
      success: false,
      message: e.message || '连接测试失败',
    }
  } finally {
    vqaTesting.value = false
  }
}

async function restoreVqaConfig() {
  try {
    await ElMessageBox.confirm(
      '恢复默认将清空当前VQA模型配置，确定要继续吗？',
      '确认恢复默认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    vqaModelName.value = 'qwen3-vl-plus'
    vqaApiUrl.value = ''
    vqaApiKey.value = ''
    vqaTestResult.value = null
    await saveVqaConfig()
  } catch {}
}

function onKeyDown(e) {
  if (categoryEditDialogVisible.value) {
    if (e.key === 'Enter') {
      e.preventDefault()
      confirmEditCategory()
      return
    }
    if (e.key === 'Delete' && !isInputElement(e.target)) {
      e.preventDefault()
      categoryEditDialogVisible.value = false
      return
    }
  }
}

function isInputElement(target) {
  if (!target) return false
  const tagName = target.tagName
  const editable = target.isContentEditable
  const inputTypes = ['INPUT', 'TEXTAREA', 'SELECT']
  return inputTypes.includes(tagName) || editable
}

let videoSaveTimer = null
let videoSettingsLoaded = false

function debounceVideoSave() {
  if (!videoSettingsLoaded) return
  if (videoSaveTimer) clearTimeout(videoSaveTimer)
  videoSaveTimer = setTimeout(() => {
    autoSaveSettings()
  }, 500)
}

watch(videoStep, debounceVideoSave)
watch(playbackSpeed, debounceVideoSave)
watch(videoFps, debounceVideoSave)
watch(samEpsilon, debounceVideoSave)

onMounted(async () => {
  await fetchDefaults()
  loadSettings()
  loadSamModels()
  loadVqaConfig()
  window.addEventListener('keydown', onKeyDown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
  if (videoSaveTimer) clearTimeout(videoSaveTimer)
  if (jevTemplateSaveTimer) clearTimeout(jevTemplateSaveTimer)
})
</script>

<style scoped>
/* 整体布局 - 参考 Annotation.vue */

:deep(.el-button:focus-visible),
:deep(.el-button:focus),
:deep(button:focus-visible),
button:focus-visible {
  outline: none;
  box-shadow: none;
}

.settings-view {
  --panel-bg: rgba(255, 255, 255, 0.96);
  --panel-border: #dddddd;
  --panel-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
  --text-color: #111111;
  --green1: #4bb26b;
  --green2: #4bb240;
  --white: #f7fbf8;
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  padding: 0px;
  gap: 2px;
  box-sizing: border-box;
  background: var(--page-bg);
  color: var(--text-color);
}

.settings-view-header,
.view-footer,
.panel-section {
  background: var(--panel-bg);
  border: 1px solid var(--panel-border);
  border-radius: 5px;
  box-shadow: var(--panel-shadow);
}

/* 顶部导航栏 */
.settings-view-header {
  display: flex;
  align-items: center;
  padding: 0px;
}

.settings-view-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px;
  background: #4bb26b;
  border-radius: 5px;
  color: #ffffff;
}

.header-left,
.header-right {
  display: flex;
  align-items: center;
  flex: 1;
}

.header-right {
  justify-content: flex-end;
}

.view-header-center {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
}

/* 主体内容 */
.settings-view-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 0;
}

.panel-section {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.view-panel-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.panel-collapse-title {
  cursor: pointer;
  user-select: none;
}

.collapse-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: #999;
  transition: transform 0.25s ease;
}

.collapse-arrow--open {
  transform: rotate(90deg);
}

.restore-section-btn {
  font-size: 12px;
  height: 26px;
  padding: 2px 8px;
  margin: 0;
  border: 0px;
  background: transparent;
  color: #666666;
}

.restore-section-btn:hover {
  background: #4bb26b;
  color: white;
}


.panel-section-subtitle {
  font-size: 13px;
  color: #666;
  margin-bottom: 4px;
}

.goback-button {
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

/* 状态标签 */
.status-chip {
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
  font-weight: 700;
  line-height: 1;
  color: whitesmoke;
}


/* 通用按钮样式 - 参考 Annotation.vue */
.control-button {
  margin: 0;
  color: var(--text-color);
  font-weight: 400;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px 8px;
  border-radius: 5px;
  border: 0px solid var(--panel-border);
  background: #f9fcfa;
  height: 30px;
}

.control-button:hover {
  background: #4bb26b;
  color: #ffffff;
  border-color: #4bb26b;
}

.control-button.is-danger {
  border-color: #fdecec;
  background: #fdecec;
  color: #b63e3e;
}

.control-button.is-danger:hover {
  border-color: #b63e3e;
  background: #b63e3e;
  color: #fdecec;
}

.control-button :deep(.el-icon) {
  margin-right: 4px;
}


/* 提示条 */
.settings-alert {
  margin-bottom: 2px;
}

.settings-alert :deep(.el-alert) {
  border-radius: 5px;
}

/* 列表样式 - 参考 Annotation.vue 的 label-list */
.settings-list {
  flex: 1;
  overflow: auto;
  display: flex;
  flex-direction: column;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  padding: 5px;
  gap: 4px;
  min-height: 100px;
}

.settings-list-item {
  display: flex;
  flex-direction: column;
  padding: 8px;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  transition: all 0.2s ease;
  gap: 8px;
}

.settings-list-item:hover {
  background: #f0f9f0;
  border-color: #4bb26b;
}

.settings-list-item.is-dragging {
  opacity: 0.65;
  border-color: #4bb26b;
  background: #f0f9f0;
}

.settings-list-item.is-drop-before {
  border-top: 3px solid #4bb26b;
}

.settings-list-item.is-drop-after {
  border-bottom: 3px solid #4bb26b;
}

.settings-list-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.settings-list-item-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.settings-list-item-index {
  display: inline-grid;
  place-items: center;
  height: 24px;
  padding: 0 8px;
  border-radius: 999px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  color: #4bb26b;
  font-size: 12px;
  font-weight: 600;
}

.settings-list-item-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.settings-list-item-content {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.7;
  color: #374151;
  font-size: 14px;
  min-height: 48px;
  padding: 4px;
  background: #f9fcfa;
  border-radius: 3px;
}

/* 拖拽手柄 */
.drag-handle {
  border: 1px solid var(--panel-border);
  background: #f9fcfa;
  border-radius: 5px;
  width: 28px;
  height: 28px;
  cursor: grab;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 3px;
  padding: 0;
  transition: all 0.2s ease;
}

.drag-handle:hover {
  background: #4bb26b;
  border-color: #4bb26b;
}

.drag-handle:hover span {
  background: #ffffff;
}

.drag-handle:active {
  cursor: grabbing;
}

.drag-handle span {
  width: 12px;
  height: 2px;
  border-radius: 999px;
  background: #4bb26b;
  display: block;
}

/* 添加按钮 */
.add-button {
  width: 100%;
  justify-content: center;
  margin-top: 4px;
}

/* 输入框样式 */
.settings-input :deep(.el-textarea__inner) {
  border-radius: 5px;
}

/* 表单样式 */
.settings-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 8px;
  background: #ffffff;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
}

.settings-form-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.settings-form-label {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  color: var(--text-color);
  min-width: 60px;
  font-weight: 500;
}

.settings-form-tip {
  font-size: 13px;
  color: #666;
}

/* 底部操作栏 - 参考 Annotation.vue */
.view-footer {
  padding: 4px;
}

.view-footer-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 2px;
}

.footer-action {
  min-width: 138px;
}

/* 模板列表样式 */
.template-list {
  flex: 1;
  overflow: auto;
  display: flex;
  flex-direction: column;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  padding: 5px;
  gap: 4px;
  min-height: 100px;
}

.template-item {
  display: flex;
  flex-direction: column;
  padding: 8px;
  border-radius: 5px;
  border: 1px solid var(--panel-border);
  background: #ffffff;
  transition: all 0.2s ease;
  gap: 8px;
}

.template-item:hover {
  background: #f0f9f0;
  border-color: #4bb26b;
}

.template-item.is-dragging {
  opacity: 0.65;
  border-color: #4bb26b;
  background: #f0f9f0;
}

.template-item.is-drop-before {
  border-top: 3px solid #4bb26b;
}

.template-item.is-drop-after {
  border-bottom: 3px solid #4bb26b;
}

.template-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  cursor: pointer;
}

.template-item-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.template-item-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.template-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color);
  cursor: pointer;
  padding: 0px;
  margin: 0px;
  gap: 0px;
  border-radius: 3px;
  transition: background 0.2s ease;
}

.template-name:hover {
  background: #f0f9f0;
}

.template-category-count {
  font-size: 13px;
  color: #999;
  flex-shrink: 0;
  padding: 0px;
  margin: 0px;
  gap: 0px;
}

.template-name-input :deep(.el-input__inner) {
  border-radius: 5px;
}

.template-empty {
  font-size: 12px;
  color: #999;
  text-align: center;
  padding: 12px;
}

.template-categories-wrapper {
  display: flex;
  flex-direction: column;
}

/* JEV 模板编辑器 */
.jev-template-editor {
  border-top: 1px solid var(--panel-border);
  margin-top: 4px;
  padding-top: 4px;
  min-width: 0;
}

.jev-template-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.jev-template-actions .add-button {
  flex: 1;
  width: auto;
  margin-top: 0;
}

.jev-template-file-input {
  display: none;
}

.template-categories-list {
  display: flex;
  flex-direction: column;
  gap: 0px;
  padding: 0px;
  margin: 0px;
}

.template-category-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px;
  border-radius: 4px;
  border: 1px solid var(--panel-border);
  background: #f9fcfa;
  transition: all 0.2s ease;
}

.template-category-item:hover {
  background: #f0f9f0;
  border-color: #4bb26b;
}

.template-category-item-main {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  flex: 1;
}

.template-category-item .control-button {
  flex-shrink: 0;
  width: 26px;
  height: 26px;
  border-radius: 13px;
  padding: 0;
  margin: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.template-category-item .control-button :deep(.el-icon) {
  margin-right: 0;
}

.category-color-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
  border: 2px solid;
  flex-shrink: 0;
}

.category-chip-name {
  color: var(--text-color);
  font-weight: 500;
  font-size: 13px;
}

.category-chip-index {
  color: #999;
  font-size: 11px;
  min-width: 18px;
  text-align: right;
  flex-shrink: 0;
}

.category-chip-line {
  color: #999;
  font-size: 11px;
}

/* 类别编辑弹窗样式（与标注页面保持一致） */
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

/* SAM模型设置 */
.sam-status-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 20px;
  justify-content: center;
  color: #888;
}

.sam-status-empty {
  padding: 20px;
  text-align: center;
  color: #999;
}

.sam-model-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.sam-model-item {
  padding: 10px 14px;
  border: 1px solid var(--panel-border);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.sam-model-item:hover {
  border-color: #4bb26b;
  background: #f5faf7;
}

.sam-model-item.is-selected {
  border-color: #4bb26b;
  background: rgba(75, 178, 107, 0.1);
}

.sam-model-item.is-loaded {
  border-color: #00aa55;
  background: rgba(0, 200, 100, 0.06);
}

.sam-model-item.is-readonly {
  cursor: default;
  opacity: 0.7;
}

.sam-model-item.is-readonly:hover {
  border-color: var(--panel-border);
  background: transparent;
}

.sam-model-name {
  font-weight: 600;
  font-size: 14px;
  color: #333;
}

.sam-model-provider {
  font-size: 12px;
  color: #999;
  margin-top: 4px;
}

.sam-model-desc {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #666;
  word-break: break-all;
}

.sam-loaded-tag {
  display: inline-block;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  border-radius: 4px;
  background: #00aa55;
  color: #fff;
  margin-left: 6px;
  vertical-align: middle;
}

:deep(.el-color-picker__trigger) {
  padding: 0;
  border-radius: 15px;
  border: 0px solid transparent;
}

/* VQA 模型配置 */
.vqa-config-form {
  margin-bottom: 12px;
}

.vqa-test-result {
  margin: 2px;
}

.vqa-test-response {
  margin-top: 1px;
  font-size: 13px;
  color: #606266;
  word-break: break-all;
}

.vqa-config-actions {
  display: flex;
  gap: 12px;
}

.shortcut-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.shortcut-table thead th {
  background: #f5f7fa;
  color: #303133;
  font-weight: 600;
  padding: 10px 12px;
  border-bottom: 2px solid #e4e7ed;
  text-align: left;
}

.shortcut-table tbody td {
  padding: 10px 12px;
  border-bottom: 1px solid #ebeef5;
  color: #606266;
}

.shortcut-table tbody tr:hover {
  background: #f5f7fa;
}

.shortcut-table kbd {
  display: inline-block;
  padding: 2px 8px;
  font-size: 12px;
  font-family: 'Consolas', 'Monaco', monospace;
  color: #2c3e50;
  background: #f0f0f0;
  border: 1px solid #d0d0d0;
  border-radius: 4px;
  box-shadow: 0 1px 0 #ccc;
  margin: 0 2px;
}

.shortcut-none {
  color: #c0c4cc;
}

/* 响应式 */
@media (max-width: 1180px) {
  .settings-view {
    height: auto;
    min-height: 100vh;
  }

  .settings-view-header {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
