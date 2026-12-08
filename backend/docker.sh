#!/usr/bin/env bash
# AI-Labelme后端 Docker部署脚本
set -euo pipefail

name=ai-labelme-backend
image=docker.dm-ai.cn/algorithm-research/${name}:latest
docker build -t $image ./backend

docker_args=(
  -d
  --rm
  --name "$name"
  -p 3000:3000
  -v ./backend:/app
  -e PORT=3000
  -e HOST=0.0.0.0
  -e JWT_SECRET=vqa_label_secret_key_2024
  -e DEVICE=auto
  -e USE_HALF=1
  -e CORS_ALLOW_ORIGIN=*
)

if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  echo "[AI-Labelme] 检测到 NVIDIA GPU，使用 GPU 模式启动后端容器"
  docker_args+=(--gpus all)
else
  echo "[AI-Labelme] 未检测到 NVIDIA GPU，使用 CPU 模式启动后端容器"
fi

# 启动容器-d后台模式/-it交互模式
docker run -d --rm \
  --gpus all \
  --name $name \
  -p 3000:3000 \
  -v ./backend:/app \
  -e PORT=3000 \
  -e HOST=0.0.0.0 \
  -e JWT_SECRET=vqa_label_secret_key_2024 \
  -e DEVICE=cuda \
  -e USE_HALF=1 \
  -e CORS_ALLOW_ORIGIN=* \
  $image

# 进入容器
#docker run -it --gpus all -p 3000:3000 -v `pwd`:/app $image /bin/bash

# 停止并删除容器
#docker stop ai-labelme-backend && docker rm ai-labelme-backend
# 查看容器日志（实时滚动）
#docker logs -f ai-labelme-backend