# Legacy regression fixtures

Hai tệp `attendance_core.py` và `elan_quality_v2.py` là mã gốc được giữ để kiểm thử hồi quy và đối chiếu công thức Q. Chúng không phải entry point của sản phẩm.

Chạy ứng dụng bằng `START_PROJECT.bat`; mã hiện hành nằm trong `final_project/`. Test Q thay phần thu ảnh của mã gốc bằng fixture tổng hợp, không cần chạy `elan_view_image.py` hoặc truy cập cảm biến.
