# 使用輕量 Python 映像
FROM python:3.11-slim

# 環境變數，避免產生 .pyc、讓 log 即時輸出
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 設定工作目錄
WORKDIR /app

# 安裝系統相依（httpx 常見需求）
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# 複製 requirements（若你還沒有 requirements.txt，下面會附範例）
COPY requirements.txt .

# 安裝 Python 套件
RUN pip install --no-cache-dir -r requirements.txt

# 複製程式碼
COPY . .

# 對外開放 port
EXPOSE 8889

# 啟動 FastAPI（與你目前指令一致）
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8889"]
