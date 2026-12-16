# Xác thực, phân quyền và dữ liệu

- Mật khẩu băm Argon2. Backend không trả trường băm ra API.
- JWT HS256 có thời hạn. Backend đọc vai trò và trạng thái tài khoản từ DB trên yêu cầu có xác thực. Đổi mật khẩu hoặc khóa tài khoản thu hồi token hiện có bằng phiên bản token.
- Đăng ký công khai chỉ tạo User. Admin kiểm soát API quản trị. Mọi truy vấn lịch sử và tải video kiểm tra tài khoản sở hữu.
- WebSocket nhận token trong thông điệp đầu, đối chiếu origin và kiểm lại token khi nhận frame. Trình duyệt cần quyền camera.
- FastAPI giới hạn kích thước yêu cầu multipart. Pillow kiểm tra loại ảnh và số pixel. OpenCV và FFmpeg xử lý video trong hàng đợi giới hạn.
- Bí mật nằm trong biến môi trường. Cấu hình Docker dùng MySQL trong mạng riêng và Nginx làm điểm truy cập.

Các bằng chứng gồm kiểm thử mật khẩu, khóa phiên, phạm vi lịch sử, hàng đợi video và giao thức camera. [Kiểm thử](../backend/tests/)
