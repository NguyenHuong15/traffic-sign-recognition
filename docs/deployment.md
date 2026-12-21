# Triển khai và cấu hình

## Docker Compose

1. Docker dùng sẵn mô hình `ai/weights/vnts-v2.onnx`. Nếu muốn chạy checkpoint khác, đặt `BACKEND_MODEL_PATH` trỏ tới tệp trong thư mục `ai/models/` đã gắn vào container.
2. Sao chép `.env.example` sang `.env`. Bỏ dấu chú thích và điền `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD` và `BACKEND_JWT_SECRET` bằng các giá trị ngẫu nhiên khác nhau. Dùng mật khẩu MySQL chữ và số cho URI mặc định của Compose.
3. Nếu cần quản trị, đặt email và mật khẩu Admin đầu tiên. Mật khẩu có từ 12 đến 128 ký tự. File `.env` nằm ngoài bộ mã theo dõi.
4. Chạy `docker compose up -d --build`. Kiểm tra `docker compose ps` và mở [website](http://127.0.0.1:8080). Lệnh `docker compose down` giữ các volume dữ liệu.

Khi xử lý ảnh tĩnh, mô hình chính có thể thử thêm hai kích thước nếu lượt đầu chưa phát hiện biển chiếm vùng lớn trong ảnh. Để bật VTSR bổ sung, cài `requirements.txt` trên máy chủ rồi chạy `python app.py --download-model` tại thư mục dự án. Docker đọc trọng số trong `models/` qua thư mục gắn sẵn. Khi mô hình chính có kết quả, VTSR bổ sung các khung riêng đạt ít nhất 50% và đạt ngưỡng người dùng đã chọn. Khi mô hình chính trả về danh sách rỗng, VTSR thử ở kích thước thông thường rồi thu nhỏ nội dung trong khung để kiểm tra biển chụp gần theo ngưỡng đã chọn. Kết quả giới hạn ở các lớp có trong danh mục VNTS.

Nginx chuyển tiếp HTTP và WebSocket cùng origin. Với máy khác, đặt reverse proxy HTTPS trước Nginx và cấp quyền camera trên trình duyệt. Mỗi backend chạy một worker để định tuyến yêu cầu theo dõi đến đúng hàng đợi trong tiến trình. MySQL lưu lịch sử lâu dài. Video tải xuống hết hạn sau thời gian cấu hình.

Swagger của bản Docker nằm tại [localhost:8080/docs](http://127.0.0.1:8080/docs). Ứng dụng desktop dùng cùng API bằng lệnh `python app.py --engine api --api-url http://127.0.0.1:8080`.

## Kiểm chứng

```powershell
python -m pytest -q backend/tests
npm --prefix frontend run test
npm --prefix frontend run build
```

Cho phép kiểm thử cùng driver MySQL bằng `TRAFFIC_TEST_DATABASE_URL` trỏ đến schema thử riêng. Kiểm tra mô hình tại `/api/model/info`. SQLite hỗ trợ phát triển trực tiếp. [Mã triển khai](../docker-compose.yml)
