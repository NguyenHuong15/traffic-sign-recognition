FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
COPY backend/requirements.txt ./backend-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r backend-requirements.txt onnxruntime
COPY backend ./backend
COPY ai/*.py ai/classes.json ./ai/
COPY ai/weights/vnts-v2.onnx ./ai/weights/vnts-v2.onnx
COPY database/sign_meanings.json ./database/sign_meanings.json
COPY detector.py yolo.py image_utils.py signs.py ./
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--ws-max-size", "1048576"]
