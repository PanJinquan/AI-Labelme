import os
import re
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from config.database import init_database
from config import config
from routers.auth import init_default_users
from routers import auth, task, annotation, ai, sam2, main_task, system_info


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    init_default_users()
    yield


app = FastAPI(lifespan=lifespan)

CORS_ALLOW_ORIGIN = os.getenv("CORS_ALLOW_ORIGIN", "").strip()
if CORS_ALLOW_ORIGIN == "*":
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    CORS_ALLOW_ORIGIN_REGEX = CORS_ALLOW_ORIGIN or (
        r"^(http://localhost:5173|http://127\.0\.0\.1:5173"
        r"|http://192\.168\.\d+\.\d+:5173"
        r"|http://10\.\d+\.\d+\.\d+:5173"
        r"|http://172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+:5173)$"
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=CORS_ALLOW_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth.router, prefix="/api/auth")
app.include_router(task.router, prefix="/api/tasks")
app.include_router(annotation.router, prefix="/api/annotations")
app.include_router(ai.router, prefix="/api/ai")
app.include_router(sam2.router, prefix="/api/sam")
app.include_router(main_task.router, prefix="/api/main-tasks")
app.include_router(system_info.router, prefix="/api")


@app.get("/")
def root():
    return JSONResponse({"message": "AI-Labelme Backend API is running"})


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "3000"))

    uvicorn.run("main:app", host=host, port=port, reload=True)
