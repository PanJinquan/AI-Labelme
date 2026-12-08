# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail : 
# @Date   : 2025-05-19 10:51:33
# @Brief  :
# --------------------------------------------------------
"""
from typing import Dict
from enum import IntEnum


class Status(IntEnum):
    def __new__(cls, code, msg):
        obj = int.__new__(cls, code)
        obj._value_ = code
        obj.code = code
        obj.msg = msg
        return obj

    # name = value ,msg
    success = 0, 'ok'
    params_error = 3000, '输入参数异常'
    expires = 3001, '会话过期,请重新登录'
    server_error = 3002, '服务错误'


def response(data=None, status=None, code=0, msg="ok", **kwargs) -> Dict:
    code = status.code if status else code
    msg = status.msg if status else msg
    res = {"code": code, "msg": msg, "data": data}
    res.update(kwargs)
    return res


if __name__ == '__main__':
    print(response())
    print(response(status=Status.expires))
