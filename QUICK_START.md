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
3. **Đăng ký vân tay:** chọn đúng sinh viên, xác nhận đồng ý → **Bắt đầu đăng ký → Thu mẫu 1 / 6**. Mỗi lần thu phải nhấc rồi đặt lại **cùng ngón**. Mẫu 1–2 đặt giữa; mẫu 3–6 lệch trái, phải, lên, xuống rất nhẹ theo chỉ dẫn. Chờ đủ **6 / 6** và thông báo đã lưu.
4. **Buổi điểm danh:** tạo `BUOI001`, chọn buổi rồi nhấn **Mở buổi**. Buổi mới mặc định đang đóng.
5. **Điểm danh vân tay:** chọn đúng sinh viên/buổi, xác nhận đồng ý → **Quét và điểm danh**. Chỉ thông báo ghi điểm danh thành công mới có bản ghi. Quét lại cùng buổi không thêm dòng trùng.

## Nếu chưa quét được

Giữ cửa sổ thu mẫu ở phía trước. Nếu timeout hoặc hủy, chờ dừng rồi thử lại khi người tham gia còn đồng ý. Nếu RAW vẫn bị từ chối sau launch được phép, lưu mã lỗi và dừng thu; không đổi driver, Windows Hello hoặc hạ bảo vệ cảm biến.

Nếu đã đăng ký trước bản này, vào đăng ký lại cùng sinh viên/phương pháp để tạo bộ 6 mẫu; không cần xóa mẫu trước. Mẫu cũ chỉ được thay khi lần đăng ký mới thành công. Lựa chọn 2 mẫu trong Thông số nghiên cứu dành cho protocol đối chiếu; dùng cùng số mẫu ở cả hai nhánh khi nghiên cứu.

Ảnh nhỏ nên chỉ dịch ngón rất nhẹ, vẫn phủ cảm biến và giữ vùng giữa đầu ngón gần tâm. Khi điểm danh, đặt như hai mẫu đầu. Không khớp thì nhấc hẳn tay rồi thử lại; Q cao chưa chứng minh đúng ngón. Bản 6 mẫu cần được kiểm tra bằng các lượt quét mới, gồm cả đúng ngón và khác ngón.

Đọc [hướng dẫn sử dụng PDF](reports/USER_GUIDE.pdf) hoặc [cài đặt và CLI](INSTALLATION_GUIDE.md). Báo cáo/giáo trình Tkinter cũ trong reports/ và learning_materials/ được giữ như lịch sử, không phải hướng dẫn UI Qt hiện hành.
