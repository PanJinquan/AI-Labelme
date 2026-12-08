# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail :
# @Date   : 2025-05-19 10:51:33
# @Brief  :
# --------------------------------------------------------
"""
from fastapi import APIRouter

from config import config
from routers.status import Status, response

router = APIRouter(
    prefix="",
    tags=["version"],
)


@router.get("/version")
async def read_version():
    data = {
        'version': config.version,
    }
    return response(data=data)
