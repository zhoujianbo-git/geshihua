FROM python:3.11-slim

WORKDIR /app

# 系统依赖（unstructured 解析需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# 先装依赖（利用层缓存）
COPY pyproject.toml ./
RUN pip install --no-cache-dir .

# 再拷代码
COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
