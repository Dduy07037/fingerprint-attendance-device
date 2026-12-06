# Kiểm thử ELAN cần người trực tiếp quét — HUMAN INPUT REQUIRED

**Chưa có đánh giá phần cứng cho matcher v2 và bộ 6 mẫu.** Các bước và bảng dưới đây là phép kiểm tra cần thực hiện cho bản mới, không phải kết quả đã đo. Những lượt quét của phiên bản trước không thay thế phép đo này.

Quy trình này đã đối chiếu với bản Qt chỉ ELAN thật ngày 06/12/2026. Hướng dẫn ngắn: [QUICK_START.md](../QUICK_START.md). Quyền riêng tư, lưu giữ và xóa: [CONSENT_AND_DATA_PROTOCOL.md](CONSENT_AND_DATA_PROTOCOL.md).

## A. Khởi chạy bản Qt chỉ ELAN thật và kiểm quyền RAW

1. Giải thích mục đích, loại dữ liệu và quyền dừng/xóa; chỉ tiếp tục khi người tham gia đồng ý. Dùng mã ẩn danh và hồ sơ pilot phù hợp; không ghi đè dữ liệu người dùng đang có.
2. Mở **START_PROJECT.bat**. Launcher chỉ ELAN thật, yêu cầu UAC nếu cần. Người dùng tự xem/chấp thuận khi được phép, bằng cùng tài khoản Windows bảo vệ mẫu. Hủy UAC thì ghi chưa thực hiện. Không có thao tác đổi nguồn trong sản phẩm hiện hành.
3. Trong **Cài đặt**, chọn **Kiểm tra cảm biến**. Ghi thời điểm, mã HRESULT và trạng thái quyền quản trị được chẩn đoán. Thao tác này chỉ enum và mở/đóng RAW, không thu ảnh. `0x00000000` chỉ chứng minh mở RAW được trong lần kiểm tra đó.
4. Nếu đã chạy trực tiếp main.py không nâng quyền và RAW bị chặn, đóng bản thường, tự mở [START_PROJECT.bat](../START_PROJECT.bat) khi được phép; [START_ELAN_ADMIN.bat](../START_ELAN_ADMIN.bat) là alias. **Người dùng tự xem và chấp thuận UAC**, bằng cùng tài khoản Windows bảo vệ mẫu đã lưu. Không nhờ agent bấm chấp thuận. Hủy UAC thì ghi chưa thực hiện, không ghi PASS.
5. Trong bản vừa mở, chạy lại **Kiểm tra cảm biến**. Nếu RAW vẫn bị từ chối dù đã khởi chạy được phép, lưu nguyên mã lỗi, ghi **BLOCKED BY RAW ACCESS** và dừng phần thu. Driver/chính sách thiết bị có thể tiếp tục chặn; không thay driver, tắt Windows Hello hoặc giảm bảo vệ cảm biến.

## B. Kiểm tra chức năng Phân tích chất lượng ảnh trước

Không cần thêm sinh viên, tạo buổi hoặc đăng nhập quản trị cho phép thử này.

1. Mở **Chất lượng ảnh**, xác nhận đồng ý rồi nhấn **Thu và phân tích**.
2. Cửa sổ **Thu vân tay – Fingerprint Attendance Device** sẽ mở. Giữ cửa sổ đó ở phía trước; nếu còn chờ focus thì bấm vào cửa sổ. Sau đó đặt nhẹ đầu ngón lên **cảm biến vân tay vật lý của laptop** và giữ yên. Ảnh trong app chỉ hiển thị kết quả, không phải chỗ đặt ngón. Không giả định vị trí cảm biến khi chưa xác định model.
3. Ghi nhận có ảnh mới ở nguồn ELAN hay không; xem ba ảnh gốc 80 × 80/làm mờ/mask và C/F/O/Q. Ghi thời điểm, lỗi hoặc timeout thực tế. Q cao không chứng minh đúng người.
4. Chọn **Xóa ảnh**, kiểm tra ảnh và chỉ số được gỡ. Chỉ lưu số đo/log cần thiết; không chụp hoặc xuất ảnh vân tay nếu chưa có đồng ý riêng.
5. Thử **Hủy** ở cửa sổ thu, hoặc **Dừng quét** trong trang đang thu. Kiểm tra không phát sinh attendance/template. Thử không đặt ngón để quan sát timeout; ghi lỗi thu riêng với không khớp.

Chỉ chuyển sang enrollment khi thu được ảnh thật đủ để kiểm tra. Một cửa sổ thu xuất hiện hoặc RAW mở được chưa đủ để đánh dấu capture PASS.

## C. Đăng ký 6 mẫu rồi kiểm tra điểm danh

