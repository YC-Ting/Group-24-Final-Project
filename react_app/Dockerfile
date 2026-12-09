FROM node:22-slim AS frontend
WORKDIR /frontend/react_app
COPY react_app/package.json ./
RUN npm install --no-audit --no-fund
COPY data ../data
COPY static ../static
COPY react_app/index.html react_app/vite.config.js ./
COPY react_app/src ./src
COPY react_app/public ./public
RUN npm run build

FROM python:3.12-slim
WORKDIR /project
# OpenCV（收據 QR Code 辨識）需要的系統函式庫
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY react_app/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services ./services
COPY static ./static
COPY data ./data
COPY react_app/__init__.py react_app/server.py ./react_app/
COPY --from=frontend /frontend/react_app/dist ./react_app/dist
EXPOSE 8000
CMD ["sh", "-c", "uvicorn react_app.server:app --host 0.0.0.0 --port ${PORT:-8000}"]
