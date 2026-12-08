# AI-Labelme 前端

AI-Labelme 智能数据标注平台的前端工程，基于 **Vue 3 + Vite + Element Plus** 构建。支持多种标注任务类型，集成 SAM
辅助标注、视频目标跟踪、VQA 视觉问答与 JEV 结构化标注。

## 技术栈

| 分类     | 技术                                 |
|----------|--------------------------------------|
| 框架     | Vue 3（`<script setup>` 组合式 API） |
| 构建工具 | Vite 5                               |
| UI 组件  | Element Plus                         |
| 状态管理 | Pinia                                |
| 路由     | Vue Router 4                         |
| HTTP     | Axios                                |
| 打包     | JSZip（导出 ZIP）                    |

## 功能概览

- **标注任务**：图片 VQA、图片目标、图片分类、视频 VQA、视频目标、视频分段、图片 JEV、视频 JEV、视频分段 JEV，共 9 种
- **标注工具**：矩形框、多边形、多线段，支持顶点拖拽、Shift 分割多边形、边上插入顶点、Backspace 删除顶点等编辑操作
- **AI 辅助**：SAM2/SAM3 左键正样本/右键负样本交互式分割，视频目标跟踪
- **视觉问答**：整图/目标 VQA，支持 AI 模型自动生成答案与视频抽帧问答
- **JEV 标注**：全局上下文 `state` + 任务列表 `question`，支持是非题/单选题/打分题与概率软标签、模板导入
- **图片分类**：单类别/多类别切换、相册快速分类模式
- **数据保护**：未保存状态追踪，刷新/关闭页面前提示保存
- **导入导出**：VQA / Labelme / JEV 格式，支持 ZIP 打包、按类分组、分割视频导出

## 目录结构

```
frontend/
├── index.html                 # 入口 HTML
├── vite.config.js             # Vite 配置（端口、/api 代理）
├── nginx.conf                 # 生产环境 Nginx 配置（独立部署）
├── nginx-docker.conf          # Docker Compose 环境 Nginx 配置
├── Dockerfile                 # 多阶段构建镜像
├── docker.sh                  # Docker 构建/启动脚本
├── run.sh                     # 本地开发启动脚本
└── src/
    ├── main.js                # 应用入口，注册 Element Plus / Pinia / Router
    ├── App.vue                # 根组件
    ├── api/                   # 接口封装
    │   ├── task.js            # 任务/子任务/视频检测
    │   ├── annotation.js      # 标注、设置、导入导出
    │   ├── sam.js             # SAM 模型与视频会话
    │   ├── ai.js              # AI 问答
    │   └── mainTask.js        # 主任务
    ├── components/            # 通用组件与标注逻辑
    │   ├── AnnotationCanvas.vue    # 画布绘制/编辑核心
    │   ├── VQAPanel.vue            # VQA 问答面板
    │   ├── JEVPanel.vue            # JEV 标注面板
    │   ├── VideoDetPlayer.vue      # 视频目标标注播放器
    │   ├── VideoSegPlayer.vue      # 视频分段标注播放器
    │   ├── ImageClassify.vue       # 相册快速分类
    │   ├── useAnnotationCore.js    # 标注核心状态与保存
    │   ├── useAnnotationKeyboard.js# 全局快捷键
    │   ├── useAnnotationRegions.js # 标注区域增删改/历史
    │   ├── useAnnotationCategories.js # 类别管理
    │   ├── useAnnotationVideo.js   # 视频帧与播放控制
    │   └── useAnnotationAI.js      # AI 辅助标注
    ├── views/                 # 页面
    │   ├── Home.vue           # 主任务列表
    │   ├── SubTask.vue        # 子任务列表、导入/导出
    │   ├── Annotation.vue     # 标注主页面
    │   ├── Settings.vue       # 标注设置（类别/模型/模板/快捷键）
    │   ├── SystemConfig.vue   # 系统配置
    │   ├── UserManagement.vue # 用户管理（管理员）
    │   ├── Login.vue          # 登录
    │   └── Register.vue       # 注册
    ├── router/index.js        # 路由与登录/管理员守卫
    ├── stores/                # Pinia 状态
    ├── utils/
    │   ├── request.js         # Axios 封装
    │   ├── taskTypes.js       # 任务类型定义与能力判断
    │   ├── videoUpload.js     # H.265 检测与转码确认
    │   └── constants.js       # 常量
    ├── styles/                # 全局样式变量
    └── assets/                # 图标等静态资源
```

## 快速开始

### 环境要求

- Node.js 18+（推荐 20）
- npm 9+

### 安装与运行

```bash
cd frontend
npm install
npm run dev
```

开发服务器默认运行在 `http://localhost:4000`，并监听 `0.0.0.0` 以便局域网访问。

前端通过 Vite 代理访问后端，默认后端地址为 `http://0.0.0.0:3000`，可在 [vite.config.js](./vite.config.js) 的
`server.proxy` 中修改：

```js
server: {
    port: 4000,
        proxy
:
    {
        '/api'
    :
        {
            target: 'http://0.0.0.0:3000',
                changeOrigin
        :
            true
        }
    }
}
```

也可使用脚本启动：

```bash
./run.sh
```

### 常用命令

| 命令              | 说明                        |
|-------------------|-----------------------------|
| `npm run dev`     | 启动开发服务器（端口 4000） |
| `npm run build`   | 构建生产包到 `dist/`        |
| `npm run preview` | 本地预览生产构建            |

## 构建与部署

### 静态部署

```bash
npm run build
```

将 `dist/` 部署到 Nginx，并反向代理 `/api` 到后端服务（参考 [nginx.conf](./nginx.conf)）。

### Docker

```bash
# 在项目根目录执行
docker build -t ai-labelme-frontend ./frontend
docker run -d --restart=always --name ai-labelme-frontend -p 4000:80 ai-labelme-frontend
```

或使用脚本：

```bash
./docker.sh
```

- `nginx.conf`：前后端分别部署时使用，`/api` 代理到固定后端地址
- `nginx-docker.conf`：docker-compose 部署时使用，`/api` 代理到 `http://backend:3000`

## 路由说明

| 路径                               | 页面                 | 权限             |
|------------------------------------|----------------------|------------------|
| `/login` / `/register`             | 登录 / 注册          | 仅未登录用户     |
| `/`                                | 主任务列表           | 需登录           |
| `/main-task/:mainTaskId/sub-tasks` | 子任务列表、导入导出 | 需登录           |
| `/annotation/:taskId/:itemId?`     | 标注页面             | 需登录           |
| `/image-classify/:taskId`          | 相册快速分类         | 需登录           |
| `/settings`                        | 标注设置             | 需登录           |
| `/system-config`                   | 系统配置             | 需登录           |
| `/user-management`                 | 用户管理             | 需登录且为管理员 |

路由守卫在 [router/index.js](./src/router/index.js) 中实现，未登录访问受保护页面会跳转 `/login`。

## 请求与鉴权约定

- Axios 实例 `baseURL` 为 `/api`，默认超时 30s
- 请求拦截器从 `localStorage` 读取 `token`，自动添加 `Authorization: Bearer <token>`
- 响应拦截器默认返回 `response.data`；如需完整响应可设置 `config.returnRawResponse = true`
- 收到 401（登录/修改密码接口除外）会清除本地登录态并跳转登录页
- 视频帧渲染、VQA 生成等耗时接口单独设置更长超时

## 相关文档

- [操作手册](../docs/操作手册.md)
- [部署文档](../docs/部署文档.md)
