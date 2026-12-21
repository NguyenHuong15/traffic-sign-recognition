# Kịch bản demo

1. Mở Trang chủ. Giới thiệu ba nguồn nhận diện và danh mục.
2. Tải [ảnh mẫu VNTS](demo/anh-mau.jpg), quan sát khung, tên, điểm và tải ảnh kết quả.
3. Đăng nhập bằng tài khoản demo trên máy. Tải [video mẫu](demo/video-mau.mp4) và mở video kết quả khi trạng thái hoàn tất.
4. Bật camera và đưa một ảnh biển vào khung. Bật giọng tiếng Việt nếu thiết bị hỗ trợ. Tắt camera và mở phiên vừa lưu.
5. Tìm `P.102`, lọc lịch sử, xem dashboard. Dùng một tài khoản quản trị riêng để minh họa khóa tài khoản và ẩn biển.

Khi camera thực tế không có sẵn, phát [bản quay trình duyệt](demo/demo-trinh-duyet.webm). Luồng camera trong bản quay dùng ảnh VNTS làm nguồn thử. File ảnh và video đầu vào kế thừa giấy phép CC BY-SA 4.0. [VNTS v8](https://www.kaggle.com/datasets/maitam/vietnamese-traffic-signs/versions/8)

## Tổng quan

**2 phút mở đầu.** Giới thiệu nhu cầu tra cứu và nhận biết biển giao thông, mục tiêu đồ án và phạm vi 23 lớp của mô hình ban đầu. Nêu ví dụ Speed Assistance cần thông tin giới hạn tốc độ. Tiếp nối bằng phần mô hình và luồng xử lý.

**2 phút kết thúc.** Tìm biển trong danh mục, mở biểu đồ và trang quản trị. Tổng kết các hạn chế của ảnh mờ, dữ liệu hiếm và xử lý video. Nêu hướng phát triển và chuyển sang minigame 20 câu. [Báo cáo chung](project-report.md)

## AI

**2 phút.** Giải thích sự khác nhau giữa phân loại ảnh và phát hiện nhiều hộp. Mở thống kê VNTS, chỉ ra 23 lớp ban đầu và lý do nhóm theo cảnh trước khi chia. Minh họa biển cấm rẽ để giải thích vì sao tắt lật ngang.

**1 phút.** Chiếu đồ thị loss và bảng Validation, Test. Giải thích mAP theo IoU và công bố số lớp hiếm. Nêu phạm vi kiểm thử mô phỏng mưa và ảnh mờ. [Thực nghiệm](../ai/README.md#đánh-giá-mô-hình)

## Backend

**2 phút.** Chỉ trên sơ đồ ba luồng. Ảnh qua kiểm tra tệp, YOLO và metadata. Video đi qua hàng đợi và FFmpeg. Camera giữ kết nối WebSocket, chờ kết quả trước khi gửi khung kế tiếp.

**1 phút.** Mở Swagger và cho xem một phản hồi. Giải thích hộp pixel và ID lịch sử. Mô tả mã lỗi khi vượt giới hạn, cách kiểm tra chủ sở hữu video và giới hạn của việc lấy mẫu khung. [Sơ đồ](system-architecture.md)

## Giao diện

**3 phút.** Đi từ Trang chủ sang ảnh, video và camera. Kéo ảnh vào, hiển thị khung, chỉnh ngưỡng và tải kết quả. Giải thích quy đổi hộp sang tỷ lệ và lớp phủ trên ảnh. Cho xem tiến trình video rồi bật hoặc tắt cảnh báo giọng nói.

## Cơ sở dữ liệu

**2 phút.** Đọc sơ đồ từ User đến Detection và DetectionDetail. Minh họa một lượt nhận diện nhiều biển và danh mục giữ mã lớp. Nêu lý do lịch sử lưu tên, mã và điểm tại thời điểm nhận diện.

**1 phút.** Mở demo tài khoản User và Admin. Đổi mật khẩu hoặc khóa tài khoản thử và xác nhận phiên cũ bị từ chối. Giải thích kiểm tra quyền sở hữu tại API, băm Argon2 và cơ chế sao lưu. [ERD](../database/README.md#mô-hình-dữ-liệu)
