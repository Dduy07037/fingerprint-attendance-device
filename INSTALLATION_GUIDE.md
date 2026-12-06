# Cài đặt và chạy bản Qt chỉ ELAN thật

## Máy hiện tại

Môi trường ứng dụng nằm tại `D:/biometric/.venv`. Dependency gồm NumPy, OpenCV, Pillow và **PySide6-Essentials 6.12.1**; SQLite và ctypes thuộc Python. Giao diện chính dùng Qt; tiến trình thu WBF có cửa sổ Tk riêng để đáp ứng yêu cầu focus. Không cần cài lại môi trường trên máy hiện tại.

Nháy đúp [START_PROJECT.bat](START_PROJECT.bat). Launcher kiểm quyền hiện tại, dùng `pythonw.exe` và yêu cầu UAC nếu cần. Bạn tự chấp thuận khi được phép. [START_ELAN_ADMIN.bat](START_ELAN_ADMIN.bat) là alias của cùng đường mở app. Hủy UAC không tạo dữ liệu ứng dụng. Bản hiện hành không có tùy chọn `--simulation` hoặc đổi nguồn.

## Cài môi trường ở bản sao dự án

Chạy trong PowerShell, tại thư mục dự án đã được sao chép đầy đủ:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r final_project\requirements.txt
```

Cần Windows, WBF và cảm biến ELAN/driver phù hợp. Cài thư viện không bảo đảm thiết bị cho đọc RAW. Không dùng lệnh thay execution policy, driver hoặc Windows Hello để ép việc thu ảnh. Thông tin license Qt nằm ở [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Kiểm tra chỉ đọc

```powershell
Set-Location D:\biometric
.\.venv\Scripts\python.exe final_project\main.py --diagnose
.\tools\start_elan_admin.ps1 -CheckOnly
```

`--diagnose` liệt kê thiết bị, đọc TokenElevation và thử mở/đóng RAW; không capture và không cần đặt ngón. `CheckOnly` chỉ in đường launcher/argument/quyền dự kiến; không mở app hoặc UAC. Trong sandbox, PowerShell con có thể bị hạn chế đọc registry; không đổi policy vì lý do đó.

Lần chẩn đoán gần nhất: ELAN eFSA80SA, unit 3, enumeration thành công, `is_elevated=false`, RAW `0x80070005`. Mở được RAW sau này vẫn chưa chứng minh capture/enrollment/verification trên nhiều người.

## Chọn thư mục dữ liệu

DB mặc định: `final_project\data\private\elan_research.db`. Có thể dùng hồ sơ khác bằng:

```powershell
.\START_PROJECT.bat --data-dir "D:\biometric\my-private-study"
```

Launcher quote đường dẫn có khoảng trắng và giữ lựa chọn khi mở tiến trình được nâng quyền. Không trộn các DB cũ, không sao chép template sang tài khoản Windows khác và không đưa private profile lên kho công khai. DPAPI của template gắn với tài khoản Windows.

## CLI quản lý

CLI không tự mở UAC. Khi cần quyền RAW, người dùng chủ động chạy một terminal được phép bằng cùng tài khoản. Các lệnh quản lý hỏi mật khẩu ứng dụng; lần đầu tạo record mật khẩu, không có mật khẩu mặc định.

```powershell
.\.venv\Scripts\python.exe final_project\main.py student add SV001 --name "Nguyễn Văn An"
.\.venv\Scripts\python.exe final_project\main.py student list
.\.venv\Scripts\python.exe final_project\main.py student update SV001 --name "Nguyễn Văn An"
.\.venv\Scripts\python.exe final_project\main.py session create BUOI001
.\.venv\Scripts\python.exe final_project\main.py session open BUOI001
.\.venv\Scripts\python.exe final_project\main.py session list
.\.venv\Scripts\python.exe final_project\main.py session close BUOI001
```

Đặt `--data-dir PATH` trước `student`/`session` nếu dùng profile riêng. CLI xuất UTF-8 cho tên tiếng Việt khi pipe. Các lệnh này không nhận `matched=True` và không tự tạo attendance.

## Tài liệu đúng phiên bản

[USER_GUIDE.pdf](reports/USER_GUIDE.pdf) và [QUICK_START.md](QUICK_START.md) mô tả Qt real-only. Báo cáo, kiến trúc và giáo trình có mã Tkinter là tài liệu phiên bản trước; không dùng số dòng hay hướng dẫn mô phỏng trong đó cho UI mới. Dữ liệu và source trước redesign được giữ ở audit/pre_dark_qt_revision/. Xem [TEST_REPORT.md](TEST_REPORT.md) cùng audit/ để biết phạm vi kiểm thử đúng phiên bản; lượt 137 test Tkinter cũ không thay thế regression của Qt.
