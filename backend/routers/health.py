# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail :
# @Date   : 2025-05-19 10:51:33
# @Brief  : 健康检测接口
# --------------------------------------------------------
"""
from fastapi import APIRouter

from routers.status import Status, response

router = APIRouter(
    prefix="",
    tags=["health"],
)


@router.get("/health")
async def read_status():
    data = {
        'status': 'healthy',
    }
    return response(data=data)
