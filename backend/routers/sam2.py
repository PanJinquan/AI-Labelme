# -*- coding: utf-8 -*-
"""
SAM 统一接口路由（挂载于 /api/sam）

根据 sam_manager 当前加载的模型族自动分发到对应引擎：
- SAM2：基于 ONNX 引擎（services.sam2_engine）
- SAM3：基于 Pipeline（services.sam3_engine）

对外提供模型管理、图像编码/交互式分割、以及视频跟踪会话等接口，
SAM2 与 SAM3 共用同一套路由，由 model_family 在内部区分处理。
"""
import base64
import hashlib
import mimetypes
import traceback
import uuid
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter
from PIL import Image

from services.sam2_engine import get_sam_engine
from services.sam_manager import get_available_models, get_sam_manager
from utils.response import success, error
from config import config

router = APIRouter(redirect_slashes=False)

image_dir = Path(config.image_dir)

# 用于保存视频帧截图的临时目录
_temp_frame_dir = image_dir / ".video_frames"


def _resolve_local_path(image_url: str) -> Path:
    """将前端传入的图像地址解析为服务器本地文件路径。

    支持三种形式：
    - base64 data URL（视频当前帧）：落盘到临时目录并按哈希复用；
    - 标注图片访问地址（/api/annotations/image/...）：映射到 image_dir；
    - 普通本地路径：原样返回。
    """
    # 处理 base64 data URL（视频模式下的当前帧）
    if image_url.startswith("data:"):
        _temp_frame_dir.mkdir(parents=True, exist_ok=True)
        # 解析 data:image/png;base64,... 格式
        header, encoded = image_url.split(",", 1)
        ext = ".png"
        if "image/jpeg" in header or "image/jpg" in header:
            ext = ".jpg"
        image_data = base64.b64decode(encoded)
        # 用数据哈希作为文件名，同一帧复用
        file_hash = hashlib.md5(image_data).hexdigest()
        save_path = _temp_frame_dir / f"{file_hash}{ext}"
        if not save_path.exists():
            with open(save_path, "wb") as f:
                f.write(image_data)
        return save_path

    prefix = "/api/annotations/image/"
    if prefix in image_url:
        relative = image_url.split(prefix, 1)[1]
        return image_dir / relative
    return Path(image_url)


def _guess_mime_type(file_path: Path) -> str:
    """根据文件扩展名推断 MIME 类型，无法识别时默认 image/png。"""
    mime_type, _ = mimetypes.guess_type(str(file_path))
    return mime_type or "image/png"


def _path_to_data_url(file_path: Path) -> str:
    """将本地图片文件读取并编码为 base64 data URL。"""
    raw = file_path.read_bytes()
    return f"data:{_guess_mime_type(file_path)};base64,{base64.b64encode(raw).decode('utf-8')}"


def _load_image_from_url(image_url: str):
    """解析图像地址并以 RGB 模式打开，返回 (PIL.Image, 本地路径)。"""
    local_path = _resolve_local_path(image_url)
    if not local_path.exists():
        raise FileNotFoundError(f"图片不存在: {local_path}")
    image = Image.open(local_path).convert("RGB")
    return image, local_path


def _decode_data_url(data: str) -> bytes:
    """解析 base64 data URL 为原始字节。"""
    payload = data.split(",", 1)[1] if "," in data else data
    return base64.b64decode(payload)


def _decode_prompt_mask(mask_data, width: int, height: int):
    """将 base64 掩码图解码为与目标尺寸一致的二值掩码 (uint8)，无数据返回 None。"""
    if not mask_data:
        return None
    raw = _decode_data_url(mask_data)
    array = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_UNCHANGED)
    if image is None:
        return None
    if image.ndim == 3 and image.shape[2] == 4:
        mask = image[:, :, 3]
    elif image.ndim == 3:
        mask = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        mask = image
    if mask.shape[:2] != (height, width):
        mask = cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST)
    return (mask > 0).astype(np.uint8)


