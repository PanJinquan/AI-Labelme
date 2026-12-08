import gc
import yaml
import time
import threading
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from collections import OrderedDict

import cv2
import numpy as np
import onnxruntime as ort

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "data" / "models"


def _load_yaml_configs() -> List[Dict]:
    configs = []
    for yaml_file in sorted(MODELS_DIR.glob("*.yaml")):
        try:
            with open(yaml_file, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
                config["_config_file"] = str(yaml_file)
                configs.append(config)
        except Exception:
            continue
    return configs


def get_available_models() -> List[Dict]:
    models = []
    for config in _load_yaml_configs():
        encoder_path = MODELS_DIR / config.get("encoder_model_path", "")
        decoder_path = MODELS_DIR / config.get("decoder_model_path", "")
        if encoder_path.exists() and decoder_path.exists():
            models.append({
                "type": config.get("type", ""),
                "name": config.get("name", ""),
                "display_name": config.get("display_name", ""),
                "provider": config.get("provider", ""),
            })
    return models


def get_model_config_by_name(name: str) -> Optional[Dict]:
    for config in _load_yaml_configs():
        if config.get("name") == name:
            return config
    return None


class LRUCache:
    def __init__(self, capacity: int = 10):
        self.cache: OrderedDict = OrderedDict()
        self.capacity = capacity
        self.lock = threading.Lock()

    def get(self, key: str):
        with self.lock:
            if key not in self.cache:
                return None
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key: str, value):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)

    def clear(self):
        with self.lock:
            self.cache.clear()

    def __contains__(self, key):
        with self.lock:
            return key in self.cache


