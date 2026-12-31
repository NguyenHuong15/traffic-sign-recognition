FROM node:24-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

COPY requirements.txt ./
COPY backend/requirements.txt ./backend-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r backend-requirements.txt

COPY backend ./backend
COPY ai/*.py ai/classes.json ai/expansion_classes.json ai/full_classes.json ./ai/
COPY ai/weights/vnts-v2.onnx ai/weights/coco-yolov8n.onnx ai/weights/vnts-expansion.onnx ai/weights/vnts-52-yolo11m.onnx ./ai/weights/
COPY ai/sign_faces ./ai/sign_faces
COPY frontend/src/assets/signs ./frontend/src/assets/signs
COPY database/sign_meanings.json ./database/sign_meanings.json
COPY app.py ./
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --ws-max-size 1048576"]
