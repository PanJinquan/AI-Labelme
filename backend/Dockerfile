FROM crpi-r7ny3w7dyvydm6vb.cn-guangzhou.personal.cr.aliyuncs.com/python-image-rep/ubuntu22.04-cuda12.1-cudnn8-py310:torch2.8-onnx1.23

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/
RUN pip install uvicorn fastapi python-dotenv bcrypt openai
RUN pip install python-jose python-multipart
RUN pip install pynvml 
#RUN pip install onnxruntime-gpu==1.23.2 onnx-simplifier==0.4.36
RUN pip install transformers==5.10.2 accelerate==1.13.0 pybaseutils

EXPOSE 3000

CMD ["python3", "main.py"]
