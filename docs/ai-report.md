# Báo cáo AI

AI là phạm vi rộng của các hệ thống thực hiện tác vụ nhận thức. Machine Learning học quy luật từ ví dụ. Deep Learning dùng mạng nhiều tầng. Computer Vision ứng dụng các phương pháp này trên ảnh và video. Traffic AI dùng phát hiện đối tượng, đầu ra là hộp và lớp trên toàn ảnh.

Chọn YOLOv8n vì mô hình nhỏ gọn và có đường xuất ONNX chạy CPU. Nguồn VNTS v8 có 2.786 ảnh sau lọc và 23 lớp. Các khung gần nhau được gom trước khi chia 1.948/559/279. Mỗi hộp YOLO lưu tâm, rộng và cao theo tỷ lệ ảnh. Chặn phép lật làm đổi nghĩa mũi tên hoặc hướng rẽ.

Chạy hai biến thể trên CPU với weights YOLOv8n khởi tạo sẵn. Chọn bản bằng mAP50–95 trên Validation rồi dùng Test giữ riêng. [So sánh lượt chạy](../ai/results/comparison.json) · [Precision, Recall, mAP](../ai/results/results.csv) · [Benchmark](../ai/results/benchmark.json)

Precision là tỷ phần dự đoán đúng trong các dự đoán. Recall là tỷ phần biển được phát hiện trong các biển có nhãn. mAP50 dùng ngưỡng IoU 0,5. mAP50–95 trung bình qua nhiều mức IoU. Thử ánh sáng yếu, hiệu ứng mưa, mờ, giảm độ phân giải và che một phần hộp là mô phỏng tái lập. [Kết quả mô phỏng](../ai/results/conditions.json)
