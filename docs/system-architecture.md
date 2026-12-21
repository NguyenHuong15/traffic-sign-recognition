# Kiến trúc hệ thống

```mermaid
flowchart LR
  B[Trình duyệt React] --> N[Nginx hoặc Vite proxy]
  N -->|HTTP ảnh và video| A[FastAPI]
  N -->|WebSocket JPEG| A
  A --> O[YOLOv8n ONNX Runtime]
  A --> Q[OpenCV và FFmpeg]
  Q --> O
  A --> D[(MySQL)]
  A --> T[Thư mục video có thời hạn]
```

Ảnh đi qua kiểm tra kích thước, MIME, giải mã và EXIF. YOLO thực hiện letterbox, suy luận và NMS. API quy đổi tọa độ về kích thước ảnh rồi gắn thông tin danh mục. Ảnh kết quả được trả cho giao diện, phần lịch sử chỉ lưu metadata và hộp nhận diện.

Backend nạp ONNX khi cần và giữ mô hình trong bộ nhớ để dùng lại qua các khung. Lịch sử lưu tên và điểm tại thời điểm phát hiện. Kết quả video được dọn theo thời hạn. [API](api-documentation.md) · [Kiểm thử backend](../backend/tests/)

Video được đưa vào hàng đợi giới hạn và lấy mẫu suy luận tối đa khoảng 5 khung mỗi giây. FFmpeg mã hóa lại thành H.264 để trình duyệt phát được. Camera chỉ gửi khung mới sau khi nhận phản hồi, giữ ổn định tốc độ tải. Phiên video/camera giữ kết quả mạnh nhất theo mã biển để tránh cộng lại cùng biển trên mỗi khung.
