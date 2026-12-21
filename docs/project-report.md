# Báo cáo đồ án Traffic AI

## Mục tiêu và phạm vi

Xây dựng website hỗ trợ học và thử nghiệm nhận diện biển báo Việt Nam. Người dùng đưa ảnh, video hoặc khung camera vào hệ thống, đối chiếu tên và thông tin biển, rồi lưu kết quả. ITS là bối cảnh áp dụng công nghệ để hỗ trợ vận hành giao thông. TSR là một thành phần có thể cung cấp đầu vào cho cảnh báo lái xe trong ADAS. [Dẫn chứng và tài liệu](references.md)

## 2. Phân tích chức năng

### 2.1. Xác định actor

Actor là vai trò bên ngoài tương tác với hệ thống. Biên hệ thống Traffic AI bao gồm giao diện web, API, mô hình YOLO và cơ sở dữ liệu MySQL hoặc SQLite.

| Actor | Vai trò và phạm vi sử dụng |
| --- | --- |
| Khách truy cập | Người chưa đăng nhập. Xem trang chủ, tra cứu danh mục, nhận diện ảnh và tải ảnh kết quả. Có thể đăng ký hoặc đăng nhập để dùng tính năng cá nhân. |
| Người dùng phương tiện | Tài khoản người dùng đã đăng nhập. Nhận diện qua ảnh, video và camera. Có thể bật cảnh báo bằng giọng nói trên camera, quản lý hồ sơ, xem lịch sử và thống kê của mình. |
| Quản trị viên | Tài khoản có quyền quản trị. Sử dụng các chức năng của tài khoản đã đăng nhập và có thêm quyền quản lý tài khoản, biển báo, danh mục và xem thống kê toàn hệ thống. |

### 2.2. Xác định danh sách chức năng

Dấu ✓ biểu thị actor có quyền sử dụng chức năng.

| Nhóm | Chức năng cụ thể | Mức độ | Khách truy cập | Người dùng phương tiện | Quản trị viên |
| --- | --- | --- | :---: | :---: | :---: |
| Nhận diện | Tải ảnh lên, đặt ngưỡng tin cậy, xem và tải ảnh đã đánh dấu khi có kết quả. | Cốt lõi | ✓ | ✓ | ✓ |
| Nhận diện | Tải video lên, theo dõi tiến trình, xem và tải video đã xử lý. | Cốt lõi | — | ✓ | ✓ |
| Nhận diện | Bật camera, cấp quyền và xem kết quả theo khung hình. | Cốt lõi | — | ✓ | ✓ |
| Kết quả | Hiển thị mã, tên, độ tin cậy và ý nghĩa của biển khi có dữ liệu tương ứng. | Cốt lõi | ✓ Qua ảnh | ✓ | ✓ |
| Cảnh báo | Bật hoặc tắt đọc tên biển bằng giọng nói trên camera trực tiếp, tùy khả năng hỗ trợ của thiết bị. | Cốt lõi | — | ✓ | ✓ |
| Tra cứu | Xem trang chủ, tìm biển theo mã hoặc tên, lọc theo danh mục và xem chi tiết. | Hỗ trợ | ✓ | ✓ | ✓ |
| Tài khoản | Đăng ký tài khoản thường. | Hỗ trợ | ✓ | — | — |
| Tài khoản | Đăng nhập bằng tài khoản hiện có để vào luồng tương ứng với vai trò. | Hỗ trợ | ✓ | ✓ | ✓ |
| Tài khoản | Xem hồ sơ, sửa họ tên, đổi mật khẩu và đăng xuất. | Hỗ trợ | — | ✓ | ✓ |
| Lịch sử | Lưu lượt nhận diện vào tài khoản, lọc theo nguồn và khoảng ngày, xem chi tiết và xóa lượt của mình. | Hỗ trợ | — | ✓ | ✓ |
| Thống kê cá nhân | Xem tổng số lượt, số biển đã lưu, kết quả theo ngày và biển thường gặp từ các phiên nhận diện của mình. | Hỗ trợ | — | ✓ | ✓ |
| Quản lý tài khoản | Tìm theo tên hoặc email và khóa hoặc mở khóa tài khoản. | Quản lý | — | — | ✓ |
| Quản lý biển báo | Tìm, thêm biển, sửa tên hoặc ý nghĩa, đổi nhóm, thêm hoặc thay ảnh và ẩn hoặc hiện biển. | Quản lý | — | — | ✓ |
| Quản lý danh mục | Xem, thêm, sửa và xóa danh mục đủ điều kiện. | Quản lý | — | — | ✓ |
| Thống kê hệ thống | Xem số tài khoản, số biển trong danh mục và kết quả nhận diện tổng hợp. | Quản lý | — | — | ✓ |

Quyền xem lịch sử và thống kê cá nhân gắn với chủ tài khoản. Tính năng thống kê nhận diện tổng hợp các phiên dùng mô hình thật. [Phân quyền trên giao diện](../frontend/src/App.jsx) · [API lịch sử](../backend/routers/history.py) · [API quản trị](../backend/routers/admin.py)

### 2.3. Phân chia luồng theo actor

**Khách truy cập**

