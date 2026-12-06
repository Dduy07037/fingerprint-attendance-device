# Dependency và thông tin license Qt

Bản desktop hiện dùng **PySide6-Essentials 6.12.1** cùng **shiboken6 6.12.1**. Metadata cài tại máy ghi biểu thức `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Đây là thông tin từ wheel đang dùng; không phải tuyên bố đã mua Qt Commercial.

Nguồn cục bộ:

- PySide6-Essentials METADATA sau khi cài: `.venv/Lib/site-packages/pyside6_essentials-6.12.1.dist-info/METADATA`.
- shiboken6 METADATA sau khi cài: `.venv/Lib/site-packages/shiboken6-6.12.1.dist-info/METADATA`.
- Tệp License-File mà hai metadata khai báo: `licenses/LicenseRef-Qt-Commercial.txt` trong mỗi thư mục dist-info. Sự hiện diện của tệp này không chứng minh dự án có giấy phép thương mại.

Qt cung cấp các lựa chọn thương mại và mã nguồn mở, gồm LGPL v3 trong những điều kiện tương ứng; một số module Qt có giấy phép GPL riêng. Vì vậy cần đối chiếu các module thực sự sử dụng khi đóng gói. Xem [Qt Licensing](https://doc.qt.io/qt-6/licensing.html), [Qt for Python Commercial Use](https://doc.qt.io/qtforpython-6/commercial/index.html) và [Third-party licenses của Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html).

Đợt này chạy từ source và môi trường Python cục bộ; chưa tạo hay phân phối installer/binary độc lập. Tệp này ghi nhận dependency và nguồn license, không xác nhận một gói phân phối đã hoàn tất mọi nghĩa vụ license. Khi tạo gói phát hành, cần giữ các notice/license áp dụng cho đúng thư viện và thành phần đi kèm.

NumPy, OpenCV và Pillow tiếp tục được dùng cho xử lý ảnh. License và notice gốc nằm trong các package/dist-info tương ứng của môi trường cài đặt; đợt redesign không sửa mã của các thư viện này.
