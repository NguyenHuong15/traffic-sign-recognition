# Minh chứng kiểm thử

| Chức năng | Minh chứng |
| --- | --- |
| Mô hình YOLO | [Dataset và hướng dẫn tái tạo](../ai/README.md), [kết quả Test](../ai/results/results.csv), [ma trận nhầm lẫn](../ai/results/test/confusion_matrix.png) và [benchmark CPU](../ai/results/benchmark.json). |
| Tài khoản và dữ liệu | [Kiểm thử tài khoản, đổi mật khẩu, thu hồi phiên, quyền Admin và sở hữu lịch sử](../backend/tests/test_integration.py). Schema thử trên MariaDB. Website Docker chạy MySQL 8.4. |
| Ảnh | [Ảnh, bbox, độ tin cậy và tải ảnh kết quả](demo/nhan-dien-anh.png). Backend đối chiếu lớp `P.127-40` với ID 6. |
| Video và camera | [Video có tiến trình và tải xuống](demo/nhan-dien-video.png), [camera với frame thử VNTS](demo/nhan-dien-camera.png). Kiểm thử HTTP, HTTPS, WebSocket và WSS. |
| Website | [Trang chủ](demo/trang-chu.png), [dashboard](demo/lich-su-thong-ke.png), [bố cục điện thoại](demo/dien-thoai.png) và [bản quay trình duyệt](demo/demo-trinh-duyet.webm). |
| Triển khai và tài liệu | [Chạy Docker](deployment.md), [hướng dẫn người dùng](user-guide.md), [slide](presentation/Traffic-AI.pptx) và [minigame 20 câu](quiz/). |

Tập Test gồm 279 ảnh và 730 khung. Mô hình đạt mAP50 là 0,314 và mAP50–95 là 0,197. Benchmark ONNX trên CPU đo khoảng 22,7 ms/ảnh, gồm tiền xử lý, suy luận và lọc khung, ngoại trừ thời gian đọc tệp. Các thử nghiệm về điều kiện xấu dùng ảnh biến đổi có kiểm soát. Giọng nói tiếng Việt phụ thuộc giọng được cài trên thiết bị.
