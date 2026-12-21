# Mô hình dữ liệu

```mermaid
erDiagram
  USERS ||--o{ DETECTIONS : "sở hữu"
  CATEGORIES ||--o{ TRAFFIC_SIGNS : "phân loại"
  DETECTIONS ||--o{ DETECTION_DETAILS : "chứa"
  TRAFFIC_SIGNS o|--o{ DETECTION_DETAILS : "tham chiếu"
```

Người dùng đăng ký, đăng nhập, xem thống kê và quản lý lịch sử của mình. Quản trị viên có thể khóa tài khoản và cập nhật danh mục. Mỗi chi tiết nhận diện giữ mã, tên, độ tin cậy và hộp tại thời điểm ghi, để lịch sử vẫn đọc được sau khi danh mục thay đổi.

`users.email` và `traffic_signs.yolo_name` duy nhất. Mã lớp của mô hình được tạo từ dataset và không chỉnh qua Admin. Hai chỉ mục theo tài khoản/thời gian và phiên/chi tiết hỗ trợ đọc lịch sử. Ràng buộc ngoại áp dụng trên cả MySQL và SQLite.
