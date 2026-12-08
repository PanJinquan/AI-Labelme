import os
import threading
from pathlib import Path
from typing import Dict, List, Optional

from config import config
from services.sam2_engine import get_available_models as get_sam2_available_models
from services.sam2_engine import get_sam_engine
from services.sam3_engine import Pipeline as Sam3Pipeline

sam3_model_name = "facebook/sam3"
sam3_model_type = "segment_anything_3"
sam3_model_path = os.path.join(config.root, 'data/models/facebook/sam3')
if not os.path.exists(sam3_model_path):
    config.logger.warning(f"模型文件不存在: {sam3_model_path}，SAM3 功能将不可用，请将模型文件放置到该路径")


def _build_sam3_model_card() -> Optional[Dict]:
    model_path = Path(sam3_model_path)
    if not model_path.exists():
        return None
    return {
        "name": sam3_model_name,
        "display_name": "SAM3",
        "provider": "facebook",
        "type": sam3_model_type,
        "family": "sam3",
        "api_mode": "stream",
        "supports_image": True,
        "supports_video": True,
        "description": f"SAM3 图像分割 + 视频流式跟踪",
    }


def get_available_models() -> List[Dict]:
    models = []
    sam3_card = _build_sam3_model_card()
    if sam3_card:
        models.append(sam3_card)
    for item in get_sam2_available_models():
        models.append({
            **item,
            "family": "sam2",
            "api_mode": "stream",
            "supports_image": True,
            "supports_video": True,
            "description": "SAM2 图像分割 + 视频流式跟踪",
        })

    return models


class SAMRuntimeManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._active_family: Optional[str] = None
        self._active_model_name: Optional[str] = None
        self._active_model_type: Optional[str] = None
        self._sam3_pipeline: Optional[Sam3Pipeline] = None

    @property
    def is_loaded(self) -> bool:
        return bool(self._active_family and self._active_model_name)

    @property
    def model_family(self) -> Optional[str]:
        return self._active_family

    @property
    def model_name(self) -> Optional[str]:
        return self._active_model_name

    @property
    def model_type(self) -> Optional[str]:
        return self._active_model_type

    def get_status(self) -> Dict:
        return {
            "loaded": self.is_loaded,
            "model_name": self.model_name,
            "model_type": self.model_type,
            "model_family": self.model_family,
        }

    def _ensure_sam3_pipeline(self) -> Sam3Pipeline:
        if self._sam3_pipeline is None:
            self._sam3_pipeline = Sam3Pipeline(model_file=sam3_model_path, device=config.device, use_half=config.use_half)
        return self._sam3_pipeline

    def get_sam3_pipeline(self) -> Sam3Pipeline:
        with self._lock:
            pipeline = self._ensure_sam3_pipeline()
        return pipeline

    def init_model(self, model_name: str) -> Dict:
        print("init_model:", model_name)
        with self._lock:
            if model_name == sam3_model_name:
                get_sam_engine().release()
                pipeline = self._ensure_sam3_pipeline()
                self._active_family = "sam3"
                self._active_model_name = sam3_model_name
                self._active_model_type = sam3_model_type
                return {
                    "model_name": self._active_model_name,
                    "model_type": self._active_model_type,
                    "model_family": self._active_family,
                    "device": pipeline.device,
                }

            if model_name not in {item["name"] for item in get_sam2_available_models()}:
                raise ValueError(f"模型 {model_name} 未找到")

            if self._sam3_pipeline is not None:
                self._sam3_pipeline.release()
            engine = get_sam_engine()
            engine.load_model(model_name)
            self._active_family = "sam2"
            self._active_model_name = engine.model_name
            self._active_model_type = engine.model_type
            return {
                "model_name": self._active_model_name,
                "model_type": self._active_model_type,
                "model_family": self._active_family,
            }

    def release(self) -> None:
        with self._lock:
            if self._active_family == "sam2":
                get_sam_engine().release()
            elif self._active_family == "sam3" and self._sam3_pipeline is not None:
                self._sam3_pipeline.release()
            self._active_family = None
            self._active_model_name = None
            self._active_model_type = None


_manager: Optional[SAMRuntimeManager] = None
_manager_lock = threading.Lock()


def get_sam_manager() -> SAMRuntimeManager:
    global _manager
    with _manager_lock:
        if _manager is None:
            _manager = SAMRuntimeManager()
        return _manager