def _normalize_prompt_payload(points=None, boxes=None, mask_data=None, width: int = 0, height: int = 0):
    """将前端多种格式的视觉提示归一化为 SAM3 Pipeline 所需的 points/boxes/mask 结构。"""
    normalized_points = []
    normalized_boxes = []
    for mark in points or []:
        if isinstance(mark, dict) and mark.get("type") == "point":
            point_data = mark.get("data") or [0, 0]
            normalized_points.append({
                "x": float(point_data[0]),
                "y": float(point_data[1]),
                "label": int(mark.get("label", 1)),
            })
        elif isinstance(mark, dict) and mark.get("type") == "rectangle":
            rect = mark.get("data") or [0, 0, 0, 0]
            normalized_boxes.append({
                "x1": float(rect[0]),
                "y1": float(rect[1]),
                "x2": float(rect[2]),
                "y2": float(rect[3]),
                "label": int(mark.get("label", 1)),
            })
        elif isinstance(mark, dict) and "x" in mark and "y" in mark:
            normalized_points.append({
                "x": float(mark["x"]),
                "y": float(mark["y"]),
                "label": int(mark.get("label", 1)),
            })

    for box in boxes or []:
        if not isinstance(box, dict):
            continue
        normalized_boxes.append({
            "x1": float(box["x1"]),
            "y1": float(box["y1"]),
            "x2": float(box["x2"]),
            "y2": float(box["y2"]),
            "label": int(box.get("label", 1)),
        })

    return {
        "points": normalized_points,
        "boxes": normalized_boxes,
        "mask": _decode_prompt_mask(mask_data, width, height),
    }


def _require_loaded_manager():
    """校验模型已加载，返回 (manager, None)；未加载时返回 (None, 错误响应)。"""
    manager = get_sam_manager()
    if not manager.is_loaded:
        return None, error("模型未加载，请先调用 /api/sam/init", 400)
    return manager, None


def _require_video_runtime():
    """校验当前模型支持视频跟踪，返回 (manager, 运行时引擎, None)。

    SAM3 返回 Pipeline，SAM2 返回 ONNX 引擎；不支持时返回错误响应。
    """
    manager, response_error = _require_loaded_manager()
    if response_error:
        return None, None, response_error
    if manager.model_family == "sam3":
        return manager, manager.get_sam3_pipeline(), None
    if manager.model_family == "sam2":
        return manager, get_sam_engine(), None
    return None, None, error("当前模型不支持视频跟踪", 400)


def _build_sam2_prompt_marks(points=None, boxes=None):
    """将前端提示转换为 SAM2 引擎所需的标记格式（点 + 矩形框）。"""
    marks = []
    for point in points or []:
        if not isinstance(point, dict):
            continue
        if "x" in point and "y" in point:
            marks.append({
                "x": float(point["x"]),
                "y": float(point["y"]),
                "label": int(point.get("label", 1)),
            })
    for box in boxes or []:
        if not isinstance(box, dict):
            continue
        marks.append({
            "type": "rectangle",
            "data": [
                float(box["x1"]),
                float(box["y1"]),
                float(box["x2"]),
                float(box["y2"]),
            ],
            "label": int(box.get("label", 1)),
        })
    return marks


@router.get("/models")
def list_models():
    """列出可用的 SAM 模型清单及当前加载状态。"""
    manager = get_sam_manager()
    return success({
        "models": get_available_models(),
        "loaded": manager.is_loaded,
        "loaded_model": manager.model_name,
        "loaded_type": manager.model_type,
        "loaded_family": manager.model_family,
    })


@router.post("/init")
def init_model(request: dict):
    """加载指定名称的 SAM 模型（body: {"model_name": "..."}）。"""
    model_name = request.get("model_name", "")
    if not model_name:
        return error("model_name 不能为空", 400)

    manager = get_sam_manager()
    try:
        result = manager.init_model(model_name)
        return success(result, f"模型 {result['model_name']} 加载成功")
    except FileNotFoundError as e:
        return error(str(e), 404)
    except ValueError as e:
        return error(str(e), 400)
    except Exception as e:
        traceback.print_exc()
        return error(f"模型加载失败: {str(e)}", 500)


