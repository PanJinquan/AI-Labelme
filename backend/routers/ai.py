import base64
import json
import json
from pathlib import Path
from fastapi import APIRouter, Depends
from openai import OpenAI
from middleware.auth import authenticate_token
from config.database import db_all, db_run
from utils.response import success, error

BASE_DIR = Path(__file__).resolve().parent.parent

router = APIRouter(redirect_slashes=False)

# 预置模型及默认 API 地址
PRESET_MODELS = {
    "deepseek-flash": {
        "name": "deepseek-flash",
        "label": "deepseek-flash",
        "default_api_url": "https://api.deepseek.com",
    },
    "qwen3-vl-plus": {
        "name": "qwen3-vl-plus",
        "label": "qwen3-vl-plus",
        "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "qwen-vl-max": {
        "name": "qwen-vl-max",
        "label": "qwen-vl-max",
        "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "qwen-vl-plus": {
        "name": "qwen-vl-plus",
        "label": "qwen-vl-plus",
        "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "kimi-k2.6": {
        "name": "kimi-k2.6",
        "label": "kimi-k2.6",
        "default_api_url": "https://api.moonshot.cn/v1",
    },
}

DEFAULT_MODEL = "qwen3-vl-plus"


def _get_local_image_path(image_url):
    if not image_url or "/annotations/image/" not in image_url:
        return None
    relative = image_url.split("/annotations/image/")[1]
    return BASE_DIR / "data" / "image" / relative


def _image_to_base64(image_path):
    data = image_path.read_bytes()
    ext = image_path.suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}
    mime = mime_map.get(ext, "image/png")
    encoded = base64.b64encode(data).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def _resolve_image_content(image_url):
    if not image_url:
        return None
    if isinstance(image_url, str) and image_url.startswith("data:image/"):
        return image_url
    local_path = _get_local_image_path(image_url)
    if local_path and local_path.exists():
        return _image_to_base64(local_path)
    return None


def _normalize_video_frames(video_frames):
    if not isinstance(video_frames, list):
        return []

    normalized = []
    for frame in video_frames:
        if not isinstance(frame, str):
            continue
        value = frame.strip()
        if not value:
            continue
        if value.startswith("data:image/"):
            normalized.append(value)
        else:
            normalized.append(f"data:image/jpeg;base64,{value}")
    return normalized


def _get_vqa_model_config(user_id: int) -> dict:
    """从 settings 表读取用户的 VQA 模型配置"""
    rows = db_all(
        "SELECT key, value FROM settings WHERE user_id = ? AND key IN (?, ?, ?)",
        (user_id, "vqa_model_name", "vqa_api_url", "vqa_api_key"),
    )
    config = {
        "model_name": DEFAULT_MODEL,
        "api_url": "",
        "api_key": "",
    }
    for row in rows:
        k = row["key"]
        v = (row.get("value") or "").strip()
        if k == "vqa_model_name":
            config["model_name"] = v if v else DEFAULT_MODEL
        elif k == "vqa_api_url":
            config["api_url"] = v
        elif k == "vqa_api_key":
            config["api_key"] = v
    return config


def _upsert_setting(user_id, key, value):
    db_run(
        "INSERT INTO settings (user_id, key, value, created_at, updated_at) "
        "VALUES (?, ?, ?, datetime('now'), datetime('now')) "
        "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (user_id, key, value),
    )


def _build_openai_client(api_url: str, api_key: str) -> OpenAI:
    return OpenAI(api_key=api_key, base_url=api_url)


# ---------- 模型配置管理 API ----------

@router.get("/model-config")
def get_model_config(user: dict = Depends(authenticate_token)):
    """获取当前用户的 VQA 模型配置"""
    user_id = user["id"]
    config = _get_vqa_model_config(user_id)
    return success({
        "model_name": config["model_name"],
        "api_url": config["api_url"],
        "api_key": config["api_key"],
        "preset_models": [
            {"name": m["name"], "label": m["label"], "default_api_url": m["default_api_url"]}
            for m in PRESET_MODELS.values()
        ],
    }, "获取模型配置成功")


