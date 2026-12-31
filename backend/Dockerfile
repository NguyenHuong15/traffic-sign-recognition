FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
COPY backend/requirements.txt ./backend-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r backend-requirements.txt
COPY backend ./backend
COPY ai/*.py ai/classes.json ai/expansion_classes.json ./ai/
COPY ai/weights/vnts-v2.onnx ai/weights/coco-yolov8n.onnx ai/weights/vnts-expansion.onnx ai/weights/vnts-yolo11m-v6.onnx ai/weights/vnts-31-yolo11m.onnx ./ai/weights/
COPY ai/weights/vnts-crops.npz ai/weights/vnts-crops.json ./ai/weights/
COPY ai/sign_faces ./ai/sign_faces
COPY frontend/src/assets/signs ./frontend/src/assets/signs
COPY database/sign_meanings.json ./database/sign_meanings.json
COPY app.py ./
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--ws-max-size", "1048576"]
