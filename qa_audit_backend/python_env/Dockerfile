# 使用 NVIDIA CUDA 12.4.0 映像作為基礎映像
FROM nvidia/cuda:12.4.0-devel-ubuntu22.04

# 設置 CUDA 環境變量
ENV LD_LIBRARY_PATH /usr/local/cuda/lib64:$LD_LIBRARY_PATH

# 設置非交互式前端，避免用戶交互提示
ENV DEBIAN_FRONTEND=noninteractive

RUN locale-gen en_US.UTF-8

# 安裝 Python 3.11
RUN apt update && apt install -y software-properties-common \
    && add-apt-repository ppa:deadsnakes/ppa \
    && apt update && apt install -y python3.11 python3.11-venv python3.11-dev python3-pip \
    git vim curl git \
    && ln -sf /usr/bin/python3.11 /usr/bin/python

# 設置時區
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 設置工作目錄
WORKDIR /app
# 複製並安裝 Python 依賴包
COPY ./python_env/requirements.in /app/python_env/requirements.in

RUN python -m pip install --no-cache-dir --progress-bar=on pip-tools && pip-compile python_env/requirements.in

RUN python -m pip install --timeout=100 --no-cache-dir --progress-bar=on --ignore-installed -r python_env/requirements.txt

# CMD []
