# Nghiệm thu kế hoạch 25 nhiệm vụ

Đối chiếu mỗi mã với đầu ra và minh chứng dưới đây. Tên file có thể gộp theo khối chức năng như cho phép trong kế hoạch tổng hợp. Các hàng liên quan đến xác nhận của thành viên, ngày nộp và phát hành công khai cần thông tin hoặc review của nhóm.

| Mã | Đầu ra và kiểm chứng |
| --- | --- |
| W1-01 | [Dataset VNTS, mã xử lý, nhãn](../ai/README.md) và [kiểm tra ảnh–nhãn](../ai/datasets/validation_report.json). |
| W1-02 | [FastAPI, health, schema và mock](api-documentation.md); kiểm thử upload, bbox và ngưỡng. |
| W1-03 | [Ứng dụng React và layout chung](../frontend/README.md); [trang chủ](demo/trang-chu.png). |
| W1-04 | [MySQL/SQLAlchemy, schema, seed và ERD](../database/README.md); nghiệm thu trên MariaDB và MySQL 8.4 của Compose. |
| W1-05 | [.env mẫu](../.env.example), [tài khoản trên web](../frontend/src/pages/Account.jsx) và [pull request theo chức năng](https://github.com/NguyenHuong15/traffic-sign-recognition/pulls). |
| W2-01 | [Mã huấn luyện, Colab, checkpoint và dự đoán](../ai/README.md); lượt huấn luyện có minh chứng chạy trên CPU. |
| W2-02 | [API ảnh](api-documentation.md) nạp một lần ONNX xuất từ checkpoint được chọn; trả ảnh đánh dấu và hỗ trợ mảng rỗng. |
| W2-03 | [Kéo thả ảnh, khung và tải ảnh kết quả](demo/nhan-dien-anh.png); kiểm thử trình duyệt. |
| W2-04 | [Xác thực và quyền](security-report.md), danh mục, hồ sơ, mật khẩu; kiểm thử JWT và truy cập Admin. |
| W2-05 | [Luồng tài khoản](user-guide.md); đã đăng ký/đăng nhập bằng trình duyệt và kiểm thử đổi mật khẩu, thu hồi token. |
| W3-01 | [So sánh hai lần huấn luyện](../ai/results/comparison.json), [lỗi theo lớp và điều kiện](../ai/results/conditions.json); tăng phần Train được dùng từ 60% lên 85%. |
| W3-02 | [OpenCV, hàng đợi, MP4 và WebSocket](system-architecture.md); kiểm thử tiến trình, tải video và quyền sở hữu. |
| W3-03 | [Video](demo/nhan-dien-video.png) và [camera](demo/nhan-dien-camera.png), Web Speech API tiếng Việt. Kiểm thử camera bằng luồng ảnh giả lập của trình duyệt. |
| W3-04 | [API tra cứu, lịch sử và thống kê](api-documentation.md); kiểm thử ràng buộc chủ sở hữu và lưu dữ liệu. |
| W3-05 | [Danh mục, lịch sử và dashboard](demo/lich-su-thong-ke.png); biểu đồ dùng các phiên mô hình thật. |
| W4-01 | [Precision, Recall, mAP Test](../ai/results/results.csv), [Confusion Matrix](../ai/results/test/confusion_matrix.png), [loss](../ai/results/results.png) và [FPS CPU](../ai/results/benchmark.json). Các điều kiện mưa/đêm/mờ/xa/che khuất đã thử là mô phỏng. |
| W4-02 | [API và kiểm thử ảnh/video/camera](../backend/tests/), dung lượng và hàng đợi giới hạn, dọn kết quả video hết hạn. |
| W4-03 | [Giao diện điện thoại](demo/dien-thoai.png), kiểm thử bbox theo tỷ lệ và thông báo. Giọng đọc phụ thuộc thiết bị. |
| W4-04 | [Quyền Admin, mô tả bảo mật, backup](security-report.md); kiểm thử khóa tài khoản và cô lập lịch sử. |
| W4-05 | [Trang quản trị](../frontend/src/pages/Admin.jsx), [Docker Compose](../docker-compose.yml) và [CI](../.github/workflows/ci.yml). Demo chạy cục bộ. |
| W5-01 | [Báo cáo AI](../ai/README.md#đánh-giá-mô-hình), [kịch bản AI](demo-script.md#ai) và [4 câu về AI](quiz/README.md#ai). |
| W5-02 | [API](api-documentation.md), [kiến trúc](system-architecture.md), [kịch bản Backend](demo-script.md#backend) và [4 câu về Backend](quiz/README.md#backend). |
| W5-03 | [Hướng dẫn](user-guide.md), [demo dự phòng](demo/demo-trinh-duyet.webm), [kịch bản giao diện](demo-script.md#giao-diện) và [4 câu về giao diện](quiz/README.md#giao-diện). |
| W5-04 | [ERD](../database/README.md#mô-hình-dữ-liệu), [bảo mật](security-report.md), [kịch bản cơ sở dữ liệu](demo-script.md#cơ-sở-dữ-liệu) và [4 câu về cơ sở dữ liệu](quiz/README.md#cơ-sở-dữ-liệu). |
| W5-05 | [Báo cáo chung](project-report.md), [kịch bản tổng quan](demo-script.md#tổng-quan), [slide](presentation/Traffic-AI.pptx), [20 câu](quiz/) và [hướng dẫn phát hành](deployment.md). |
