# Báo cáo đồ án Traffic AI

## Mục tiêu và phạm vi

Xây dựng website hỗ trợ học và thử nghiệm nhận diện biển báo Việt Nam. Người dùng đưa ảnh, video hoặc khung camera vào hệ thống, đối chiếu tên và thông tin biển, rồi lưu kết quả. ITS là bối cảnh áp dụng công nghệ để hỗ trợ vận hành giao thông. TSR là một thành phần có thể cung cấp đầu vào cho cảnh báo lái xe trong ADAS. [Dẫn chứng và tài liệu](references.md)

## Thiết kế và thực nghiệm

React/Vite/Tailwind hiển thị giao diện responsive và Chart.js tổng hợp lịch sử. FastAPI xử lý HTTP, WebSocket và xác thực. SQLAlchemy lưu dữ liệu trên MySQL. YOLOv8n học hộp và lớp từ VNTS v8, chọn checkpoint bằng Validation trước khi đánh giá Test. [Kiến trúc](system-architecture.md) · [Báo cáo AI](ai-report.md) · [Bảng thực nghiệm](../ai/results/results.csv)

## Kết quả và giới hạn

Giao diện hỗ trợ ảnh, video, camera, đọc biển theo khả năng thiết bị, tra cứu, lịch sử và Admin. Dữ liệu biển chưa đại diện đầy đủ mọi đường phố và điều kiện Việt Nam. Khi lớp chỉ có vài ảnh Test, chỉ số lớp có độ bất định cao. Video lấy mẫu và giữ khung giữa các lần suy luận, nên hộp có thể dịch lệch khi camera chuyển động nhanh. Hệ thống nghiên cứu phục vụ minh họa, không thay thế khả năng quan sát của người lái.

## Hướng phát triển

Thu thêm nhóm cảnh quay độc lập cho lớp hiếm và điều kiện mưa, đêm, che khuất. Huấn luyện lâu hơn, thử kích thước đầu vào lớn hơn rồi so sánh trên Validation. Thêm theo dõi đối tượng theo ID để lưu số lần xuất hiện riêng biệt qua nhiều khung. Kiểm thử trên phần cứng và trình duyệt mục tiêu.
