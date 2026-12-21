# Cơ sở dữ liệu

FastAPI gọi SQLAlchemy để tạo bảng và nạp 23 lớp từ `ai/classes.json` khi khởi động. MySQL dùng `utf8mb4`. Có thể nhập `schema.sql` rồi `seed.sql` vào một schema mới. Dữ liệu seed chỉ gồm danh mục, biển báo và phần giải nghĩa.

Tài khoản Admin đầu tiên được tạo từ `BACKEND_ADMIN_EMAIL` và `BACKEND_ADMIN_PASSWORD`. Thiết lập trên máy chủ và dùng mật khẩu riêng. Các tài khoản tự đăng ký luôn nhận vai trò User.

```powershell
python -m database.backup var/traffic-backup.db
python -m database.backup var/traffic-backup.sql --mysqldump mysqldump
```

Lệnh chọn định dạng sao lưu theo `BACKEND_DATABASE_URL`. Đối với MySQL, khôi phục trên cơ sở dữ liệu mới bằng `mysql` và kiểm tra số bảng trước khi chuyển ứng dụng.

## Mô hình dữ liệu

```mermaid
erDiagram
  USERS ||--o{ DETECTIONS : "sở hữu"
  CATEGORIES ||--o{ TRAFFIC_SIGNS : "phân loại"
  DETECTIONS ||--o{ DETECTION_DETAILS : "chứa"
  TRAFFIC_SIGNS o|--o{ DETECTION_DETAILS : "tham chiếu"
```

Mỗi chi tiết nhận diện giữ mã, tên, độ tin cậy và hộp tại thời điểm ghi để lịch sử vẫn đọc được sau khi danh mục thay đổi.

`users.email` và `traffic_signs.yolo_name` duy nhất. Mã lớp của mô hình được tạo từ dataset. Hai chỉ mục theo tài khoản và thời gian, theo phiên và chi tiết hỗ trợ đọc lịch sử. Ràng buộc ngoại áp dụng trên cả MySQL và SQLite.
