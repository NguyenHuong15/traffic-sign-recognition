# Traffic AI

Website nhận diện biển báo Việt Nam từ ảnh, video và camera. Người dùng có thể tải kết quả, tra cứu biển, lưu lịch sử và xem thống kê. Quản trị viên quản lý tài khoản, biển báo và danh mục. Ứng dụng desktop vẫn mở bằng `python app.py`.

`app.py` chứa lệnh chạy desktop, xử lý ảnh dùng chung và lệnh tải trọng số ONNX cục bộ `python app.py --download-model`.

## Chạy website

Trên Windows có thể dùng `.\run-backend.ps1` sau khi cài thư viện. Script ưu tiên Python trong `.venv`, dùng cổng 8000 hoặc đọc cổng API cục bộ đã cấu hình trong `frontend/.env` qua `TRAFFIC_BACKEND`. Giao diện vẫn mở ở cổng 5173. [Báo cáo đánh giá bộ phân loại bổ trợ](docs/danh-gia-nhan-dien.pdf).

Cần Python 3.11 trở lên và Node.js 22 hoặc 24. Từ thư mục dự án, chạy backend trong PowerShell.

```powershell
python -m pip install -r backend/requirements.txt -r requirements.txt
$env:BACKEND_DETECTION_MODE = 'model'
$env:BACKEND_MODEL_PATH = 'ai/weights/vnts-52-yolo11m.onnx'
$env:BACKEND_IMAGE_MODEL_PATH = 'ai/weights/vnts-v2.onnx'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --ws-max-size 1048576
```

Mở terminal thứ hai.

```powershell
cd frontend
npm ci
npm run dev
```

Mở [website](http://127.0.0.1:5173) hoặc [Swagger](http://127.0.0.1:8000/docs). Mặc định bản chạy trực tiếp lưu ở SQLite. Docker Compose chạy MySQL và mở cùng một địa chỉ cho frontend, HTTP và WebSocket. [Cách triển khai và khởi tạo Admin](docs/deployment.md)

Video và camera dùng YOLO11m 31 lớp. Ảnh tĩnh dùng mô hình VNTS v2 cùng bước kiểm tra hình dạng, rồi bổ sung các lớp mới từ YOLO11m khi đạt ngưỡng. Chế độ `mock` dùng trong kiểm thử hợp đồng API. [Huấn luyện và đánh giá](ai/README.md)

## Tài liệu

- [Minh chứng kiểm thử](docs/verification.md) và [lịch sử thay đổi](CHANGELOG.md).
- [API](docs/api-documentation.md), [kiến trúc](docs/system-architecture.md), [cơ sở dữ liệu](database/README.md) và [hướng dẫn người dùng](docs/user-guide.md).
- [Báo cáo đồ án](docs/project-report.md).

Dự án phục vụ học tập và demo. [Nguồn dữ liệu](ai/datasets/SOURCE.md)
