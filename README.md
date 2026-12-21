# Traffic AI

Website nhận diện biển báo Việt Nam từ ảnh, video và camera. Người dùng có thể tải kết quả, tra cứu biển, lưu lịch sử và xem thống kê. Quản trị viên quản lý tài khoản, biển báo và danh mục. Ứng dụng desktop vẫn mở bằng `python app.py`.

## Chạy website

Cần Python 3.11 trở lên và Node.js 22 hoặc 24. Từ thư mục dự án, chạy backend trong PowerShell.

```powershell
python -m pip install -r backend/requirements.txt -r requirements.txt onnxruntime
$env:BACKEND_DETECTION_MODE = 'model'
$env:BACKEND_MODEL_PATH = 'ai/weights/vnts-v2.onnx'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --ws-max-size 1048576
```

Mở terminal thứ hai.

```powershell
cd frontend
npm ci
npm run dev
```

Mở [website](http://127.0.0.1:5173) hoặc [Swagger](http://127.0.0.1:8000/docs). Mặc định bản chạy trực tiếp lưu ở SQLite. Docker Compose chạy MySQL và mở cùng một địa chỉ cho frontend, HTTP và WebSocket. [Cách triển khai và khởi tạo Admin](docs/deployment.md)

Bản chạy mặc định dùng mô hình VNTS 512 px trong `ai/weights/`. Có thể chạy `python download_model.py` để bổ sung VTSR cho các ảnh mà mô hình chính bỏ sót. Xem hướng dẫn tái huấn luyện và kết quả so sánh trong [tài liệu AI](ai/README.md). Chế độ `mock` dùng trong kiểm thử hợp đồng API.

## Tài liệu

- [Minh chứng kiểm thử](docs/verification.md) và [lịch sử thay đổi](CHANGELOG.md).
- [API](docs/api-documentation.md), [kiến trúc](docs/system-architecture.md), [cơ sở dữ liệu](database/README.md) và [hướng dẫn người dùng](docs/user-guide.md).
- [Báo cáo chung](docs/project-report.md), [kịch bản demo](docs/demo-script.md), [slide](docs/presentation/) và [minigame 20 câu](docs/quiz/).

Dự án dùng dữ liệu ảnh VNTS v8, gồm 2.786 ảnh và 23 lớp. Mô hình chỉ phục vụ học tập và demo. [Nguồn và phạm vi dữ liệu](ai/datasets/SOURCE.md)
