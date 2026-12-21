# Hợp đồng API

HTTP trả JSON. Các lỗi nghiệp vụ có `error.code` và `error.message`. API tài khoản và sở hữu dùng `Authorization: Bearer <token>`.

| Phương thức | Đường dẫn | Nội dung |
| --- | --- | --- |
| GET | `/api/health`, `/api/model/info` | Kiểm tra tiến trình và cấu hình model |
| POST | `/api/detect/image` | Multipart `file`, query `threshold`; trả ảnh JPEG base64, khung, tên và ID lịch sử khi đã đăng nhập |
| POST | `/api/v1/detect` | Hợp đồng ảnh tương thích desktop với tọa độ pixel |
| POST / GET | `/api/detect/video`, `/api/detect/video/{id}` | Tạo và truy vấn tiến trình thuộc tài khoản |
| GET | `/api/detect/video/{id}/download` | Tải MP4 của tác vụ đã hoàn tất |
| WS | `/api/detect/camera` | Gửi khung JPEG, nhận danh sách nhận diện và kích thước khung |
| POST | `/api/auth/register`, `/api/auth/login` | Đăng ký và đăng nhập |
| GET / PUT | `/api/users/me`, `/api/users/password` | Hồ sơ và đổi mật khẩu |
| GET | `/api/signs`, `/api/categories`, `/api/signs/{id}` | Tìm theo `q` hoặc `category` và tra chi tiết |
| GET / DELETE | `/api/history`, `/api/history/{id}` | Lọc theo `source`, `start`, `end` và xóa phiên của mình |
| GET | `/api/statistics` | Thống kê riêng các phiên mô hình thật |
| GET / POST / PUT / PATCH / DELETE | `/api/admin/*` | Thống kê và quản lý theo vai trò Admin |

Khung theo thứ tự `[trái, trên, phải, dưới]` trên ảnh đã áp dụng EXIF. `score` và `confidence` dùng cùng thang 0–1. WebSocket gửi thông điệp mở đầu JSON với `token` và `threshold`, đợi phản hồi `ready`, rồi gửi lần lượt một khung JPEG. Sau khi nhận `result`, gửi khung tiếp theo. Gửi chuỗi `stop` để kết thúc và nhận `history_id` trong thông điệp `done`.

Ảnh mặc định 10 MiB và 25 triệu pixel. Video mặc định 80 MiB và 120 giây. Khung camera tối đa 512 KiB. Trạng thái video gồm `queued`, `running`, `done` và `failed`.
