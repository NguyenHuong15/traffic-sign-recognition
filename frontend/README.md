# Website Traffic AI

Chạy `npm ci` rồi `npm run dev` từ thư mục này. Vite chuyển tiếp HTTP và WebSocket dưới `/api` sang FastAPI tại cổng 8000. Đặt `TRAFFIC_BACKEND` nếu máy chủ chạy cổng khác. Bản phát hành dùng Nginx chuyển tiếp cùng origin.

`npm test` kiểm thử hiển thị khung theo tỷ lệ, thao tác kéo thả và kết quả rỗng. `npm run build` tạo bản phân phối. Camera yêu cầu localhost hoặc HTTPS cùng quyền của trình duyệt. [Hướng dẫn người dùng](../docs/user-guide.md)

Các trang dùng chung sidebar, header, footer và HTTP client. Giao diện có thông báo cho trạng thái đang tải, lỗi và kết quả rỗng. Khung nhận diện dùng tỷ lệ theo kích thước ảnh gốc để co giãn theo ảnh hiển thị. Cảnh báo tiếng Việt dùng Web Speech API, cho phép tắt và tránh đọc lặp khi giọng đang phát. [Quy chuẩn báo hiệu](https://vanban.chinhphu.vn/?docid=211908&pageid=27160) · [Kịch bản demo](../docs/demo-script.md) · [Kiểm thử giao diện](src/tests/)