@router.get("/status")
def model_status():
    """返回当前模型的加载状态信息。"""
    return success(get_sam_manager().get_status())


@router.post("/release")
def release_model():
    """释放当前已加载的模型，回收显存/内存。"""
    get_sam_manager().release()
    return success(None, "模型已释放")


@router.post("/encode")
def encode_image(request: dict):
    """对图像进行编码预处理（body: {"image_url": "..."}）。

    SAM2：生成并缓存 embedding；SAM3：预热并缓存 image embedding，返回 image_cache_key。
    """
    image_url = request.get("image_url", "")
    if not image_url:
        return error("image_url 不能为空", 400)

    manager, response_error = _require_loaded_manager()
    print("encode model:{},file={}".format(manager.model_name, image_url))
    if response_error:
        return response_error

    try:
        local_path = _resolve_local_path(image_url)
        if not local_path.exists():
            return error(f"图片不存在: {local_path}", 404)
        if manager.model_family == "sam2":
            embedding = get_sam_engine().encode(str(local_path))
            return success({
                "encoded": True,
                "image_width": embedding["original_size"][1],
                "image_height": embedding["original_size"][0],
            }, "图像编码成功")

        image = Image.open(local_path).convert("RGB")
        raw = local_path.read_bytes()
        cache_key = hashlib.sha256(raw).hexdigest()
        pipeline = manager.get_sam3_pipeline()
        pipeline.get_image_embeddings_cache(cache_key)
        return success({
            "encoded": True,
            "image_width": image.size[0],
            "image_height": image.size[1],
            "image_cache_key": cache_key,
        }, "图像编码成功")
    except Exception as e:
        return error(f"编码失败: {str(e)}", 500)


@router.post("/decode")
def decode_points(request: dict):
    """基于点提示进行交互式分割，返回多边形轮廓。

    body: {"image_url": "...", "points": [...], "epsilon": 0.001}
    SAM2 与 SAM3 均返回 {polygons, image_width, image_height}。
    """
    image_url = request.get("image_url", "")
    points = request.get("points", [])
    epsilon = request.get("epsilon", 0.001)

    if not image_url:
        return error("image_url 不能为空", 400)
    if not points:
        return error("points 不能为空", 400)

    manager, response_error = _require_loaded_manager()
    print("decode_points model:{},request={}".format(manager.model_name, request))
    if response_error:
        return response_error

    try:
        if manager.model_family == "sam2":
            local_path = _resolve_local_path(image_url)
            if not local_path.exists():
                return error(f"图片不存在: {local_path}", 404)
            # polygons, labels, image_width, image_height
            result = get_sam_engine().predict(str(local_path), points, pre_mask=None, epsilon=epsilon)
            print(f"sam2 predict result: {result}")
        else:
            image, local_path = _load_image_from_url(image_url)
            pipeline = manager.get_sam3_pipeline()
            prompts = _normalize_prompt_payload(points=points, width=image.size[0], height=image.size[1])
            cache_key = request.get("image_cache_key") or hashlib.sha256(local_path.read_bytes()).hexdigest()
            result = pipeline.infer_image(image=image, prompts=prompts, cache_key=cache_key, epsilon=epsilon)
            # polygons, labels, image_width, image_height
            result = {
                "polygons": result['polygons'],
                "image_width": result["width"],
                "image_height": result["height"],
                "labels": result["labels"],
            }
            print(f"sam3 predict result: {result}")
        return success(result, "预测成功")
    except Exception as e:
        traceback.print_exc()
        return error(f"预测失败: {str(e)}", 500)