class SAMEngine:
    def __init__(self, use_gpu=True, device_id=0, ):
        self.use_gpu = use_gpu
        self.device_id = device_id
        self._model_type: Optional[str] = None
        self._model_name: Optional[str] = None
        self._encoder_session: Optional[ort.InferenceSession] = None
        self._decoder_session: Optional[ort.InferenceSession] = None
        self._config: Dict = {}
        self._embedding_cache = LRUCache(10)
        self._current_embedding: Optional[Dict] = None
        self._current_filename: Optional[str] = None
        self._video_sessions: Dict[str, Dict[str, Any]] = {}
        self._video_sessions_lock = threading.Lock()
        self.video_session_ttl = 300
        self.max_video_sessions = 8

    @property
    def is_loaded(self) -> bool:
        return self._encoder_session is not None and self._decoder_session is not None

    @property
    def model_type(self) -> Optional[str]:
        return self._model_type

    @property
    def model_name(self) -> Optional[str]:
        return self._model_name

    def load_model(self, model_name: str) -> None:
        config = get_model_config_by_name(model_name)
        if config is None:
            raise ValueError(f"模型 {model_name} 未找到")

        encoder_path = MODELS_DIR / config["encoder_model_path"]
        decoder_path = MODELS_DIR / config["decoder_model_path"]

        if not encoder_path.exists():
            raise FileNotFoundError(f"编码器模型文件不存在: {encoder_path}")
        if not decoder_path.exists():
            raise FileNotFoundError(f"解码器模型文件不存在: {decoder_path}")

        self.release()

        self.providers = ort.get_available_providers()
        if self.use_gpu:
            self.providers = [('CUDAExecutionProvider', {'device_id': self.device_id}), 'CPUExecutionProvider']
        else:
            self.providers = ['CPUExecutionProvider']
        print("providers:".format(self.providers))

        sess_options = ort.SessionOptions()
        sess_options.log_severity_level = 3

        self._encoder_session = ort.InferenceSession(encoder_path, providers=self.providers, sess_options=sess_options)
        self._decoder_session = ort.InferenceSession(decoder_path, providers=self.providers, sess_options=sess_options)
        self._config = config
        self._model_type = config.get("type", "")
        self._model_name = model_name
        self._embedding_cache.clear()
        self._current_embedding = None
        self._current_filename = None

        print(f"[SAM] 模型已加载: {config.get('display_name', model_name)} (类型: {self._model_type})")

    def release(self):
        self.close_all_video_sessions()
        if self._encoder_session is not None:
            del self._encoder_session
            self._encoder_session = None
        if self._decoder_session is not None:
            del self._decoder_session
            self._decoder_session = None
        self._embedding_cache.clear()
        self._current_embedding = None
        self._current_filename = None
        gc.collect()
        print("[SAM] 模型已释放")

    def encode(self, image: str | np.ndarray) -> Dict:
        if not self.is_loaded:
            raise RuntimeError("模型未加载")
        if isinstance(image, str):
            cache_key = image
            cached = self._embedding_cache.get(cache_key)
            if cached is not None:
                self._current_embedding = cached
                self._current_filename = image
                return cached
            cv_image = cv2.imread(image)
        else:
            cache_key = ""
            cv_image = image
        if cv_image is None:
            raise FileNotFoundError(f"无法读取图片: {image}")
        cv_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)

        if self._model_type in ("sam_hq", "segment_anything"):
            embedding = self._encode_sam(cv_image)
        elif self._model_type == "segment_anything_2":
            embedding = self._encode_sam2(cv_image)
        else:
            raise ValueError(f"不支持的模型类型: {self._model_type}")

        if cache_key: self._embedding_cache.put(cache_key, embedding)
        self._current_embedding = embedding
        self._current_filename = cache_key
        return embedding

    def _encode_sam(self, cv_image: np.ndarray) -> Dict:
        input_size = self._config.get("input_size", 1024)
        max_width = self._config.get("max_width", 1024)
        max_height = self._config.get("max_height", 682)
        target_input_size = (max_height, max_width)

        original_size = cv_image.shape[:2]

        scale_x = target_input_size[1] / cv_image.shape[1]
        scale_y = target_input_size[0] / cv_image.shape[0]
        scale = min(scale_x, scale_y)

        transform_matrix = np.array([
            [scale, 0, 0],
            [0, scale, 0],
            [0, 0, 1],
        ], dtype=np.float32)

        processed = cv2.warpAffine(
            cv_image,
            transform_matrix[:2],
            (target_input_size[1], target_input_size[0]),
            flags=cv2.INTER_LINEAR,
        ).astype(np.float32)

        encoder_input_name = self._encoder_session.get_inputs()[0].name
        outputs = self._encoder_session.run(None, {encoder_input_name: processed})

        if self._model_type == "sam_hq":
            image_embeddings = outputs[0]
            interm_embeddings = np.stack(outputs[1:])
            return {
                "image_embeddings": image_embeddings,
                "interm_embeddings": interm_embeddings,
                "original_size": original_size,
                "transform_matrix": transform_matrix,
                "input_size": target_input_size,
            }
        else:
            image_embeddings = outputs[0]
            return {
                "image_embeddings": image_embeddings,
                "original_size": original_size,
                "transform_matrix": transform_matrix,
                "input_size": target_input_size,
            }

    def _encode_sam2(self, cv_image: np.ndarray) -> Dict:
        original_size = cv_image.shape[:2]

        encoder_input_shape = self._encoder_session.get_inputs()[0].shape
        encoder_h, encoder_w = encoder_input_shape[2], encoder_input_shape[3]

        input_img = cv2.resize(cv_image, (encoder_w, encoder_h))
        mean = np.array([0.485, 0.456, 0.406])
        std = np.array([0.229, 0.224, 0.225])
        input_img = (input_img / 255.0 - mean) / std
        input_img = input_img.transpose(2, 0, 1)
        input_tensor = input_img[np.newaxis, :, :, :].astype(np.float32)

        encoder_input_name = self._encoder_session.get_inputs()[0].name
        outputs = self._encoder_session.run(None, {encoder_input_name: input_tensor})

        high_res_feats_0, high_res_feats_1, image_embed = outputs[0], outputs[1], outputs[2]

        return {
            "high_res_feats_0": high_res_feats_0,
            "high_res_feats_1": high_res_feats_1,
            "image_embeddings": image_embed,
            "original_size": original_size,
            "encoder_size": (encoder_h, encoder_w),
        }

    def decode(self, embedding: Dict, points: List[Dict], pre_mask: np.ndarray = None) -> np.ndarray:
        if not self.is_loaded:
            raise RuntimeError("模型未加载")
        if self._model_type in ("sam_hq", "segment_anything"):
            return self._decode_sam(embedding, points, pre_mask)
        elif self._model_type == "segment_anything_2":
            return self._decode_sam2(embedding, points, pre_mask)
        else:
            raise ValueError(f"不支持的模型类型: {self._model_type}")

    def _get_input_points(self, points: List[Dict]) -> Tuple[np.ndarray, np.ndarray]:
        coords = []
        labels = []
        for mark in points:
            if "type" in mark:
                if mark["type"] == "point":
                    coords.append(mark["data"])
                    labels.append(mark["label"])
                elif mark["type"] == "rectangle":
                    coords.append([mark["data"][0], mark["data"][1]])
                    coords.append([mark["data"][2], mark["data"][3]])
                    labels.append(2)
                    labels.append(3)
            else:
                coords.append([mark["x"], mark["y"]])
                labels.append(mark.get("label", 1))
        return np.array(coords, dtype=np.float32), np.array(labels, dtype=np.float32)

    def _decode_sam(self, embedding: Dict, points: List[Dict], masks: np.ndarray = None) -> np.ndarray:
        target_size = self._config.get("input_size", 1024)
        input_size = embedding["input_size"]
        original_size = embedding["original_size"]
        transform_matrix = embedding["transform_matrix"]
        image_embeddings = embedding["image_embeddings"]

        input_points, input_labels = self._get_input_points(points)

        if len(input_points) == 0:
            raise ValueError("至少需要一个点或矩形")

        onnx_coord = np.concatenate(
            [input_points, np.array([[0.0, 0.0]], dtype=np.float32)], axis=0
        )[None, :, :]
        onnx_label = np.concatenate(
            [input_labels, np.array([-1], dtype=np.float32)], axis=0
        )[None, :].astype(np.float32)

        old_h, old_w = input_size
        new_h, new_w = self._get_preprocess_shape(old_h, old_w, target_size)
        onnx_coord = onnx_coord.astype(np.float32)
        onnx_coord[..., 0] = onnx_coord[..., 0] * (new_w / old_w)
        onnx_coord[..., 1] = onnx_coord[..., 1] * (new_h / old_h)

        onnx_coord = np.concatenate([
            onnx_coord,
            np.ones((1, onnx_coord.shape[1], 1), dtype=np.float32),
        ], axis=2)
        onnx_coord = np.matmul(onnx_coord, transform_matrix.T)
        onnx_coord = onnx_coord[:, :, :2].astype(np.float32)

        onnx_mask_input = np.zeros((1, 1, 256, 256), dtype=np.float32)
        onnx_has_mask_input = np.zeros(1, dtype=np.float32)

        decoder_inputs = {
            "image_embeddings": image_embeddings,
            "point_coords": onnx_coord,
            "point_labels": onnx_label,
            "mask_input": onnx_mask_input,
            "has_mask_input": onnx_has_mask_input,
            "orig_im_size": np.array(input_size, dtype=np.float32),
        }

        if self._model_type == "sam_hq":
            decoder_inputs["interm_embeddings"] = embedding["interm_embeddings"]

        masks, _, _ = self._decoder_session.run(None, decoder_inputs)

        inv_transform = np.linalg.inv(transform_matrix)
        output_masks = []
        for batch in range(masks.shape[0]):
            batch_masks = []
            for mask_id in range(masks.shape[1]):
                mask = masks[batch, mask_id]
                mask = cv2.warpAffine(
                    mask,
                    inv_transform[:2],
                    (original_size[1], original_size[0]),
                    flags=cv2.INTER_LINEAR,
                )
                batch_masks.append(mask)
            output_masks.append(batch_masks)
        return np.array(output_masks)

    def _decode_sam2(self, embedding: Dict, points: List[Dict], pre_mask: np.ndarray = None) -> np.ndarray:
        original_size = embedding["original_size"]
        encoder_size = embedding["encoder_size"]
        image_embed = embedding["image_embeddings"]
        high_res_feats_0 = embedding["high_res_feats_0"]
        high_res_feats_1 = embedding["high_res_feats_1"]

        input_points, input_labels = self._get_input_points(points)

        scale_factor = 4
        mask_h = encoder_size[0] // scale_factor
        mask_w = encoder_size[1] // scale_factor

        if pre_mask is not None:
            # 将上一帧 mask (original_size) 缩放到 decoder 期望的低分辨率 mask 输入
            prev = pre_mask.astype(np.float32)
            if prev.shape != encoder_size:
                prev = cv2.resize(prev, (encoder_size[1], encoder_size[0]))
            mask_input = cv2.resize(prev, (mask_w, mask_h))
            mask_input = mask_input[np.newaxis, np.newaxis, :, :].astype(np.float32)
            has_mask_input = np.array([1], dtype=np.float32)
        else:
            mask_input = np.zeros((1, 1, mask_h, mask_w), dtype=np.float32)
            has_mask_input = np.array([0], dtype=np.float32)

        # 当提供了 previous_mask 但没有点时，至少需要一个提示点
        if len(input_points) == 0 and pre_mask is not None:
            # 用 mask 质心作为默认正样本点
            ys, xs = np.where(pre_mask > 0.5)
            if len(ys) > 0:
                cx, cy = float(np.mean(xs)), float(np.mean(ys))
                input_points = np.array([[cx, cy]], dtype=np.float32)
                input_labels = np.array([1], dtype=np.float32)

        if len(input_points) == 0:
            raise ValueError("至少需要一个点或矩形")

        point_coords = input_points.copy()
        point_coords[:, 0] = point_coords[:, 0] / original_size[1] * encoder_size[1]
        point_coords[:, 1] = point_coords[:, 1] / original_size[0] * encoder_size[0]
        point_coords = point_coords[np.newaxis, :, :].astype(np.float32)
        point_labels = input_labels[np.newaxis, :].astype(np.float32)

        decoder_input_names = [
            inp.name for inp in self._decoder_session.get_inputs()
        ]
        decoder_inputs = {
            decoder_input_names[0]: image_embed,
            decoder_input_names[1]: high_res_feats_0,
            decoder_input_names[2]: high_res_feats_1,
            decoder_input_names[3]: point_coords,
            decoder_input_names[4]: point_labels,
            decoder_input_names[5]: mask_input,
            decoder_input_names[6]: has_mask_input,
        }

        outputs = self._decoder_session.run(None, decoder_inputs)
        scores = outputs[1].squeeze()
        masks = outputs[0][0]

        best_mask = masks[np.argmax(scores)]
        best_mask = cv2.resize(
            best_mask, (original_size[1], original_size[0])
        )
        return np.array([[best_mask]])

    @staticmethod
    def _get_preprocess_shape(oldh: int, oldw: int, long_side_length: int) -> Tuple[int, int]:
        scale = long_side_length * 1.0 / max(oldh, oldw)
        newh = int(oldh * scale + 0.5)
        neww = int(oldw * scale + 0.5)
        return (newh, neww)

    def mask_to_polygons(self, masks: np.ndarray, epsilon = 0.001, min_area=0, max_nums=1) -> List[List[List[float]]]:
        """
        从二值掩码中提取轮廓，按面积降序排列
        :param masks: 二值掩码 np.ndarray
        :param epsilon: 轮廓近似精度，默认 0.001
        :param min_area: 最小面积阈值，默认 0，小于此值的轮廓将被过滤
        :param max_nums: 最大轮廓数量，默认 1，超过此数量的轮廓将被截断排序
        :return: 轮廓列表，每项包含 {"area": int, "points": [[x,y], ...]}
        """
        if len(masks.shape) == 4:
            mask = masks[0][0]
        else:
            mask = masks[0]
        binary = np.where(mask > 0.0, np.uint8(255), np.uint8(0))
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
        if max_nums>0: results = results[:min(max_nums, len(results))]
        polygons = [item["points"] for item in results]
        return polygons

    def predict(self, image_path: str, points: List[Dict], pre_mask=None, epsilon: float = 0.001) -> Dict:
        embedding = self.encode(image_path)
        masks = self.decode(embedding, points, pre_mask=pre_mask)
        polygons = self.mask_to_polygons(masks, epsilon=epsilon)
        original_size = embedding["original_size"]
        # labels = ["label"] * len(polygons)
        labels = []
        return {
            "polygons": polygons,
            "labels": labels,
            "image_width": original_size[1],
            "image_height": original_size[0],
        }

    @staticmethod
    def _get_primary_mask(masks: np.ndarray) -> np.ndarray:
        array = np.asarray(masks)
        if array.ndim == 4:
            return array[0][0].astype(np.float32)
        if array.ndim == 3:
            return array[0].astype(np.float32)
        if array.ndim == 2:
            return array.astype(np.float32)
        raise ValueError("SAM2 跟踪输出掩码格式无效")

    @staticmethod
    def _build_tracking_points_from_mask(mask: np.ndarray) -> List[Dict]:
        ys, xs = np.where(mask > 0.5)
        if len(ys) == 0:
            raise ValueError("上一帧掩码为空，无法继续跟踪")
        cx = float(np.mean(xs))
        cy = float(np.mean(ys))
        return [{"x": cx, "y": cy, "label": 1}]

    def _serialize_video_response(self, session_id: str, frame_index: int, original_size: Tuple[int, int],
                                  polygons: List[List[List[float]]], timing: Optional[Dict] = None) -> Dict:
        return {
            "mode": "video_stream",
            "backend": "sam2",
            "session_id": session_id,
            "frame_index": frame_index,
            "width": original_size[1],
            "height": original_size[0],
            "image_width": original_size[1],
            "image_height": original_size[0],
            "polygons": polygons,
            "timing": timing or {},
        }

    def cleanup_video_sessions(self, max_idle_seconds: Optional[int] = None):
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

    def get_video_session(self, session_id: str) -> Dict[str, Any]:
        with self._video_sessions_lock:
            session = self._video_sessions.get(session_id)
            if session is None:
                raise ValueError("视频会话不存在或已失效，请重新开始跟踪")
            session["updated_at"] = time.time()
            return session

    def close_video_session(self, session_id: str) -> bool:
        with self._video_sessions_lock:
            session = self._video_sessions.pop(session_id, None)
        return session is not None

    def close_all_video_sessions(self) -> int:
        with self._video_sessions_lock:
            session_ids = list(self._video_sessions.keys())
        closed_count = 0
        for session_id in session_ids:
            if self.close_video_session(session_id):
                closed_count += 1
        return closed_count

    def start_video_session(self, session_id: str, image: str | np.ndarray, points: List[Dict],
                            epsilon: float = 0.001) -> Dict:
        self.cleanup_video_sessions()
        if not points:
            raise ValueError("请至少提供一个点或矩形提示")

        t0 = time.time()
        embedding = self.encode(image)
        t1 = time.time()
        masks = self.decode(embedding, points, pre_mask=None)
        t2 = time.time()
        polygons = self.mask_to_polygons(masks, epsilon=epsilon)
        t3 = time.time()

        prev_mask = self._get_primary_mask(masks)
        original_size = embedding["original_size"]
        with self._video_sessions_lock:
            self._video_sessions[session_id] = {
                "prev_mask": prev_mask,
                "frame_index": 0,
                "original_size": original_size,
                "updated_at": time.time(),
            }

        timing = {
            "encode_ms": round((t1 - t0) * 1000),
            "decode_ms": round((t2 - t1) * 1000),
            "postprocess_ms": round((t3 - t2) * 1000),
            "total_ms": round((t3 - t0) * 1000),
        }
        return self._serialize_video_response(session_id, 0, original_size, polygons, timing=timing)

    def infer_video_session_frame(self, session_id: str, image: str | np.ndarray,
                                  epsilon: float = 0.001) -> Dict:
        session = self.get_video_session(session_id)
        prev_mask = session["prev_mask"]

        t0 = time.time()
        embedding = self.encode(image)
        t1 = time.time()
        points = self._build_tracking_points_from_mask(prev_mask)
        masks = self.decode(embedding, points, pre_mask=prev_mask)
        t2 = time.time()
        polygons = self.mask_to_polygons(masks, epsilon=epsilon)
        t3 = time.time()

        current_mask = self._get_primary_mask(masks)
        frame_index = int(session["frame_index"]) + 1
        original_size = embedding["original_size"]
        with self._video_sessions_lock:
            active = self._video_sessions.get(session_id)
            if active is not None:
                active["prev_mask"] = current_mask
                active["frame_index"] = frame_index
                active["original_size"] = original_size
                active["updated_at"] = time.time()

        timing = {
            "encode_ms": round((t1 - t0) * 1000),
            "decode_ms": round((t2 - t1) * 1000),
            "postprocess_ms": round((t3 - t2) * 1000),
            "total_ms": round((t3 - t0) * 1000),
        }
        return self._serialize_video_response(session_id, frame_index, original_size, polygons, timing=timing)


_sam_engine: Optional[SAMEngine] = None
_engine_lock = threading.Lock()


def get_sam_engine() -> SAMEngine:
    global _sam_engine
    with _engine_lock:
        if _sam_engine is None:
            _sam_engine = SAMEngine()
        return _sam_engine
