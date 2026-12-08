# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail : 
# @Date   : 2026-05-27 17:44:45
# @Brief  :
# --------------------------------------------------------
"""
import os
from pybaseutils import log
from utils import helpers, log

logger = log.logger

version = "0.0.1"
root = os.path.dirname(os.path.dirname(__file__))
image_dir = os.path.join(root, "data", "image")
db_dir = os.path.join(root, "data", "sqlite")
db_file = os.path.join(db_dir, "vqa_label.db")

os.makedirs(db_dir, exist_ok=True)
os.makedirs(image_dir, exist_ok=True)

device = helpers.get_device()  # auto,cpu,cuda,rk3588
use_half = helpers.get_bool_env('USE_HALF', default=device.startswith('cuda'))