@router.post("/model-config")
def save_model_config(request: dict, user: dict = Depends(authenticate_token)):
    """保存 VQA 模型配置"""
    user_id = user["id"]
    model_name = (request.get("model_name") or "").strip()
    api_url = (request.get("api_url") or "").strip()
    api_key = (request.get("api_key") or "").strip()

    if not model_name:
        return error("模型名称不能为空", 400)

    _upsert_setting(user_id, "vqa_model_name", model_name)
    _upsert_setting(user_id, "vqa_api_url", api_url)
    _upsert_setting(user_id, "vqa_api_key", api_key)

    return success({
        "model_name": model_name,
        "api_url": api_url,
        "api_key": api_key,
    }, "模型配置保存成功")


@router.post("/model-test")
def test_model(request: dict, user: dict = Depends(authenticate_token)):
    """测试模型连接"""
    api_url = (request.get("api_url") or "").strip()
    api_key = (request.get("api_key") or "").strip()
    model_name = (request.get("model_name") or "").strip()

    if not api_url or not api_key:
        return error("API 地址和密钥不能为空", 400)

    try:
        client = _build_openai_client(api_url, api_key)
        completion = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=10,
        )
        answer = completion.choices[0].message.content if completion.choices else ""
        return success({"response": answer}, "连接测试成功")
    except Exception as e:
        return error(f"连接测试失败: {str(e)}", 500)


# ---------- AI 生成 ----------

@router.post("/generate")
def generate_answer(request: dict, user: dict = Depends(authenticate_token)):
    image_url = request.get("imageUrl")
    media_type = (request.get("mediaType") or "").strip()
    video_frames = request.get("videoFrames", [])
    fps = request.get("fps", 2)
    question = request.get("question", "")
    system_prompt = request.get("systemPrompt", "")
    inputs = {**request, "videoFrames": len(video_frames)}
    print("inputs:", formatting(inputs))
    if not question or not question.strip():
        return error("问题不能为空", 400)

    # 从数据库读取用户配置
    config = _get_vqa_model_config(user["id"])
    model_name = config["model_name"]
    api_url = config["api_url"]
    api_key = config["api_key"]

    if not api_key:
        return error("请先在标注设置中配置 AI 模型的 API 密钥", 400)

    image_content = None
    if image_url:
        try:
            image_content = _resolve_image_content(image_url)
        except Exception as e:
            print(f"图片转换失败: {e}")

    messages = []
    if system_prompt and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})

    user_content = []
    normalized_video_frames = _normalize_video_frames(video_frames)
    if media_type == "video" or normalized_video_frames:
        if not normalized_video_frames:
            return error("视频帧不能为空", 400)
        try:
            normalized_fps = max(float(fps or 2), 0.1)
        except (TypeError, ValueError):
            normalized_fps = 2
        user_content.append({
            "type": "video",
            "fps": normalized_fps,
            "video": normalized_video_frames,
        })
    elif image_content:
        user_content.append({"type": "image_url", "image_url": {"url": image_content}})
    user_content.append({"type": "text", "text": question})
    messages.append({"role": "user", "content": user_content})

    try:
        client = _build_openai_client(api_url, api_key)
        completion = client.chat.completions.create(
            model=model_name, messages=messages
        )
        answer = completion.choices[0].message.content if completion.choices else ""
        print("output:", formatting(answer))
        return success({"answer": answer}, "AI 生成成功")
    except Exception as e:
        print(f"AI API 调用失败: {e}")
        return error(f"AI 生成失败: {str(e)}", 500)


def formatting(data):
    """格式化json数据"""
    info = json.dumps(data, indent=1, separators=(', ', ': '), ensure_ascii=False)
    return info