1. Chọn **Mở khóa quản trị** và tự tạo/nhập mật khẩu ứng dụng. Không có mật khẩu mặc định; không dùng mật khẩu thử trong mã test làm mật khẩu thật.
2. Vào **Sinh viên**, tạo mã tham chiếu ẩn danh còn trống, ví dụ `P01_RI`. Thêm mã chưa tạo template.
3. Vào **Đăng ký vân tay**, chọn đúng mã. Nếu làm pilot nghiên cứu, kiểm tra các trường **Người tham gia** `P01`, **Ngón tay** `RI`, **Giai đoạn** Pilot và **Phương pháp** đã chọn. Không đổi phase của participant đã dùng; nếu trùng mã thì chọn mã mới theo protocol.
4. Giữ **Số lần đặt ngón = 6**, xác nhận đồng ý → **Bắt đầu đăng ký → Thu mẫu 1 / 6**. Mỗi lần thu nhấc tay rồi đặt lại **cùng ngón**. Mẫu 1–2 ở giữa; mẫu 3–6 lệch trái, phải, lên, xuống rất nhẹ theo chỉ dẫn, vẫn phủ cảm biến.
5. Ghi retry, Q và lỗi của từng lần. Chỉ sau thông báo **đã lưu, 6 / 6** mới có template mới. Đăng ký lại không cần xóa mẫu cũ; thử hủy giữa chừng để kiểm tra mẫu cũ còn nguyên. Không sửa ngưỡng hoặc gán MATCH để làm demo đi qua.
6. Vào **Buổi điểm danh**, tạo/chọn buổi thử riêng, nhấn **Mở buổi** và kiểm tra **Đang mở** trong bảng.
7. Vào **Điểm danh vân tay**, chọn đúng sinh viên, buổi và phương pháp, đồng ý rồi **Quét và điểm danh** bằng probe mới, đặt gần tâm như mẫu 1–2. Ghi score, threshold, số mẫu đạt, Q, thời gian và kết quả thật. Với 6 mẫu, score quyết định là cao thứ hai; cần ít nhất 2 mẫu đạt ngưỡng.
8. Nếu lần đầu được ghi nhận, quét lại trong cùng buổi để kiểm tra duplicate không thêm dòng. Buổi đóng phải chặn điểm danh. Thử ngón khác có consent trong buổi mở khác hoặc ở Thực nghiệm; không khớp/lỗi thu/hủy không được tạo attendance.

## D. Kiểm tra matching nhỏ trước khi thu đại trà

Vào **Thực nghiệm**, dùng pilot; chưa bắt đầu evaluation. Với một tham chiếu đã đăng ký, thử ít nhất 10 probe mới đúng ngón và 10 probe khác ngón/người có đồng ý. Khai báo đúng **Người thực tế**, **Ngón thực tế**, **Mã đối chiếu**, giai đoạn và cách đặt ngón. Nhấn **Xác minh**; các lượt này không tạo attendance.

Xuất phân tích để xem phân bố score và các mẫu số, kể cả acquisition failure, processing failure và cancellation. Đúng người nhưng NO_MATCH là một quan sát cần ghi; khác người nhưng MATCH là lỗi chấp nhận nhầm cần giữ và phân tích. Không điều chỉnh nhãn ground truth theo kết quả matcher.

Để kiểm tra cải thiện, thu probe mới ở vị trí giữa và lệch nhẹ; không dùng lại ảnh enrollment làm probe. Thử v1/v2 trong các profile pilot riêng với số lần thu và điều kiện được ghi rõ. Không gộp score hoặc FAR/FRR của v1 hai mẫu với v2 sáu mẫu. Khi so sánh riêng tác dụng lọc Q, Baseline và Screening phải cùng matcher, số mẫu và quy tắc quyết định; chỉ khác bước lọc Q. Không thay phiên bản/ngưỡng khi evaluation đã bắt đầu.

Đây là kiểm tra tính khả thi nhỏ, không thay pilot 100 ảnh, hiệu chuẩn riêng genuine/impostor hoặc 1.440 lượt đánh giá. Nếu phân bố chồng lấp lớn, báo giới hạn NCC/ảnh 80 × 80, không dùng app để quyết định điểm danh có hệ quả thực tế. Khóa protocol và tham chiếu trước evaluation.

## E. Kết thúc và bằng chứng

Hủy enrollment còn dở trước khi xóa. Vào **Đăng ký vân tay → Xóa mẫu** khi hết mục đích đã đồng ý; xử lý các backup độc lập theo cùng thỏa thuận. Không xóa danh tính Windows Hello. Xuất nhật ký số liệu cục bộ khi cần; không xuất template hay đưa dữ liệu cá nhân lên dịch vụ công khai.

| Phép thử còn chờ | Bằng chứng cần ghi | Trạng thái hiện tại | Đường dẫn bằng chứng |
|---|---|---|---|
| Khởi chạy được phép và mở RAW | Tài khoản phù hợp, elevation, HRESULT, thời điểm; không ghi mật khẩu | HUMAN INPUT / AUTHORIZED LAUNCH REQUIRED | Chưa có |
| Thu ảnh thật và phân tích Q | Nguồn ELAN, ảnh mới, C/F/O/Q và trạng thái capture | HUMAN INPUT REQUIRED | Chưa có |
| Hủy/timeout thu thật | Lỗi/hủy đúng và không tạo template/attendance | HUMAN INPUT REQUIRED | Chưa có |
| Enrollment thật sáu mẫu | Sáu lần đặt độc lập cùng ngón, retry, Q/pair score, hủy/giữ mẫu cũ | HUMAN INPUT REQUIRED | Chưa có |
| Genuine/impostor mới | Trial thật có actual participant/finger, score và ground truth | HUMAN INPUT REQUIRED | Chưa có |
| Điểm danh thật từ đầu đến cuối | Kết quả matcher thực tế; nếu ghi thành công thì đúng một attendance row | HUMAN INPUT REQUIRED | Chưa có |
| Duplicate, buổi đóng và xóa mẫu | Không ghi trùng/ghi buổi đóng; xóa đúng mẫu ứng dụng | HUMAN INPUT REQUIRED | Chưa có |

Mọi ngưỡng còn chưa hiệu chuẩn. Một vài lần thành công không đủ chứng minh FAR/FRR tốt hay đạt mục tiêu giảm FRR 30%.

