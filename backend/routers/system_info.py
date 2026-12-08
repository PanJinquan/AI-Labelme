# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail :
# @Date   : 2026-07-09
# @Brief  : 后端服务器系统信息接口
# --------------------------------------------------------
"""
import platform
import shutil
import os
import re
import subprocess
from fastapi import APIRouter

try:
    import psutil

    _HAS_PSUTIL = True
except ImportError:
    _HAS_PSUTIL = False

try:
    import pynvml

    _HAS_PYNVML = True
except ImportError:
    _HAS_PYNVML = False

from utils.response import success, error

router = APIRouter(redirect_slashes=False)


def _get_cpu_model():
    """从 /proc/cpuinfo 获取 CPU 型号"""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "-"


def _parse_dmidecode_memory(output):
    """从 dmidecode 输出中解析内存 Part Number"""
    parts = []
    for line in output.split("\n"):
        line_stripped = line.strip()
        if line_stripped.startswith("Part Number:"):
            val = line_stripped.split(":", 1)[1].strip()
            if val and val not in ("Unknown", "[Empty]", "Not Specified"):
                parts.append(val)
    return parts


def _get_memory_model():
    """尝试通过 dmidecode 获取内存条型号，降级到 /sys 或容量描述"""
    # 方法1: dmidecode（需要 root，某些内核配置下普通用户可读）
    for cmd in (
        ["dmidecode", "-t", "memory"],
        ["sudo", "-n", "dmidecode", "-t", "memory"],
    ):
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=5,
            )
            if result.returncode == 0:
                parts = _parse_dmidecode_memory(result.stdout)
                if parts:
                    return ", ".join(parts)
        except Exception:
            continue

    # 方法2: 尝试从 sysfs DMI 获取内存设备数量 / 基本信息
    try:
        dmi_dir = "/sys/devices/virtual/dmi/id"
        if os.path.isdir(dmi_dir):
            # 读取产品名称作为间接参考
            for fname in ("product_name", "board_name"):
                fpath = os.path.join(dmi_dir, fname)
                if os.path.isfile(fpath):
                    with open(fpath) as f:
                        val = f.read().strip()
                        if val and val != "System Product Name":
                            return val
    except Exception:
        pass

    return "-"


def _get_root_device_name():
    """从 /proc/mounts 获取根分区对应的磁盘设备名（去掉分区号）"""
    try:
        with open("/proc/mounts") as f:
            for line in f:
                parts = line.split()
                if parts[1] == "/":
                    dev_path = parts[0]  # e.g. /dev/sda1 or /dev/nvme0n1p1
                    dev_name = os.path.basename(dev_path)
                    # 去掉尾部分区号: sda1→sda, nvme0n1p1→nvme0n1
                    return re.sub(r"p?\d+$", "", dev_name)
    except Exception:
        pass
    return None


def _get_disk_model():
    """从 sysfs 获取根分区磁盘型号"""
    dev_name = _get_root_device_name()
    if dev_name:
        try:
            model_path = f"/sys/block/{dev_name}/device/model"
            with open(model_path) as f:
                return f.read().strip()
        except Exception:
            pass
    return "-"


def _get_size_str(bytes_val):
    """字节转换为可读字符串"""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if bytes_val < 1024:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.2f} PB"


@router.get("/system/info")
def get_system_info():
    """
    获取后端服务器的系统信息：操作系统、CPU、内存、GPU（单卡）、存储空间
    """
    # ---- 操作系统信息 ----
    os_info = {
        "system": platform.system(),
        "node": platform.node(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor() or "-",
    }

    # ---- CPU 信息 ----
    if _HAS_PSUTIL:
        cpu_info = {
            "model": _get_cpu_model(),
            "usage_percent": psutil.cpu_percent(interval=0.3),
            "logical_count": psutil.cpu_count(),
            "physical_count": psutil.cpu_count(logical=False),
        }
    else:
        cpu_info = {
            "model": _get_cpu_model(),
            "usage_percent": 0.0,
            "logical_count": 0,
            "physical_count": 0,
            "note": "psutil 未安装，无法获取 CPU 信息",
        }

    # ---- 内存信息 ----
    if _HAS_PSUTIL:
        mem = psutil.virtual_memory()
        mem_info = {
            "model": _get_memory_model(),
            "total": _get_size_str(mem.total),
            "used": _get_size_str(mem.used),
            "free": _get_size_str(mem.available),
            "usage_percent": mem.percent,
        }
    else:
        mem_info = {
            "model": "-",
            "total": "-",
            "used": "-",
            "free": "-",
            "usage_percent": 0.0,
            "note": "psutil 未安装，无法获取内存信息",
        }

    # ---- GPU 信息（单卡） ----
    if _HAS_PYNVML:
        try:
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            gpu_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode("utf-8")
            gpu_util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu_info = {
                "name": gpu_name,
                "usage_percent": float(gpu_util.gpu),
                "memory_total": _get_size_str(gpu_mem.total),
                "memory_used": _get_size_str(gpu_mem.used),
                "memory_free": _get_size_str(gpu_mem.free),
                "memory_usage_percent": round(gpu_mem.used / gpu_mem.total * 100, 1),
            }
            pynvml.nvmlShutdown()
        except Exception:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
            gpu_info = {
                "name": "-",
                "usage_percent": 0.0,
                "memory_total": "-",
                "memory_used": "-",
                "memory_free": "-",
                "memory_usage_percent": 0.0,
                "note": "GPU 信息获取失败",
            }
    else:
        gpu_info = {
            "name": "-",
            "usage_percent": 0.0,
            "memory_total": "-",
            "memory_used": "-",
            "memory_free": "-",
            "memory_usage_percent": 0.0,
            "note": "pynvml 未安装，无法获取 GPU 信息",
        }

    # ---- 磁盘信息 ----
    try:
        disk_usage = shutil.disk_usage("/")
        disk_info = {
            "model": _get_disk_model(),
            "total": _get_size_str(disk_usage.total),
            "used": _get_size_str(disk_usage.used),
            "free": _get_size_str(disk_usage.free),
            "usage_percent": round(disk_usage.used / disk_usage.total * 100, 1),
        }
    except Exception:
        disk_info = {
            "model": "-",
            "total": "-",
            "used": "-",
            "free": "-",
            "usage_percent": 0.0,
        }

    data = {
        "os": os_info,
        "cpu": cpu_info,
        "memory": mem_info,
        "gpu": gpu_info,
        "disk": disk_info,
    }
    for k, v in data.items():
        print("{:10s}:{}".format(k, v))
    return success(data, "获取系统信息成功")
