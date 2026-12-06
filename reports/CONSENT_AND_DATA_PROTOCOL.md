# Consent và quản lý dữ liệu cục bộ

Trước khi thu, giải thích: đây là nghiên cứu đại học về chất lượng ảnh lúc đăng ký và xác minh 1:1. Tham gia tự nguyện; có thể từ chối, dừng hoặc yêu cầu xóa template của ứng dụng. Không ảnh hưởng đăng nhập Windows. Không thu từ kho Windows Hello đã đăng ký.

Mẫu giải thích cho người tham gia: “Ứng dụng thu mẫu vân tay bạn chủ động đặt lên cảm biến để đo chất lượng và thử so khớp. Ảnh gốc dùng trong bộ nhớ, không được lưu thành file. Bộ tham chiếu mặc định có 6 lần thu cùng ngón; protocol đối chiếu có thể dùng 2 lần. Các mẫu dẫn xuất có cấu trúc đường vân được mã hóa cục bộ theo tài khoản Windows. Chúng vẫn là dữ liệu nhạy cảm. Nhật ký có mã participant, điểm số, kết quả và thời gian. Không tải lên dịch vụ bên ngoài. Bạn có thể dừng và yêu cầu xóa dữ liệu đăng ký.”

Chỉ tick ô consent sau khi người tham gia đã hiểu và đồng ý. Bảng participants ghi timestamp xác nhận bởi người vận hành; nó không thay chữ ký/biểu mẫu nếu trường yêu cầu. Không đặt tên thật trong participant ID. Thống nhất nhãn ngón RI/LI trước khi thu và duy trì nhất quán.

Quy định vận hành đề xuất: giữ template đến khi hoàn tất đánh giá và chấm đồ án, sau đó xóa hoặc sớm hơn nếu người tham gia yêu cầu; cần thống nhất ngày cụ thể trước đợt thu. Lưu danh sách liên hệ/consent nếu cần tại nơi riêng, không cùng CSV nghiên cứu. Không lưu thêm ảnh gốc nếu chưa xác định lý do và có đồng ý riêng.

Quy trình xóa: mở khóa quản trị, vào Đăng ký vân tay, chọn đúng mã sinh viên rồi nhấn Xóa mẫu; kiểm tra danh sách không còn phương pháp đã đăng ký. Hủy đăng ký đang dở trước khi xóa. Xem và xử lý các bản sao lưu độc lập, export có participant và nhật ký theo yêu cầu đã thống nhất. secure_delete không bảo đảm xóa mọi dấu vết trên SSD. DB và template thuộc ứng dụng; không thao tác Windows Hello.

Kiểm tra trước chia sẻ: bỏ DB/private, template, backup, ảnh/screenshot chứa vân tay, log cá nhân và ZIP gốc có thông tin nhóm. .gitignore giúp giảm commit nhầm nhưng không bảo vệ file đã được chia sẻ hoặc đã được track trước đó.
