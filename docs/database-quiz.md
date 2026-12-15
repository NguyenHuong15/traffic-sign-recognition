# Cơ sở dữ liệu · Câu hỏi minigame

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