@router.post("/video/session/start")
def start_video_session(request: dict):
    """创建视频跟踪会话并推理首帧，返回 session_id 及首帧结果。

    body: {"media_data"|"image_url", "points"/"boxes"/"mask_data", "epsilon"}。
    至少需提供一种视觉提示（点、框或掩码）。
    """
    manager, runtime, response_error = _require_video_runtime()
    if response_error:
        return response_error

    media_data = request.get("media_data", "")
    image_url = request.get("image_url", "")
    epsilon = request.get("epsilon", 0.001)
    if not media_data and not image_url:
        return error("media_data 或 image_url 不能为空", 400)

    try:
        if not media_data and image_url:
            local_path = _resolve_local_path(image_url)
            if not local_path.exists():
                return error(f"图片不存在: {local_path}", 404)
            media_data = _path_to_data_url(local_path)
        session_id = request.get("session_id") or uuid.uuid4().hex
        if manager.model_family == "sam3":
            image = Image.open(BytesIO(_decode_data_url(media_data))).convert("RGB")
            prompts = _normalize_prompt_payload(
                points=request.get("points", []),
                boxes=request.get("boxes", []),
                mask_data=request.get("mask_data"),
                width=image.size[0],
                height=image.size[1],
            )
            if not prompts["points"] and not prompts["boxes"] and prompts["mask"] is None:
                return error("请至少提供一种视觉提示：点、框或掩码", 400)
            result = runtime.start_video_stream(session_id=session_id, image=image, prompts=prompts, epsilon=epsilon)
            return success(result, "SAM3 视频会话创建成功")

        image_array = cv2.imdecode(np.frombuffer(_decode_data_url(media_data), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image_array is None:
            return error("无法解析视频帧图像", 400)
        prompt_marks = _build_sam2_prompt_marks(
            points=request.get("points", []),
            boxes=request.get("boxes", []),
        )
        if not prompt_marks:
            return error("SAM2 视频跟踪请至少提供点或框提示", 400)
        result = runtime.start_video_session(
            session_id=session_id,
            image=image_array,
            points=prompt_marks,
            epsilon=epsilon,
        )
        return success(result, "SAM2 视频会话创建成功")
    except Exception as e:
        traceback.print_exc()
        return error(f"视频会话创建失败: {str(e)}", 500)


@router.post("/video/session/frame")
def video_frame(request: dict):
    """对已有视频会话的后续帧进行跟踪推理。

    body: {"session_id", "media_data"|"image_url", "epsilon"}。
    """
    manager, runtime, response_error = _require_video_runtime()
    if response_error:
        return response_error

    session_id = request.get("session_id", "")
    media_data = request.get("media_data", "")
    image_url = request.get("image_url", "")
    epsilon = request.get("epsilon", 0.001)

    if not session_id:
        return error("session_id 不能为空", 400)
    if not media_data and not image_url:
        return error("media_data 或 image_url 不能为空", 400)

    try:
        if not media_data and image_url:
            local_path = _resolve_local_path(image_url)
            if not local_path.exists():
                return error(f"图片不存在: {local_path}", 404)
            media_data = _path_to_data_url(local_path)
        if manager.model_family == "sam3":
            image = Image.open(BytesIO(_decode_data_url(media_data))).convert("RGB")
            result = runtime.infer_video_stream_frame(session_id=session_id, image=image)
            return success(result, "SAM3 视频帧推理成功")

        image_array = cv2.imdecode(np.frombuffer(_decode_data_url(media_data), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image_array is None:
            return error("无法解析视频帧图像", 400)
        result = runtime.infer_video_session_frame(
            session_id=session_id,
            image=image_array,
            epsilon=epsilon,
        )
        return success(result, "SAM2 视频帧推理成功")
    except Exception as e:
        traceback.print_exc()
        return error(f"视频帧推理失败: {str(e)}", 500)


@router.post("/video/session/close")
def close_video_session(request: dict):
    """关闭指定的视频跟踪会话并释放其资源（body: {"session_id": "..."}）。"""
    manager, runtime, response_error = _require_video_runtime()
    if response_error:
        return response_error

    session_id = request.get("session_id", "")
    if not session_id:
        return error("session_id 不能为空", 400)

    try:
        closed = runtime.close_video_session(session_id)
        family = "SAM3" if manager.model_family == "sam3" else "SAM2"
        return success({"session_id": session_id, "closed": closed}, f"{family} 视频会话已关闭")
    except Exception as e:
        traceback.print_exc()
        return error(f"视频会话关闭失败: {str(e)}", 500)
