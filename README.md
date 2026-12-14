![ai-labelme.png](docs/ai-labelme.png)

# AI-Labelme

> 开源不易，麻烦给个**Star**


**AI-Labelme** 是一款开源免费的、面向AI数据生产的一站式Web智能标注平台，覆盖从数据导入、人工标注、AI辅助到结果导出的完整闭环，支持图片与视频两类场景下的
9种标注任务：图片目标标注、图片分类、图片VQA、图片JEV，以及视频目标标注、视频分段、视频VQA、视频JEV、视频分段JEV。

**AI-Labelme** 以「AI + 人工」协同为核心：集成 **SAM2 / SAM3** 实现正/负样本交互式分割与视频目标跟踪，大幅减少手工描边成本；接入
**DeepSeek / Qwen/ Kimi** 等多模态大模型，支持整图与目标区域问答的自动作答；针对 **System One 决策模型**，提供 JEV
软标签（是非题noul、单选题choice、打分题score）标注能力。同时内置多人协作与任务分配、类别模板管理、Labelme/VQA/JEV多格式导入导出、未保存数据保护等工程化能力，帮助团队高效、可靠地完成标注生产。

> GitHub  [AI-Labelme](https://github.com/PanJinquan/AI-Labelme.git)
> 
> GitCode [AI-Labelme](https://gitcode.com/PKing/AI-Labelme.git)


![project.png](docs/project.png)

- [操作手册](docs/操作手册.md)
- [部署文档](docs/部署文档.md)

---

## 1. 功能特点

![sample.jpg](docs/sample.jpg)

- **标注任务**：支持 9 种任务类型
    - 图片：`图片VQA标注`、`图片目标标注`、`图片分类标注`、`图片JEV标注`
    - 视频：`视频VQA标注`、`视频目标标注`、`视频分段标注`、`视频JEV标注`、`视频分段JEV`
- **辅助标注**：集成 SAM2/SAM3 模型，支持左键正样本 / 右键负样本交互式分割，自动预测目标轮廓（多边形）或矩形框
- **目标跟踪**：基于 SAM3 模型的视频目标跟踪，自动追踪目标在后续帧中的位置
- **视觉问答**：支持整图问答和目标区域问答，集成千问多模态大模型 / Qwen-VL / Kimi 等 AI 模型自动生成答案，支持图片问答和视频（抽帧）问答
- **JEV标注**：支持System One决策模型数据标注：是非题（noul）、单选题（choice）、打分题（score）三种题型，支持概率软标签与JEV模板一键导入
- **标注工具**：矩形框、多边形、多线段，支持顶点拖拽、Shift 分割多边形、边上插入顶点、Backspace 删除顶点等编辑操作
- **类别管理**：支持类别模板导入/导出，类别显示/隐藏、颜色和线宽自定义
- **图片分类**：单类别 / 多类别切换，支持相册模式按页批量快速分类
- **面板布局**：左右面板与底部操作栏均可折叠，可拖动分隔条调整右侧问答 / JEV 面板宽度
- **视频转码**：上传视频时自动检测编码，H.265/HEVC 视频可一键转码为 H.264 后上传，保证浏览器正常播放
- **数据保护**：编辑后自动追踪未保存状态，刷新 / 关闭页面前提示保存，避免标注数据丢失
- **多人协作**：支持管理员与普通用户角色，任务分配与成员管理
- **导入导出**：支持 VQA、Labelme、JEV 三种格式的导入导出，支持 ZIP 打包导出、图片分类按类分组、视频分段导出分割视频

### 演示视频

- 视频跟踪目标标注
  ![视频跟踪目标标注.gif](docs/tutorial/视频跟踪目标标注.gif)
- AI辅助标注 (SAM2 / SAM3)
  ![AI辅助标注.gif](docs/tutorial/开启AI辅助标注.gif)
- 目标轮廓手动精修
  ![轮廓手动精修.gif](docs/tutorial/轮廓手动精修.gif)
- 视觉问答 (VQA)辅助标注
  ![VQA辅助标注.gif](docs/tutorial/VQA辅助标注.gif)

---

## 2. 技术栈

| 模块 | 技术                                                       |
|------|------------------------------------------------------------|
| 前端 | Vue 3、Vite 5、Element Plus、Pinia、Vue Router、Axios      |
| 后端 | Python 3.10+、FastAPI、Uvicorn、SQLite                     |
| AI   | SAM2 / SAM3（ONNX Runtime）、Qwen-VL / Kimi 等视觉问答模型 |
| 部署 | Docker Compose、Nginx                                      |

---

## 3. 项目结构

```
AI-Labelme/
├── docker-compose.yml          # Docker Compose 编排文件
├── backend/                    # 后端代码（FastAPI）
│   ├── main.py                 # 服务入口，默认端口 3000
│   ├── requirements.txt        # Python 依赖
│   ├── Dockerfile              # 后端镜像构建文件
│   ├── routers/                # 接口路由（任务、标注、AI、SAM 等）
│   ├── middleware/             # 鉴权中间件
│   └── data/                   # 数据库、上传文件、模型（按需下载）
├── frontend/                   # 前端代码（Vue 3）
│   ├── src/                    # 页面、组件、接口封装
│   ├── Dockerfile              # 前端多阶段构建
│   ├── nginx.conf              # 独立部署 Nginx 配置
│   └── nginx-docker.conf       # Docker 环境 Nginx 配置
└── docs/                       # 操作手册、部署文档、演示视频
```

---

## 4. 部署方法

- 默认账号：管理员 `admin/admin`，普通用户 `user/user`，也可以自行注册
- 重置密码：管理员重置他人密码时，默认重置为 `123456`

### (1) 方式1：Docker 部署（推荐）

适用于服务器部署，前后端容器化运行，后端支持 GPU。

```bash
# 在项目根目录执行
docker compose down --remove-orphans # 停止并删除当前定义的容器
docker compose up -d --build         # -d 后台运行，--build 强制重新构建镜像

# 查看服务状态
docker compose ps
# 查看后端/前端日志
docker compose logs -f backend
docker compose logs -f frontend
```

| 服务     | 地址                     |
|----------|--------------------------|
| 前端页面 | `http://<服务器IP>:4000` |
| 后端 API | `http://<服务器IP>:3000` |

> 视频 H.265 转码依赖系统中的 `ffmpeg` / `ffprobe`，请确保运行环境已安装。

### (2) 方式2：本地开发部署

适用于本地开发测试。

**后端**

```bash
cd backend
pip install -r requirements.txt
python main.py
# 服务运行在 http://localhost:3000，接口文档 http://localhost:3000/docs
```

**前端**

```bash
cd frontend
npm install
npm run dev
# 开发服务器运行在 http://localhost:4000
```

前端通过 Vite 代理访问后端，默认代理目标为 `http://0.0.0.0:3000`，可在 `frontend/vite.config.js` 中修改。

| 服务     | 地址                    |
|----------|-------------------------|
| 前端页面 | `http://localhost:4000` |
| 后端 API | `http://localhost:3000` |

### (3) AI 辅助标注模型

模型需自行下载后放入 `backend/data/models` 目录，详见 [模型说明](backend/data/README.md)。

| 模型               | 大小   |
|--------------------|--------|
| sam_hq_vit_b       | 337.3M |
| sam2.1_hiera_large | 807.4M |
| sam3               | 3.44GB |

---

## 5. 咨询联系

> Copyright (c) [2026] PKing 保留所有权利。
>
> 本软件/代码仅供个人学习、研究及非商业性质的免费使用。
> 未经版权持有人 PKing 明确的书面许可，任何个人或实体不得将本软件/代码用于任何商业目的，包括但不限于：销售、出租、许可、再分发，或将其整合入商业产品/服务中。
> 联系方式： 390737991@qq.com