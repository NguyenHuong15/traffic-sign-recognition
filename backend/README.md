# Backend Traffic AI

Chạy các lệnh sau từ thư mục gốc của dự án với Python 3.11 trở lên.

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở [Swagger UI](http://127.0.0.1:8000/docs) để thử API. File đặc tả có tại [OpenAPI JSON](http://127.0.0.1:8000/openapi.json).

| Phương thức và đường dẫn | Chức năng |
| --- | --- |
| `GET /health` | Trả `status`, `version` và `detection_mode`. |
| `POST /api/v1/detect` | Nhận một ảnh tĩnh qua trường `file` của `multipart/form-data`. Tham số query tùy chọn `threshold` mặc định là 0,25. |

## Tích hợp nhận diện

```powershell
curl.exe -F "file=@C:\duong-dan\anh.jpg" http://127.0.0.1:8000/api/v1/detect
```

Trong ứng dụng desktop, chọn **API FastAPI** hoặc mở thẳng chế độ này từ terminal.

```powershell
python -m pip install -r requirements.txt
python app.py --engine api
```

Dùng `--api-url` hoặc biến môi trường `TRAFFIC_API_URL` khi API chạy ở địa chỉ khác. Trên trình duyệt, tạo `FormData` và để `fetch` tự đặt `Content-Type` cùng dấu phân cách multipart.

```javascript
const form = new FormData();
form.append("file", selectedFile);

const response = await fetch("http://127.0.0.1:8000/api/v1/detect", {
  method: "POST",
  body: form,
});
const payload = await response.json();
if (!response.ok) throw new Error(payload.error.message);
```

Phản hồi HTTP `200` minh họa với ảnh 640 × 480 pixel.

```json
{
  "mode": "mock",
  "image": {
    "filename": "anh.jpg",
    "format": "JPEG",
    "width": 640,
    "height": 480,
    "size_bytes": 52190
  },
  "detections": [
    {
      "code": "P.102",
      "name": "Cấm đi ngược chiều",
      "score": 0.95,
      "box": [160, 120, 480, 360]
    }
  ]
}
```

`box` có thứ tự `[trái, trên, phải, dưới]` tính bằng pixel, gốc ở góc trên trái của ảnh sau khi áp dụng hướng EXIF. `score` nằm trong khoảng từ 0 đến 1. Chế độ `mock` trả một biển mẫu ở giữa ảnh nếu đạt ngưỡng. Chế độ `model` trả các biển mô hình nhận diện được theo ngưỡng người dùng chọn. Mảng `detections` rỗng khi không có kết quả đạt ngưỡng.

Các lỗi đầu vào dùng chung cấu trúc `{"error":{"code":"missing_file","message":"Thiếu trường file chứa ảnh."}}`.

| HTTP | Mã lỗi | Trường hợp |
| --- | --- | --- |
| `400` | `invalid_multipart` | Form tải tệp sai cấu trúc hoặc chứa nhiều tệp. |
| `413` | `upload_too_large`, `too_many_pixels` | Vượt giới hạn dung lượng hoặc số pixel. |
| `415` | `unsupported_format`, `format_mismatch`, `animated_image` | Kiểu tệp ngoài danh sách, MIME lệch nội dung hoặc ảnh động. |
| `422` | `missing_file`, `invalid_request`, `empty_file`, `invalid_image`, `invalid_threshold` | Trường `file` thiếu hoặc sai kiểu, ảnh rỗng, không giải mã được hoặc ngưỡng ngoài phạm vi. |
| `503` | `model_unavailable` | Máy chủ chưa nạp được VTSR hoặc suy luận thất bại. |

## Bật nhận diện bằng mô hình

Docker cấu hình mô hình chính VNTS v2 và chạy trên CPU qua ONNX Runtime. Ảnh tĩnh có thể dùng thêm VTSR nếu trọng số đã được tải vào `models/`. Khi chạy backend trực tiếp ở chế độ `model` và bỏ trống `BACKEND_MODEL_PATH`, backend dùng riêng VTSR. [Nguồn mô hình VTSR](https://huggingface.co/liamxdev/vtsr)

```powershell
python -m pip install -r requirements.txt -r backend/requirements.txt onnxruntime
python app.py --download-model
$env:BACKEND_DETECTION_MODE = 'model'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Cấu hình môi trường

Mặc định API nhận ảnh tĩnh JPEG, PNG và WebP, tối đa 10 MiB và 25 triệu pixel mỗi ảnh. CORS cho phép `http://localhost` và `http://127.0.0.1` trên các cổng `3000` và `5173`. Thiết lập biến môi trường trước khi khởi chạy Uvicorn để thay đổi các giá trị này.

| Biến môi trường | Giá trị mẫu |
| --- | --- |
| `BACKEND_MAX_UPLOAD_BYTES` | `10485760` |
| `BACKEND_MAX_IMAGE_PIXELS` | `25000000` |
| `BACKEND_DETECTION_MODE` | `mock` hoặc `model` |
| `BACKEND_CORS_ORIGINS` | `["http://localhost:5173"]` |

```powershell
$env:BACKEND_CORS_ORIGINS = '["http://localhost:5173"]'
```
