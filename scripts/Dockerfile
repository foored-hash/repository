FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2 \
    procps \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制脚本
COPY auto_heal.py .
COPY webhook_server.py .

# 创建日志目录
RUN mkdir -p /var/log && \
    touch /var/log/auto-heal.log /var/log/webhook-server.log

EXPOSE 5000

CMD ["python", "webhook_server.py"]
