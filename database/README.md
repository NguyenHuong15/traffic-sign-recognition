# Cơ sở dữ liệu

FastAPI gọi SQLAlchemy để tạo bảng và nạp 23 lớp từ `ai/classes.json` khi khởi động. MySQL dùng `utf8mb4`. Có thể nhập `schema.sql` rồi `seed.sql` vào một schema mới. Dữ liệu seed chỉ gồm danh mục, biển báo và phần giải nghĩa.

Tài khoản Admin đầu tiên được tạo từ `BACKEND_ADMIN_EMAIL` và `BACKEND_ADMIN_PASSWORD`. Thiết lập trên máy chủ và dùng mật khẩu riêng. Các tài khoản tự đăng ký luôn nhận vai trò User.

```powershell
python -m database.backup var/traffic-backup.db
python -m database.backup var/traffic-backup.sql --mysqldump mysqldump
```

Lệnh chọn định dạng sao lưu theo `BACKEND_DATABASE_URL`. Đối với MySQL, khôi phục trên cơ sở dữ liệu mới bằng `mysql` và kiểm tra số bảng trước khi chuyển ứng dụng. [ERD và quan hệ](../docs/database-report.md)
