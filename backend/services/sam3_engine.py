# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail :
# @Date   : 2026-06-08 15:27:51
# @Brief  : https://www.modelscope.cn/models/facebook/sam3/summary
# --------------------------------------------------------
"""
import gc
import threading
import time
from contextlib import nullcontext
from collections import OrderedDict

import cv2
import numpy as np
import torch
from PIL import Image
from pybaseutils.singleton_utils import Singleton
from transformers import (
    Sam3TrackerModel,
    Sam3TrackerProcessor,
    Sam3TrackerVideoModel,
    Sam3TrackerVideoProcessor,
)
from config import config


class Pipeline(metaclass=Singleton):
    def __init__(self, model_file, device="cuda", use_half=True):
        """
        初始化 Pipeline 实例
        :param model_file: 模型文件路径，如 "facebook/sam3"
        :param device: 计算设备，默认 "cuda"，不可用时自动降级为 "cpu"
        """
        self.model_file = model_file
        self.device = device if torch.cuda.is_available() else "cpu"
        self.use_half = use_half
        self._image_model = None
        self._image_processor = None
        self._video_model = None
        self._video_processor = None
        self._video_sessions = {}
        self._video_sessions_lock = threading.Lock()
        self.video_session_ttl = 300
        self.max_video_sessions = 8
        self._image_embeddings_cache = OrderedDict()
        self._image_embeddings_cache_lock = threading.Lock()
        self.max_image_embeddings_cache = 32

    @property
    def model_dtype(self):
        return torch.float16 if self.use_half else torch.float32

    def _autocast_context(self):
        if self.use_half:
            return torch.autocast(device_type="cuda", dtype=torch.float16)
        return nullcontext()

    def _prepare_pixel_values(self, inputs, device):
        if hasattr(inputs, "pixel_values") and inputs.pixel_values is not None:
            inputs["pixel_values"] = inputs.pixel_values.to(device=device, dtype=self.model_dtype)
        elif "pixel_values" in inputs and inputs["pixel_values"] is not None:
            inputs["pixel_values"] = inputs["pixel_values"].to(device=device, dtype=self.model_dtype)
        return inputs

    @property
    def image_model(self):
        if self._image_model is None:
            self._image_model = Sam3TrackerModel.from_pretrained(self.model_file).to(self.device)
            self._image_model.eval()
            if self.use_half:
                self._image_model.half()
        return self._image_model

    @property
    def image_processor(self):
        if self._image_processor is None:
            self._image_processor = Sam3TrackerProcessor.from_pretrained(self.model_file)
        return self._image_processor

    @property
    def video_model(self):
        if self._video_model is None:
            self._video_model = Sam3TrackerVideoModel.from_pretrained(self.model_file).to(self.device)
            self._video_model.eval()
            if self.use_half:
                self._video_model.half()
        return self._video_model

    @property
    def video_processor(self):
        if self._video_processor is None:
            self._video_processor = Sam3TrackerVideoProcessor.from_pretrained(self.model_file)
        return self._video_processor

    def infer_image(self, image, prompts=None, cache_key=None, epsilon=0.001):
        """
        对单张图像执行分割推理
        :param image: PIL Image 对象，输入图像
        :param prompts: 视觉提示字典，包含 points、boxes、mask 等字段，如 {"points": [...], "boxes": [...]}
        :param cache_key: 图像缓存键，相同图像可复用 image embeddings
        :return: 分割结果字典，包含 mode, width, height, frame_index, prompts, objects
        """
        prompts = prompts or {}
        prepared = self.prepare_prompts(prompts, image.size[0], image.size[1], epsilon=epsilon)
        cache_entry = self.get_image_embeddings_cache(cache_key)
        with torch.no_grad():
            if cache_entry is None:
                inputs = self.image_processor(
                    images=image,
                    input_points=prepared["input_points"],
                    input_labels=prepared["input_labels"],
                    input_boxes=prepared["input_boxes"],
                    return_tensors="pt",
                ).to(self.image_model.device)
                inputs = self._prepare_pixel_values(inputs, self.image_model.device)
                with self._autocast_context():
                    outputs = self.image_model(**inputs, multimask_output=False)
                original_sizes = inputs["original_sizes"]
                self.set_image_embeddings_cache(
                    cache_key=cache_key,
                    image_embeddings=outputs.image_embeddings,
                    original_sizes=original_sizes,
                )
            else:
                inputs = self.image_processor(
                    input_points=prepared["input_points"],
                    input_labels=prepared["input_labels"],
                    input_boxes=prepared["input_boxes"],
                    original_sizes=cache_entry["original_sizes"],
                    return_tensors="pt",
                ).to(self.image_model.device)
                cached_embeddings = [emb.to(self.image_model.device, dtype=self.model_dtype)
                                     for emb in cache_entry["image_embeddings"]]
                with self._autocast_context():
                    outputs = self.image_model(
                        **inputs,
                        image_embeddings=cached_embeddings,
                        multimask_output=False,
                    )
                original_sizes = inputs["original_sizes"]
            masks = self.image_processor.post_process_masks(
                outputs.pred_masks.cpu(),
                original_sizes=original_sizes,
                mask_threshold=0.0,
                binarize=True,
            )[0]

        objects = self.serialize_frame_objects(masks, epsilon=epsilon)
        polygons = []
        for item in objects:
            for contour in item.get("contours", []):
                if len(contour) >= 3:
                    polygons.append(contour)
        # labels = ["label"] * len(polygons)
        labels = []
        result = {
            "mode": "image",
            "width": image.size[0],
            "height": image.size[1],
            "frame_index": 0,
            "prompts": prepared["serialized_prompts"],
            "polygons": polygons,
            "labels": labels
        }
        return result

    def start_video_stream(self, session_id, image, prompts=None, epsilon=0.001):
        """
        初始化视频流式跟踪会话，对首帧进行分割
        :param session_id: 会话唯一标识字符串
        :param image: 首帧 PIL Image 对象
        :param prompts: 视觉提示字典，包含 points、boxes、mask 等字段
        :return: 视频会话状态字典，包含 mode, session_id, frame_index, width, height, prompts, objects
        :raises ValueError: 未提供点、框或掩码提示时
        """
        width, height = image.size
        prepared = self.prepare_prompts(prompts or {}, width, height, epsilon=epsilon)
        if not prepared["input_points"] and not prepared["input_boxes"]:
            raise ValueError("视频流式跟踪请至少提供点、框或掩码提示")

        self.cleanup_video_sessions()
        inference_session = self.video_processor.init_video_session(
            inference_device=self.device,
            max_vision_features_cache_size=1,
        )
        inference_session.video_height = height
        inference_session.video_width = width

        with self._video_sessions_lock:
            self._video_sessions[session_id] = {
                "session": inference_session,
                "width": width,
                "height": height,
                "next_frame_idx": 0,
                "updated_at": time.time(),
            }

        inputs = self.video_processor(images=image, return_tensors="pt").to(self.video_model.device)
        inputs = self._prepare_pixel_values(inputs, self.video_model.device)
        frame_idx = 0
        original_size = tuple(int(v) for v in inputs["original_sizes"][0].tolist())
        self.video_processor.add_inputs_to_inference_session(
            inference_session=inference_session,
            frame_idx=frame_idx,
            obj_ids=1,
            input_points=prepared["input_points"],
            input_labels=prepared["input_labels"],
            input_boxes=prepared["input_boxes"],
            original_size=original_size,
            clear_old_inputs=True,
        )

        with torch.no_grad():
            with self._autocast_context():
                outputs = self.video_model(
                    inference_session=inference_session,
                    frame=inputs.pixel_values[0],
                    frame_idx=frame_idx,
                )
            masks = self.video_processor.post_process_masks(
                [outputs.pred_masks],
                original_sizes=inputs["original_sizes"],
                mask_threshold=0.0,
                binarize=True,
            )[0]

        self._update_video_session(session_id, next_frame_idx=frame_idx + 1)
        return {
            "mode": "video_stream",
            "session_id": session_id,
            "frame_index": int(outputs.frame_idx),
            "width": width,
            "height": height,
            "prompts": prepared["serialized_prompts"],
            "objects": self.serialize_frame_objects(masks, epsilon=epsilon),
        }

    def infer_video_stream_frame(self, session_id, image):
        """
        处理视频流中的后续帧
        :param session_id: 会话唯一标识字符串
        :param image: 当前帧 PIL Image 对象
        :return: 当前帧跟踪结果字典，包含 mode, session_id, frame_index, width, height, objects
        """
        session_data = self.get_video_session(session_id)
        inputs = self.video_processor(images=image, return_tensors="pt").to(self.video_model.device)
        inputs = self._prepare_pixel_values(inputs, self.video_model.device)
        frame_idx = session_data["next_frame_idx"]
        with torch.no_grad():
            with self._autocast_context():
                outputs = self.video_model(
                    inference_session=session_data["session"],
                    frame=inputs.pixel_values[0],
                    frame_idx=frame_idx,
                )
            masks = self.video_processor.post_process_masks(
                [outputs.pred_masks],
                original_sizes=inputs["original_sizes"],
                mask_threshold=0.0,
                binarize=True,
            )[0]

        self._update_video_session(session_id, next_frame_idx=frame_idx + 1)
        return {
            "mode": "video_stream",
            "session_id": session_id,
            "frame_index": int(outputs.frame_idx),
            "width": session_data["width"],
            "height": session_data["height"],
            "objects": self.serialize_frame_objects(masks),
        }

    def prepare_prompts(self, prompts, width, height, epsilon=0.001):
        """
        将前端传入的视觉提示转换为模型输入格式
        :param prompts: 视觉提示字典，可包含 points、boxes、mask 等字段
        :param width: 图像宽度
        :param height: 图像高度
        :return: 字典，包含 input_points, input_labels, input_boxes, input_masks, serialized_prompts
        """
        points = prompts.get("points") or []
        boxes = prompts.get("boxes") or []
        mask = prompts.get("mask")

        derived_points = []
        derived_boxes = []
        if mask is not None:
            derived_points, derived_boxes = self.derive_prompts_from_mask(mask, epsilon=epsilon)

        merged_points = points + derived_points
        merged_boxes = boxes + derived_boxes
        input_points, input_labels = self.format_points(merged_points)
        input_boxes = self.format_boxes(merged_boxes)
        input_masks = None if mask is None else [mask.astype(np.uint8)]

        return {
            "input_points": input_points,
            "input_labels": input_labels,
            "input_boxes": input_boxes,
            "input_masks": input_masks,
            "serialized_prompts": {
                "points": merged_points,
                "boxes": merged_boxes,
                "has_mask": mask is not None,
            },
        }

    def format_points(self, points):
        """
        格式化点坐标列表为模型输入格式
        :param points: 点坐标列表，如 [{"x": 100, "y": 200, "label": 1}, ...]
        :return: (input_points, input_labels) 元组，格式分别为 [[[x1,y1], ...]] 和 [[[label1], ...]]；无点时返回 (None, None)
        """
        if not points:
            return None, None
        coords = []
        labels = []
        for point in points:
            coords.append([float(point["x"]), float(point["y"])])
            labels.append(int(point.get("label", 1)))
        return [[coords]], [[labels]]

    def format_boxes(self, boxes):
        """
        格式化边界框坐标，确保 x1 < x2, y1 < y2
        :param boxes: 原始边界框坐标,如 [{"x1": 10, "y1": 20, "x2": 30, "y2": 40}]
        :return: 格式化后的边界框坐标，如 [[10, 20, 30, 40]]
        """
        if not boxes:
            return None
        formatted = []
        for box in boxes:
            x1 = float(box["x1"])
            y1 = float(box["y1"])
            x2 = float(box["x2"])
            y2 = float(box["y2"])
            formatted.append([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)])
        return [formatted]

    def derive_prompts_from_mask(self, mask: np.ndarray, epsilon=0.001):
        """
        从掩码中自动推导点提示和框提示
        :param mask: 二值掩码 np.ndarray
        :return: (derived_points, derived_boxes) 元组，points 如 [{"x": 100, "y": 200, "label": 1}]，boxes 如 [{"x1": 10, "y1": 20, "x2": 30, "y2": 40}]
        """
        mask = (mask > 0).astype(np.uint8)
        ys, xs = np.where(mask > 0)
        if len(xs) == 0:
            return [], []
        x1, x2 = int(xs.min()), int(xs.max())
        y1, y2 = int(ys.min()), int(ys.max())
        cx = int(xs.mean())
        cy = int(ys.mean())
        points = [{"x": cx, "y": cy, "label": 1}]
        contour_list = self.mask_to_contours(mask, epsilon=epsilon)
        if contour_list:
            contour = contour_list[0]["points"]
            step = max(1, len(contour) // 4)
            for idx in range(0, len(contour), step):
                px, py = contour[idx]
                points.append({"x": int(px), "y": int(py), "label": 1})
                if len(points) >= 5:
                    break
        boxes = [{"x1": x1, "y1": y1, "x2": x2, "y2": y2, "label": 1}]
        return points, boxes

    def get_image_embeddings_cache(self, cache_key):
        """
        获取图像 embeddings 缓存
        :param cache_key: 图像缓存键
        :return: 缓存字典，包含 image_embeddings 和 original_sizes；未命中时返回 None
        """
        if not cache_key:
            return None
        with self._image_embeddings_cache_lock:
            cache_entry = self._image_embeddings_cache.get(cache_key)
            if cache_entry is None:
                return None
            self._image_embeddings_cache.move_to_end(cache_key)
            return {
                "image_embeddings": cache_entry["image_embeddings"],
                "original_sizes": cache_entry["original_sizes"],
            }

    def set_image_embeddings_cache(self, cache_key, image_embeddings, original_sizes):
        """
        写入图像 embeddings 缓存，采用 LRU 淘汰策略
        :param cache_key: 图像缓存键
        :param image_embeddings: 模型编码得到的图像特征
        :param original_sizes: 原始图像尺寸张量
        """
        if not cache_key:
            return
        if isinstance(image_embeddings, list):
            image_embeddings = [e.detach().cpu() for e in image_embeddings]
        cache_entry = {
            "image_embeddings": image_embeddings,
            "original_sizes": original_sizes.detach().cpu(),
            "updated_at": time.time(),
        }
        with self._image_embeddings_cache_lock:
            self._image_embeddings_cache[cache_key] = cache_entry
            self._image_embeddings_cache.move_to_end(cache_key)
            while len(self._image_embeddings_cache) > self.max_image_embeddings_cache:
                self._image_embeddings_cache.popitem(last=False)

    def clear_image_embeddings_cache(self):
        """
        清空图像 embeddings 缓存
        :return: 被清理的缓存条目数量
        """
        with self._image_embeddings_cache_lock:
            cleared_count = len(self._image_embeddings_cache)
            self._image_embeddings_cache.clear()
        return cleared_count

    def get_image_embeddings_cache_size(self):
        """
        获取当前图像 embeddings 缓存数量
        :return: 当前缓存条目数量
        """
        with self._image_embeddings_cache_lock:
            return len(self._image_embeddings_cache)

    def serialize_frame_objects(self, masks, epsilon=0.001):
        """
        将掩码序列化为前端可用的目标对象列表
        :param masks: 预测掩码，可以是 torch.Tensor 或 np.ndarray
        :return: 目标对象列表，每项包含 obj_id, bbox, area, contours
        """
        if isinstance(masks, torch.Tensor):
            masks = masks.detach().cpu().numpy()
        masks = self.normalize_masks(masks)
        objects = []
        for obj_idx, mask in enumerate(masks, start=1):
            binary_mask = (mask > 0).astype(np.uint8)
            if binary_mask.sum() == 0:
                continue
            ys, xs = np.where(binary_mask > 0)
            contour_list = self.mask_to_contours(binary_mask, epsilon=epsilon)
            objects.append(
                {
                    "obj_id": obj_idx,
                    "bbox": [
                        int(xs.min()),
                        int(ys.min()),
                        int(xs.max()),
                        int(ys.max()),
                    ],
                    "area": int(binary_mask.sum()),
                    "contours": [item["points"] for item in contour_list],
                }
            )
        return objects

    def normalize_masks(self, masks):
        """
        将各种形状的掩码归一化为标准 3 维格式 (N, H, W)
        :param masks: 原始掩码，支持 np.ndarray 或 torch.Tensor
        :return: 归一化后的掩码 np.ndarray, shape (N, H, W)
        """
        masks = np.asarray(masks)
        if masks.ndim < 2:
            return np.zeros((0, 0, 0), dtype=np.uint8)
        if masks.ndim == 2:
            return masks[np.newaxis, ...]
        while masks.ndim > 3 and masks.shape[0] == 1:
            masks = masks[0]
        while masks.ndim > 3 and masks.shape[1] == 1:
            masks = masks[:, 0]
        if masks.ndim == 2:
            masks = masks[np.newaxis, ...]
        if masks.ndim > 3:
            masks = masks.reshape((-1,) + tuple(masks.shape[-2:]))
        return masks

    def mask_to_contours(self, mask: np.ndarray, epsilon=0.001, min_area=0, max_nums=1):
        """
        从二值掩码中提取轮廓，按面积降序排列
        :param mask: 二值掩码 np.ndarray
        :param epsilon: 轮廓近似精度，默认 0.001
        :param min_area: 最小面积阈值，默认 0，小于此值的轮廓将被过滤
        :param max_nums: 最大轮廓数量，默认 1，超过此数量的轮廓将被截断排序
        :return: 轮廓列表，每项包含 {"area": int, "points": [[x,y], ...]}
        """
        binary = ((mask > 0).astype(np.uint8)) * 255
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        results = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_area:
                continue
            eps = epsilon * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, eps, True)
            points = approx.reshape(-1, 2).astype(int).tolist()
            if len(points) >= 3:
                results.append({"area": int(area), "points": points})
        results.sort(key=lambda item: item["area"], reverse=True)
        if max_nums > 0: results = results[:min(max_nums, len(results))]
        return results

    def cleanup_video_sessions(self, max_idle_seconds=None):
        """
        清理超时或超出数量限制的视频会话
        :param max_idle_seconds: 最大空闲时间（秒），默认使用 video_session_ttl（300秒）
        """
        max_idle_seconds = max_idle_seconds or self.video_session_ttl
        now = time.time()
        expired = []
        with self._video_sessions_lock:
            for session_id, data in self._video_sessions.items():
                if now - data["updated_at"] > max_idle_seconds:
                    expired.append(session_id)
            if len(self._video_sessions) - len(expired) > self.max_video_sessions:
                active = sorted(
                    (
                        (session_id, data["updated_at"])
                        for session_id, data in self._video_sessions.items()
                        if session_id not in expired
                    ),
                    key=lambda item: item[1],
                )
                overflow = len(self._video_sessions) - len(expired) - self.max_video_sessions
                expired.extend(session_id for session_id, _ in active[:overflow])
        for session_id in expired:
            self.close_video_session(session_id)

    def get_video_session(self, session_id):
        """
        获取并更新视频会话数据
        :param session_id: 会话唯一标识字符串
        :return: 会话数据字典，包含 session, width, height, next_frame_idx, updated_at
        :raises ValueError: 会话不存在或已失效时
        """
        with self._video_sessions_lock:
            session_data = self._video_sessions.get(session_id)
            if session_data is None:
                raise ValueError("视频会话不存在或已失效，请重新开始跟踪")
            session_data["updated_at"] = time.time()
            return session_data

    def _update_video_session(self, session_id, **kwargs):
        """
        更新视频会话的指定字段
        :param session_id: 会话唯一标识字符串
        :param kwargs: 需要更新的键值对，如 next_frame_idx=10
        """
        with self._video_sessions_lock:
            session_data = self._video_sessions.get(session_id)
            if session_data is None:
                return
            session_data.update(kwargs)
            session_data["updated_at"] = time.time()

    def close_video_session(self, session_id):
        """
        关闭并清理视频会话资源
        :param session_id: 会话唯一标识字符串
        :return: True 表示成功关闭，False 表示会话不存在
        """
        with self._video_sessions_lock:
            session_data = self._video_sessions.pop(session_id, None)
        if session_data is None:
            return False
        inference_session = session_data.get("session")
        if inference_session is not None:
            inference_session.reset_inference_session()
            inference_session.processed_frames = None
        return True

    def close_all_video_sessions(self):
        """
        关闭当前所有视频会话
        :return: 关闭的会话数量
        """
        with self._video_sessions_lock:
            session_ids = list(self._video_sessions.keys())
        closed_count = 0
        for session_id in session_ids:
            if self.close_video_session(session_id):
                closed_count += 1
        return closed_count

    def release(self):
        """
        释放模型与缓存资源，便于在不同 SAM 后端之间切换
        """
        self.close_all_video_sessions()
        self.clear_image_embeddings_cache()
        self._image_model = None
        self._image_processor = None
        self._video_model = None
        self._video_processor = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
