#!/usr/bin/env bash
# AI-Labelme前端 Docker部署脚本
name=ai-labelme-frontend
image=docker.dm-ai.cn/algorithm-research/${name}:latest
docker build -t ${image} ./frontend
# 启动容器-d后台模式/-it交互模式
docker run -d --restart=always --name ${name} -p 4000:80 ${image}
# 进入容器
#docker run -d --restart=always --name ${name} -p 4000:80 ${image} /bin/bash

echo "前端启动: http://localhost:4000"
echo "后端地址: http://localhost:3000"

# 停止并删除容器
#docker stop ai-labelme-frontend && docker rm ai-labelme-frontend
# 查看容器日志（实时滚动）
#docker logs -f ai-labelme-frontend