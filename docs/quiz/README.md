# Minigame Traffic AI

[Mở bản chơi tương tác](index.html). Bấm chọn đáp án cho mỗi câu để xem giải thích.

## AI

### Câu 1. YOLO trả gì cho một ảnh có nhiều biển?

- A. Một hộp và lớp cho mỗi dự đoán
- B. Một tên duy nhất cho ảnh
- C. Một mã người dùng
- D. Một FPS cố định

**Đáp án A.** Phát hiện đối tượng dự đoán hộp, lớp và điểm cho nhiều đối tượng.

### Câu 2. Vì sao các khung gần nhau được chia theo nhóm?

- A. Để tăng tốc kết nối
- B. Để hạn chế rò rỉ cảnh giữa Train và Test
- C. Để đổi thứ tự ID
- D. Để giảm số nhóm biển

**Đáp án B.** Các ảnh gần giống trong hai tập làm đánh giá tổng quát kém tin cậy.

### Câu 3. Chọn checkpoint bằng tập nào?

- A. Test
- B. Ảnh demo
- C. Validation
- D. Dữ liệu quản trị

**Đáp án C.** Validation phục vụ lựa chọn. Test giữ riêng cho đánh giá cuối.

### Câu 4. Tắt lật ngang vì lý do gì?

- A. Ảnh nặng hơn
- B. Pillow không hỗ trợ
- C. FPS giảm
- D. Biển trái và phải có thể bị đổi nghĩa

**Đáp án D.** Phép lật có thể đổi hướng mũi tên mà nhãn gốc vẫn giữ nguyên.

## Backend

### Câu 5. Tọa độ bbox ảnh dùng đơn vị nào?

- A. Pixel trên ảnh áp dụng EXIF
- B. Km/h
- C. Phần trăm nguyên
- D. Số thứ tự khung

**Đáp án A.** API quy đổi từ đầu vào mô hình về ảnh hiển thị.

### Câu 6. Vì sao API video trả mã tác vụ?

- A. Vì kết quả là ảnh
- B. Video được xử lý qua hàng đợi
- C. Để cho phép bỏ kiểm tra quyền
- D. Để chọn mô hình huấn luyện

**Đáp án B.** Client dùng mã tác vụ để theo dõi tiến trình hoặc tải kết quả.

### Câu 7. Camera truyền frame qua giao thức nào?

- A. SMTP
- B. SQL
- C. WebSocket
- D. FTP

**Đáp án C.** WebSocket giữ kết nối hai chiều và truyền từng JPEG.

### Câu 8. HTTP 413 trong API nghĩa là gì?

- A. Mật khẩu sai
- B. Mô hình đã tắt
- C. Không có biển
- D. Dữ liệu vượt giới hạn tải hoặc kích thước

**Đáp án D.** Giới hạn có thể tính theo dung lượng hoặc số pixel.

## Giao diện

### Câu 9. Giao diện giữ khung đúng khi ảnh đổi kích thước bằng cách nào?

- A. Tính phần trăm trên kích thước ảnh
- B. Dùng cố định 640px
- C. Xoay canvas
- D. Đặt khung giữa màn hình

**Đáp án A.** Tỷ lệ dựa trên kích thước gốc giữ vị trí tương đối.

### Câu 10. Địa chỉ nào thường dùng camera trong môi trường chạy thử?

- A. File văn bản
- B. Localhost hoặc HTTPS
- C. HTTP từ bất kỳ máy nào
- D. Chỉ FTP

**Đáp án B.** Quyền camera yêu cầu môi trường an toàn và quyền người dùng.

### Câu 11. Cảnh báo giọng nói được chống lặp như thế nào?

- A. Gửi lại mọi frame
- B. Tăng âm lượng
- C. Dùng thời gian chờ theo mã biển
- D. Bỏ toàn bộ biển đã biết

**Đáp án C.** Mỗi mã biển có bộ đếm thời gian trước khi được đọc lại.

### Câu 12. Giao diện làm gì khi không có biển đạt ngưỡng?

- A. Hiện ảnh giả
- B. Đóng trang
- C. Vẽ hộp rỗng
- D. Hiện thông báo không có kết quả

**Đáp án D.** Mảng rỗng là một kết quả hợp lệ và cần trạng thái hiển thị rõ.

## Cơ sở dữ liệu

### Câu 13. Quan hệ giữa detections và detection_details là gì?

- A. Một lượt có nhiều chi tiết
- B. Nhiều lượt chung một chi tiết
- C. Luôn một-một
- D. Không liên quan

**Đáp án A.** Một ảnh hoặc một phiên có thể ghi nhận nhiều biển.

### Câu 14. Mật khẩu được lưu dưới dạng gì?

- A. Văn bản thuần
- B. Băm Argon2
- C. JWT
- D. Base64

**Đáp án B.** Backend lưu hash mật khẩu và xác minh lúc đăng nhập.

### Câu 15. Ai được gọi API khóa tài khoản?

- A. Khách
- B. Mọi User
- C. Admin đã xác thực
- D. Bất kỳ ai có ID

**Đáp án C.** Backend kiểm tra vai trò trên tài khoản thực tế.

### Câu 16. Tài khoản A truy cập lịch sử B sẽ gặp gì?

- A. Tự nhận quyền
- B. Thấy dữ liệu của B
- C. Bị chuyển sang Admin
- D. API từ chối vì sai chủ sở hữu

**Đáp án D.** Truy vấn kiểm tra cả ID phiên và ID tài khoản.

## Tổng quan

### Câu 17. Ứng dụng ADAS nào có thể dùng thông tin tốc độ từ biển?

- A. Hỗ trợ giới hạn tốc độ
- B. Điều khiển radio
- C. Chia sẻ mật khẩu
- D. Nén video

**Đáp án A.** Thông tin giới hạn tốc độ có thể được dùng cho cảnh báo.

### Câu 18. Thống kê cá nhân lấy dữ liệu từ đâu?

- A. Số giả lập
- B. Các phiên nhận diện mô hình của người đang đăng nhập
- C. Tổng dữ liệu Train
- D. Mọi tài khoản

**Đáp án B.** Thống kê lọc chủ sở hữu và chỉ tính phiên mô hình thật.

### Câu 19. Thêm biển vào danh mục có làm YOLO học thêm lớp không?

- A. Có, ngay lập tức
- B. Có khi làm mới trang
- C. Cần dữ liệu và huấn luyện lại
- D. Có nếu đổi màu biển

**Đáp án C.** Danh mục là dữ liệu giải nghĩa; số lớp phụ thuộc checkpoint.

### Câu 20. Dùng website này thay quyết định của người lái được không?

- A. Được mọi lúc
- B. Được khi camera mở
- C. Được trên cao tốc
- D. Đây là đồ án minh họa, người lái vẫn phải quan sát

**Đáp án D.** Mô hình có thể bỏ sót hoặc dự đoán sai, nhất là khi điều kiện khác tập huấn luyện.
