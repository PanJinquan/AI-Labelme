from fastapi.responses import JSONResponse


def success(data=None, message="Success", code=200):
    return JSONResponse(
        status_code=code,
        content={"success": True, "message": message, "data": data},
    )


def error(message="Error", code=500, data=None):
    return JSONResponse(
        status_code=code,
        content={"success": False, "message": message, "data": data},
    )
