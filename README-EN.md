# AI-Labelme

**AI-Labelme** is a web-based intelligent data annotation platform that supports object annotation, Visual Question Answering (VQA), image classification, and JEV structured annotation for images and videos. It integrates SAM (Segment Anything Model) for AI-assisted annotation and video object tracking, greatly improving annotation efficiency.

[▶ Demo video: Video object tracking annotation](docs/tutorial/视频跟踪目标标注.mp4)

- [User Manual](docs/操作手册.md)
- [Deployment Guide](docs/部署文档.md)
- [JEV Field Reference](docs/jev/字段说明.md)
- [Frontend README](frontend/README.md)

---

## 1. Features

- **Annotation tasks**: 9 task types are supported
    - Images: `Image VQA`, `Image Object Detection`, `Image Classification`, `Image JEV`
    - Videos: `Video VQA`, `Video Object Detection`, `Video Segmentation`, `Video JEV`, `Video Segmentation JEV`
- **AI-assisted annotation**: Integrates SAM2/SAM3, supports interactive segmentation with left-click positive points / right-click negative points, and automatically predicts object contours (polygons) or bounding boxes
- **Object tracking**: SAM3-based video object tracking that automatically follows objects across subsequent frames
- **Visual question answering**: Supports whole-image QA and target-region QA, integrates Qwen-VL / Kimi and other multimodal models to generate answers automatically, and supports image QA as well as video QA (with frame sampling)
- **JEV annotation**: Organizes annotations as a global context `state` plus a task list `question`, supporting noul (yes/no), choice (single choice), and score question types, probability soft labels, and one-click JEV template import
- **Annotation tools**: Rectangle, polygon, and linestrip, with vertex dragging, Shift-based polygon splitting, edge vertex insertion, Backspace vertex deletion, and other editing operations
- **Category management**: Import/export category templates, show/hide categories, and customize colors and line widths
- **Image classification**: Single-label / multi-label switching and an album mode for fast page-by-page classification
- **Panel layout**: The left/right panels and the bottom toolbar can be collapsed, and the right QA/JEV panel width can be adjusted by dragging the splitter
- **Video transcoding**: Automatically detects the video codec on upload; H.265/HEVC videos can be transcoded to H.264 with one click before uploading to ensure browser playback
- **Data protection**: Automatically tracks unsaved changes and prompts to save before refreshing/closing the page to avoid data loss
- **Collaboration**: Admin and regular user roles, task assignment, and member management
- **Import/Export**: Supports VQA, Labelme, and JEV formats, ZIP packaging, class-grouped export for image classification, and segmented-video export for video segmentation tasks

### Demo videos

| Feature | Video |
|---------|-------|
| AI-assisted annotation | [开启AI辅助标注.mp4](docs/tutorial/开启AI辅助标注.mp4) |
| Manual contour refinement | [轮廓手动精修.mp4](docs/tutorial/轮廓手动精修.mp4) |
| Video object tracking | [视频跟踪目标标注.mp4](docs/tutorial/视频跟踪目标标注.mp4) |
| Video segmentation annotation | [视频分段标注.mp4](docs/tutorial/视频分段标注.mp4) |
| Video segmentation JEV annotation | [视频分段JEV标注.mp4](docs/tutorial/视频分段JEV标注.mp4) |
| Image JEV annotation | [图片JEV标注.mp4](docs/tutorial/图片JEV标注.mp4) |
| VQA-assisted annotation | [VQA辅助标注.mp4](docs/tutorial/VQA辅助标注.mp4) |
| Adding category templates | [添加类别模板.mp4](docs/tutorial/添加类别模板.mp4) |

---

## 2. Tech Stack

| Module | Technology |
|--------|------------|
| Frontend | Vue 3, Vite 5, Element Plus, Pinia, Vue Router, Axios |
| Backend | Python 3.10+, FastAPI, Uvicorn, SQLite |
| AI | SAM2 / SAM3 (ONNX Runtime), Qwen-VL / Kimi and other VQA models |
| Deployment | Docker Compose, Nginx |

---

## 3. Project Structure

```
AI-Labelme/
├── docker-compose.yml          # Docker Compose orchestration
├── backend/                    # Backend code (FastAPI)
│   ├── main.py                 # Service entry point, default port 3000
│   ├── requirements.txt        # Python dependencies
│   ├── Dockerfile              # Backend image build file
│   ├── routers/                # API routes (tasks, annotations, AI, SAM, etc.)
│   ├── middleware/             # Authentication middleware
│   └── data/                   # Database, uploads, and models (download separately)
├── frontend/                   # Frontend code (Vue 3)
│   ├── src/                    # Pages, components, API wrappers
│   ├── Dockerfile              # Multi-stage frontend build
│   ├── nginx.conf              # Nginx config for standalone deployment
│   └── nginx-docker.conf       # Nginx config for Docker environment
└── docs/                       # User manual, deployment guide, demo videos
```

---

## 4. Deployment

- Default accounts: administrator `admin/admin`, regular user `user/user`; you can also register your own account
- Password reset: when an administrator resets another user's password, it defaults to `123456`

### (1) Option 1: Docker deployment (recommended)

Suitable for server deployment. Both frontend and backend run in containers, and the backend supports GPU.

```bash
# Run from the project root
docker compose down --remove-orphans # Stop and remove the currently defined containers
docker compose up -d --build         # -d for background, --build to force a rebuild

# Check service status
docker compose ps
# View backend/frontend logs
docker compose logs -f backend
docker compose logs -f frontend
```

| Service | URL |
|---------|-----|
| Frontend | `http://<server-ip>:4000` |
| Backend API | `http://<server-ip>:3000` |
| Swagger docs | `http://<server-ip>:3000/docs` |

> H.265 video transcoding relies on `ffmpeg` / `ffprobe`, so make sure they are installed in the runtime environment.

### (2) Option 2: Local development

Suitable for local development and testing.

**Backend**

```bash
cd backend
pip install -r requirements.txt
python main.py
# Service runs at http://localhost:3000, API docs at http://localhost:3000/docs
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
# Dev server runs at http://localhost:4000
```

The frontend accesses the backend through the Vite proxy, whose default target is `http://0.0.0.0:3000`. You can change it in `frontend/vite.config.js`.

| Service | URL |
|---------|-----|
| Frontend | `http://localhost:4000` |
| Backend API | `http://localhost:3000` |
| Swagger docs | `http://localhost:3000/docs` |

### (3) AI-assisted annotation models

Download the models and place them in the `backend/data/models` directory. See [model notes](backend/data/README.md) for details.

| Model | Size |
|-------|------|
| sam_hq_vit_b | 337.3M |
| sam2.1_hiera_large | 807.4M |
| sam3 | 3.44GB |

---

## 5. Contact

- Email: 390737991@qq.com
- Author: PKing
