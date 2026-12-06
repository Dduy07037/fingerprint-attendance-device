# Fingerprint Attendance Device with Image Quality Analysis

Đồ án Group 14: ứng dụng desktop Python/Qt dùng cảm biến vân tay ELAN tích hợp laptop, kết hợp điểm danh 1:1 và phân tích chất lượng ảnh.

![Giao diện ứng dụng, hồ sơ trống và chưa thu vân tay](reports/screenshots/qt-home-1366x768-factor-1.png)

## Chức năng

- Quản lý sinh viên và buổi điểm danh.
- Đăng ký hai mẫu cùng ngón, kiểm tra tính nhất quán và lưu template cục bộ bằng Windows DPAPI.
- Xác minh 1:1, chỉ ghi nhận khi khớp và buổi đang mở; chống điểm danh trùng.
- Hiển thị ảnh gốc 80 × 80, ảnh xử lý, mask và các chỉ số C, F, O, Q.
- Ghi nhật ký, xuất CSV và chuẩn bị thực nghiệm Baseline/Screening.
- Giao diện tối, thu gọn thông số nghiên cứu, hỗ trợ giảm chuyển động và độ trong suốt.

Sản phẩm chỉ dùng ELAN thật. Ảnh tổng hợp trong bộ test được tiêm vào fixture tạm, không phải một chế độ sử dụng của ứng dụng.

## Cài đặt và chạy

Yêu cầu Windows, Python 3.12 và cảm biến/driver hỗ trợ Windows Biometric Framework RAW.

```powershell
git clone https://github.com/Dduy07037/fingerprint-attendance-device.git
cd fingerprint-attendance-device
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r final_project\requirements.txt
.\START_PROJECT.bat
```

Launcher yêu cầu UAC khi cần. Người dùng tự chấp thuận bằng cùng tài khoản Windows đang bảo vệ template. Không thay driver hoặc tắt Windows Hello để ép quyền RAW.

Bản clone mới không có database và mật khẩu quản trị. Bấm **Mở khóa quản trị** để tự tạo mật khẩu ứng dụng ít nhất 8 ký tự. Mật khẩu này khác Windows/UAC. Với database cũ, ứng dụng tiếp tục dùng mật khẩu đã lưu.

Hướng dẫn riêng: [bắt đầu sử dụng](QUICK_START.md), [cài đặt và CLI](INSTALLATION_GUIDE.md), [PDF](reports/USER_GUIDE.pdf), [Word](reports/USER_GUIDE.docx).

## Kiểm thử

Từ thư mục gốc repository:

```powershell
.\.venv\Scripts\python.exe tools\run_tests.py
.\.venv\Scripts\python.exe tools\gui_smoke.py
.\.venv\Scripts\python.exe final_project\main.py --diagnose
```

Lượt kiểm tra bản Qt ngày 06/12/2026 đạt **152/152 PASS**. Smoke test dựng đủ tám trang và chạy enrollment → attendance → duplicate → quality trên dữ liệu tổng hợp, không gọi WBF capture. Xem [báo cáo kiểm thử](TEST_REPORT.md). `--diagnose` chỉ liệt kê thiết bị và mở/đóng RAW, không thu ảnh.

## Giới hạn hiện tại

Lần kiểm tra phần cứng nhận ELAN eFSA80SA nhưng tiến trình chưa nâng quyền trả `0x80070005` khi mở RAW. Chưa xác nhận quét ELAN mới, enrollment/verification nhiều người hay FAR/FRR thật. Có mã thu ảnh WBF và luồng focus/timeout/hủy; cần người đồng ý trực tiếp quét để kiểm chứng.

Q không phải matching score hoặc xác suất đúng người. Q55, pair .45 và các ngưỡng NCC .65/.75/.85 là mặc định chưa hiệu chuẩn. Chưa có liveness hay kiểm chứng chống vân tay giả; đây là nguyên mẫu nghiên cứu.

## Dữ liệu và cấu trúc

Repository không chứa database, ảnh vân tay thật, template, log riêng tư, mật khẩu đã lưu, backup hoặc ZIP bàn giao. `.gitignore` chỉ cho phép các tệp mã/tài liệu đã chọn. Khi chạy, dữ liệu được tạo cục bộ tại `final_project/data/private/` và không được Git theo dõi.

```text
final_project/        Entry point, backend, Qt UI và kiểm thử
tools/                Launcher quyền RAW và công cụ kiểm thử
reports/              Hướng dẫn sử dụng và ba ảnh giao diện hồ sơ trống
src/                  Hai source gốc chỉ phục vụ regression test
```

Xem [quy trình thu thật](reports/HUMAN_SENSOR_TEST_PROTOCOL.md), [consent và dữ liệu](reports/CONSENT_AND_DATA_PROTOCOL.md), [thông tin dependency](THIRD_PARTY_NOTICES.md). Tài liệu nghiên cứu cũ và dữ liệu bàn giao được giữ trên máy, không nằm trong bản công khai này.
