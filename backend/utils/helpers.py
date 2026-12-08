import re
import json
import os
import subprocess
import torch
from datetime import datetime


def format_date(dt=None):
    if dt is None:
        dt = datetime.now()
    return dt.strftime("%Y%m%d-%H%M%S")


def repair_file_name_encoding(name):
    original = str(name or "")
    if not original:
        return ""
    try:
        repaired = original.encode("latin1").decode("utf-8")
        if repaired != original and "\ufffd" not in repaired:
            return repaired
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass
    return original


def encode_download_filename(name):
    import urllib.parse
    encoded = urllib.parse.quote(str(name or ""), safe="")
    return (
        encoded
        .replace("'", "%27")
        .replace("(", "%28")
        .replace(")", "%29")
        .replace("*", "%2A")
    )


def build_file_name_candidates(name):
    original = str(name or "")
    repaired = repair_file_name_encoding(original)
    return list(set(filter(bool, [original, repaired])))


def parse_json(value, fallback=None):
    if value is None:
        return fallback
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return fallback


TASK_TYPE_MAP = {
    "image_vqa": "image_vqa",
    "图片VQA标注": "image_vqa",
    "image_det": "image_det",
    "图片目标标注": "image_det",
    "image_cls": "image_cls",
    "图片分类标注": "image_cls",
    "video_vqa": "video_vqa",
    "视频VQA标注": "video_vqa",
    "video_det": "video_det",
    "视频目标标注": "video_det",
    "video_seg": "video_seg",
    "视频分段标注": "video_seg",
    "video_seg_jev": "video_seg_jev",
    "视频分段JEV": "video_seg_jev",
    "视频分段JEV标注": "video_seg_jev",
    "image_jev": "image_jev",
    "图片JEV标注": "image_jev",
    "imageJEV标注": "image_jev",
    "video_jev": "video_jev",
    "视频JEV标注": "video_jev",
    "videoJEV标注": "video_jev",
}


def normalize_task_type(task_type):
    if task_type is None:
        return None
    return TASK_TYPE_MAP.get(str(task_type).strip())


def normalize_member_ids(members):
    if not isinstance(members, list):
        return []
    result = []
    seen = set()
    for m in members:
        if isinstance(m, (int, float)):
            mid = int(m)
        elif isinstance(m, str):
            try:
                mid = int(m)
            except ValueError:
                continue
        elif isinstance(m, dict):
            mid = int(m.get("id", 0)) if m.get("id") else None
            if mid is None:
                continue
        else:
            continue
        if mid > 0 and mid not in seen:
            result.append(mid)
            seen.add(mid)
    return result


def build_file_url(file_path):
    normalized = str(file_path or "").replace("\\", "/")
    return f"/api/annotations/image/{normalized}"


def _parse_frame_rate(value):
    value = str(value or "").strip()
    if not value or value == "0/0":
        return None
    if "/" in value:
        try:
            num, den = value.split("/", 1)
            num = float(num)
            den = float(den)
            if den <= 0:
                return None
            return num / den
        except ValueError:
            return None
    try:
        return float(value)
    except ValueError:
        return None


def probe_video_metadata(file_path):
    """使用 ffprobe 读取视频的真实 fps 与总帧数；失败或缺少 ffprobe 时返回空 dict。"""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration",
                "-show_entries", "format=duration",
                "-of", "json",
                str(file_path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return {}
        data = json.loads(result.stdout or "{}")
        streams = data.get("streams") or []
        if not streams:
            return {}
        stream = streams[0]
        fps = _parse_frame_rate(stream.get("r_frame_rate") or stream.get("avg_frame_rate"))
        total_frames = None
        try:
            total_frames = int(stream.get("nb_frames") or 0) or None
        except (TypeError, ValueError):
            total_frames = None
        if total_frames is None and fps:
            duration = None
            try:
                duration = float(stream.get("duration") or 0) or None
            except (TypeError, ValueError):
                duration = None
            if duration is None:
                try:
                    duration = float((data.get("format") or {}).get("duration") or 0) or None
                except (TypeError, ValueError):
                    duration = None
            if duration:
                total_frames = int(round(duration * fps))
        width = None
        height = None
        try:
            width = int(stream.get("width") or 0) or None
            height = int(stream.get("height") or 0) or None
        except (TypeError, ValueError):
            width = height = None
        return {
            "fps": fps,
            "total_frames": total_frames,
            "codec_name": stream.get("codec_name"),
            "width": width,
            "height": height,
        }
    except (FileNotFoundError, OSError, ValueError, subprocess.SubprocessError, json.JSONDecodeError):
        return {}


# 需要转码为 H.264 才能被主流浏览器解码的视频编码
HEVC_CODECS = {"hevc", "h265"}


def transcode_to_h264(src_path, dst_path):
    """将视频转码为 H.264 (yuv420p) 的 MP4，成功返回 True。"""
    try:
        result = subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(src_path),
                "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
                "-crf", "23", "-preset", "medium",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(dst_path),
            ],
            capture_output=True, text=True, timeout=3600,
        )
        return result.returncode == 0
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return False


def validate_username(username):
    return bool(re.match(r"^[a-zA-Z0-9_]{2,20}$", username or ""))


def validate_name(name):
    return bool(name and 2 <= len(name) <= 20)


def validate_email(email):
    return bool(re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email or ""))


def validate_phone(phone):
    return bool(re.match(r"^\d{11}$", phone or ""))


def validate_password(password):
    return bool(password and 2 <= len(password) <= 20)



def get_bool_env(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def get_device():
    device = os.environ.get('DEVICE', 'auto').strip().lower()
    if device == 'auto':
        return 'cuda' if torch.cuda.is_available() else 'cpu'
    if device == 'cuda' and not torch.cuda.is_available():
        print("检测到 DEVICE=cuda，但当前环境没有可用 GPU，已自动切换到 cpu")
        return 'cpu'
    return device

