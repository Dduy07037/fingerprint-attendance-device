# Fingerprint Attendance Device with Image Quality Analysis

Bản hiện hành dùng **Qt/PySide6 và ELAN thật**, với hai chức năng chính **Điểm danh vân tay** và **Chất lượng ảnh**. Hướng dẫn thao tác nằm ngoài UI tại [hướng dẫn nhanh](../QUICK_START.md), [PDF sử dụng](../reports/USER_GUIDE.pdf) và [cài đặt/CLI](../INSTALLATION_GUIDE.md).

Từ thư mục `D:\biometric`, nháy đúp [START_PROJECT.bat](../START_PROJECT.bat). Launcher kiểm quyền và yêu cầu UAC khi cần; người dùng tự chấp thuận khi được phép, bằng cùng tài khoản Windows bảo vệ template. [START_ELAN_ADMIN.bat](../START_ELAN_ADMIN.bat) là alias cùng đường chạy. Sản phẩm không có mô phỏng hoặc đổi nguồn.

- **Chất lượng ảnh:** đồng ý → Thu và phân tích. Không cần sinh viên, buổi hoặc đăng nhập quản trị. Xem ảnh gốc/làm mờ/mask và C/F/O/Q.
- **Điểm danh:** Mở khóa quản trị → thêm sinh viên → đăng ký hai mẫu cùng ngón → tạo/mở buổi → chọn sinh viên/buổi → đồng ý → Quét và điểm danh. Luồng xác minh 1:1 không thêm dòng trùng.

Giữ cửa sổ quét riêng ở phía trước và đặt ngón lên cảm biến vật lý khi được yêu cầu. Kiểm tra cảm biến chỉ enum/mở/đóng RAW, không thu ảnh. Chẩn đoán 06/12/2026 nhận ELAN eFSA80SA unit 3 nhưng token agent chưa elevated và RAW trả `0x80070005`; chưa có capture/enrollment/verification ELAN mới được xác nhận. Không đổi driver hoặc Windows Hello để ép thu.

Chạy kiểm thử từ thư mục gốc:

```powershell
.\.venv\Scripts\python.exe tools\run_tests.py
```

Kiểm thử dùng profile tạm và dữ liệu tổng hợp/mock trong mã test; không thay nguồn dữ liệu trong sản phẩm. PASS phần mềm không chứng minh FAR/FRR thật. Đọc [TEST_REPORT.md](../TEST_REPORT.md) để xem phạm vi đúng phiên bản.

Template dẫn xuất thật vẫn nhạy cảm và dùng DPAPI theo tài khoản Windows. Không đọc/xóa template Windows Hello, không lưu ảnh gốc thành tệp trong luồng thu hiện tại và không tải sinh trắc lên mạng. Xem [README](../README.md) để biết phạm vi bản công khai; tài liệu nghiên cứu cũ và các backup được giữ riêng trên máy.
