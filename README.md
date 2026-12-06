# Fingerprint Attendance Device with Image Quality Analysis

Đồ án Group 14: ứng dụng desktop Python/Qt dùng cảm biến vân tay ELAN tích hợp laptop, kết hợp điểm danh 1:1 và phân tích chất lượng ảnh.

![Giao diện ứng dụng, hồ sơ trống và chưa thu vân tay](reports/screenshots/qt-home-1366x768-factor-1.png)

## Chức năng

- Quản lý sinh viên và buổi điểm danh.
- Đăng ký 6 lần đặt cùng ngón, kiểm tra tính nhất quán và lưu template cục bộ bằng Windows DPAPI.
- Căn chỉnh ảnh bị lệch/xoay; mẫu mới cần ít nhất 2/6 ảnh tham chiếu đạt ngưỡng. Mẫu hai ảnh cũ vẫn sử dụng được theo thuật toán cũ.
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

Kiểm thử bản Qt và matcher v2 gồm các trường hợp lệch/xoay, mẫu gây nhầm, đăng ký 6 mẫu, tương thích mẫu cũ, hủy/rollback và điểm danh. Smoke test dựng đủ tám trang trên dữ liệu tổng hợp, không gọi WBF capture. Kết quả và giới hạn đo được ghi tại [báo cáo kiểm thử](TEST_REPORT.md). `--diagnose` chỉ liệt kê thiết bị và mở/đóng RAW, không thu ảnh.

## Giới hạn hiện tại

Bản v2 cần đăng ký lại 6 mẫu để sử dụng cách xác minh mới. Đăng ký lại sẽ thay mẫu của phương pháp đang chọn sau khi hoàn tất; hủy hoặc thất bại giữ mẫu cũ. Chưa đo FAR/FRR thật hay mức cải thiện trên nhiều người cho bản này. Ảnh 80 × 80 chỉ chứa một vùng nhỏ: căn chỉnh không khôi phục phần vân nằm ngoài cảm biến.

Q không phải matching score hoặc xác suất đúng người. Q55, pair .45 và các ngưỡng NCC .65/.75/.85 là mặc định chưa hiệu chuẩn. Chưa có liveness hay kiểm chứng chống vân tay giả; đây là nguyên mẫu nghiên cứu.

Matcher v2 tìm góc ±25° từng 1° và dịch ±24 px từng pixel, với vùng chồng lấp ít nhất 70% foreground lớn hơn và tối thiểu 1.024 pixel. Không scale/ghép ảnh. Với 6 mẫu, score quyết định là NCC cao thứ hai; các ngưỡng không được hạ. Khi nghiên cứu, hai nhánh Baseline/Screening phải dùng cùng phiên bản, số mẫu và quy tắc quyết định; protocol khác nhau được tách khi phân tích.

## Dữ liệu và cấu trúc

Repository không chứa database, ảnh vân tay thật, template, log riêng tư, mật khẩu đã lưu, backup hoặc ZIP bàn giao. `.gitignore` chỉ cho phép các tệp mã/tài liệu đã chọn. Khi chạy, dữ liệu được tạo cục bộ tại `final_project/data/private/` và không được Git theo dõi.

```text
final_project/        Entry point, backend, Qt UI và kiểm thử
tools/                Launcher quyền RAW và công cụ kiểm thử
reports/              Hướng dẫn sử dụng và ba ảnh giao diện hồ sơ trống
src/                  Hai source gốc chỉ phục vụ regression test
```

Xem [quy trình thu thật](reports/HUMAN_SENSOR_TEST_PROTOCOL.md), [consent và dữ liệu](reports/CONSENT_AND_DATA_PROTOCOL.md), [thông tin dependency](THIRD_PARTY_NOTICES.md). Tài liệu nghiên cứu cũ và dữ liệu bàn giao được giữ trên máy, không nằm trong bản công khai này.