1. Mở trang chủ và chọn **Danh mục biển báo** hoặc **Hình ảnh**.
2. Với danh mục, nhập tên hoặc mã biển, chọn nhóm nếu cần rồi mở trang chi tiết.
3. Với hình ảnh, tải ảnh lên, chọn ngưỡng tin cậy rồi bấm **Nhận diện**. Xem kết quả và tải ảnh đã đánh dấu khi có phát hiện. Lưu lịch sử yêu cầu một tài khoản đã đăng nhập.
4. Khi mở video, camera, lịch sử hoặc thống kê, hệ thống đưa khách đến trang đăng nhập. Người mới có thể đăng ký rồi vào lại trang đã chọn. [Hướng dẫn người dùng](user-guide.md)

**Người dùng phương tiện**

1. Đăng nhập và chọn nguồn nhận diện.
2. Với ảnh, gửi ảnh rồi xem khung, mã, tên và độ tin cậy. Lượt xử lý được lưu vào lịch sử tài khoản.
3. Với video, gửi video, theo dõi tiến trình rồi xem hoặc tải video kết quả. Hệ thống lưu lượt xử lý khi video hoàn tất.
4. Với camera, bật camera và cấp quyền cho trình duyệt. Có thể bật đọc tên biển. Bấm **Tắt camera** để kết thúc phiên. Hệ thống lưu phiên khi đã xử lý ít nhất một khung hình.
5. Mở **Lịch sử** để lọc, xem hoặc xóa lượt của mình. Mở **Thống kê cá nhân** để xem dữ liệu của tài khoản. Trong **Hồ sơ**, có thể sửa họ tên hoặc đổi mật khẩu. [API ảnh và video](api-documentation.md) · [API camera](../backend/routers/camera.py)

**Quản trị viên**

1. Đăng nhập bằng tài khoản quản trị và mở **Bảng quản trị**.
2. Chọn **Người dùng** để tìm và khóa hoặc mở khóa tài khoản. Chọn **Biển báo** để thêm biển, cập nhật nội dung hoặc ảnh, ẩn hoặc hiện biển. Chọn **Danh mục** để thêm, sửa hoặc xóa danh mục đủ điều kiện.
3. Mở **Tổng quan** để xem thống kê toàn hệ thống. Dùng mục **Thống kê cá nhân** ở thanh điều hướng để xem dữ liệu của tài khoản đang đăng nhập. [Giao diện quản trị](../frontend/src/pages/Admin.jsx) · [Thống kê](../backend/services/history_service.py)

```mermaid
flowchart TD
  G["Khách truy cập"] --> Public["Trang chủ, tra cứu và nhận diện ảnh"]
  G --> Auth["Đăng ký tài khoản thường hoặc đăng nhập"]
  Auth --> Role{"Vai trò của tài khoản sau khi đăng nhập"}
  Role -->|Người dùng| U["Người dùng phương tiện"]
  Role -->|Admin| A["Quản trị viên"]
  U --> Personal["Nhận diện ảnh, video và camera. Hồ sơ, lịch sử và thống kê cá nhân"]
  A --> Personal
  A --> Management["Quản lý tài khoản, biển báo, danh mục và thống kê hệ thống"]
```

## Thiết kế và thực nghiệm

React/Vite/Tailwind hiển thị giao diện responsive và Chart.js tổng hợp lịch sử. FastAPI xử lý HTTP, WebSocket và xác thực. SQLAlchemy lưu dữ liệu trên MySQL. YOLOv8n học hộp và lớp từ VNTS v8, chọn checkpoint bằng Validation trước khi đánh giá Test. [Kiến trúc](system-architecture.md) · [Báo cáo AI](../ai/README.md#đánh-giá-mô-hình) · [Bảng thực nghiệm](../ai/results/results.csv)

### Kết quả đầu ra

Trang nhận diện ảnh đặt ảnh đầu vào cạnh ảnh đầu ra. Mỗi khung trên ảnh đầu ra có số thứ tự để đối chiếu với biển trong danh sách. Phần dưới ảnh cho biết số biển đã nhận diện, mã và tên từng biển, độ tin cậy, vị trí theo pixel và ý nghĩa tra từ cơ sở dữ liệu khi có. Vùng viền xám chưa xác định được mã được đếm riêng. [Giao diện nhận diện ảnh](../frontend/src/pages/ImageDetection.jsx)

## Kết quả và giới hạn

Giao diện hỗ trợ ảnh, video, camera, đọc biển theo khả năng thiết bị, tra cứu, lịch sử và Admin. Dữ liệu biển chưa đại diện đầy đủ mọi đường phố và điều kiện Việt Nam. Khi lớp chỉ có vài ảnh Test, chỉ số lớp có độ bất định cao. Video lấy mẫu và giữ khung giữa các lần suy luận, nên hộp có thể dịch lệch khi camera chuyển động nhanh. Hệ thống nghiên cứu phục vụ minh họa, không thay thế khả năng quan sát của người lái.

## Hướng phát triển

Thu thêm nhóm cảnh quay độc lập cho lớp hiếm và điều kiện mưa, đêm, che khuất. Huấn luyện lâu hơn, thử kích thước đầu vào lớn hơn rồi so sánh trên Validation. Thêm theo dõi đối tượng theo ID để lưu số lần xuất hiện riêng biệt qua nhiều khung. Kiểm thử trên phần cứng và trình duyệt mục tiêu.
