# Bắt đầu với ELAN thật

## Mở ứng dụng

1. Mở thư mục dự án đã cài môi trường Python, nháy đúp [START_PROJECT.bat](START_PROJECT.bat).
2. Nếu Windows hiện UAC, tự chấp thuận khi bạn được phép. Dùng cùng tài khoản Windows đang giữ template của ứng dụng. Hủy UAC thì không tự mở app với quyền cao hơn.
3. Xem trạng thái ELAN hoặc nhấn **Kiểm tra cảm biến**. Kiểm tra này không thu ảnh; không cần đặt ngón. `0x80070005` nghĩa là Windows chưa cho quyền RAW, chưa phải quét thành công.

## Xem chất lượng ảnh trước

Vào **Chất lượng ảnh**. Bạn chưa cần đăng nhập quản trị, sinh viên hoặc buổi. Người tham gia xác nhận đồng ý, nhấn **Thu và phân tích**, giữ cửa sổ quét ELAN ở phía trước rồi đặt ngón lên **cảm biến vật lý của laptop**. Không bấm vào hình minh họa để quét.

Xem ảnh vừa thu, ảnh làm mờ, mask và C/F/O/Q. Q cao chỉ nói tới chất lượng ảnh, không xác nhận danh tính. Hủy nếu muốn dừng; chưa có ảnh thì không có số đo thật để hiển thị.

## Điểm danh lần đầu

1. **Mở khóa quản trị:** lần đầu tự tạo và xác nhận mật khẩu ít nhất 8 ký tự. Mật khẩu ứng dụng khác mật khẩu Windows/UAC; không có mật khẩu mặc định.
2. **Sinh viên:** thêm `SV001` cùng họ tên, hoặc chọn sinh viên đã có.
3. **Đăng ký vân tay:** chọn đúng sinh viên, xác nhận đồng ý → **Bắt đầu đăng ký → Thu mẫu 1**. Khi mẫu 1 được nhận, nhấc ngón rồi đặt lại cùng ngón → **Thu mẫu 2**. Chờ thông báo đăng ký thành công.
4. **Buổi điểm danh:** tạo `BUOI001`, chọn buổi rồi nhấn **Mở buổi**. Buổi mới mặc định đang đóng.
5. **Điểm danh vân tay:** chọn đúng sinh viên/buổi, xác nhận đồng ý → **Quét và điểm danh**. Chỉ thông báo ghi điểm danh thành công mới có bản ghi. Quét lại cùng buổi không thêm dòng trùng.

## Nếu chưa quét được

Giữ cửa sổ thu mẫu ở phía trước. Nếu timeout hoặc hủy, chờ dừng rồi thử lại khi người tham gia còn đồng ý. Nếu RAW vẫn bị từ chối sau launch được phép, lưu mã lỗi và dừng thu; không đổi driver, Windows Hello hoặc hạ bảo vệ cảm biến.

Đợt agent hiện nhận ELAN nhưng RAW trả `0x80070005` với token chưa nâng quyền; chưa có live capture mới được xác nhận. Phần mềm không tự thay dữ liệu tổng hợp cho một lượt quét bị lỗi.

Đọc [hướng dẫn sử dụng PDF](reports/USER_GUIDE.pdf) hoặc [cài đặt và CLI](INSTALLATION_GUIDE.md). Báo cáo/giáo trình Tkinter cũ trong reports/ và learning_materials/ được giữ như lịch sử, không phải hướng dẫn UI Qt hiện hành.
