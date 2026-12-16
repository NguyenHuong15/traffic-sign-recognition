# Báo cáo Backend

FastAPI kiểm tra đầu vào và phân quyền trước khi giao công việc cho cùng bộ nhận diện. Ảnh trả đồng bộ, video dùng tiến trình giới hạn, camera gửi từng khung qua WebSocket. ONNX được nạp lười và giữ lại để tránh nạp trên từng khung. Bộ chuyển đổi thông tin biển dùng catalog chung giữa API và tra cứu.

Kiểm thử đối chiếu giới hạn byte, kích thước ảnh, MIME, điều kiện không phát hiện, tải video MP4, khóa tài khoản và sở hữu lịch sử. Lịch sử lưu tên và điểm tại thời điểm phát hiện. Kết quả video được dọn theo thời hạn. [API](api-documentation.md) · [Luồng kiến trúc](system-architecture.md)
