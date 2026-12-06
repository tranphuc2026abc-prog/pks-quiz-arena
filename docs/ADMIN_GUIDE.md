# Điều hành bản tổng duyệt V3

## Khai báo giám khảo

Đặt `PKS_JUDGE_COUNT` từ 1 đến 15. Nếu giám khảo dùng thiết bị riêng, đặt `PKS_JUDGE_CODES` là danh sách mã riêng ngăn cách bằng dấu phẩy, theo đúng thứ tự phiếu. Khi chỉ dùng phiếu giấy, đặt số giám khảo và để trống danh sách mã. Giữ mã và khóa sao lưu bên ngoài kho mã nguồn.

## Khởi động

Chọn **Chiếu câu để MC đọc**. Sau hiệu lệnh, bấm **Phát hiệu lệnh · 15 giây**. Khi đủ sáu đội nộp hoặc hết giờ, bấm **Công bố đáp án**. Nếu BGK quyết định hủy, chọn câu dự phòng và bấm **Hủy và thay câu vòng 1**, sau đó nhập lý do.

## Vượt chướng ngại vật

Cho sáu đội lần lượt bốc thăm và thực hiện theo thứ tự số hình. Đội chủ chọn gợi ý, điều hành phát hiệu lệnh và ghi nhận đúng hoặc sai theo BGK. Dùng các nút xuất hiện theo tiến trình để mở cướp gợi ý, công bố đáp án và đoán từ khóa. Nếu lộ từ khóa, bấm **Hủy và thay hình** với lý do đã được BGK xác nhận. Bộ gợi ý thử nghiệm được đánh dấu tổng duyệt. Chế độ chính thức yêu cầu ngân hàng riêng qua `PKS_OBSTACLE_PATH`.

## Về đích

Khi đến lượt, đội tự bốc thăm tình huống. Hệ thống chạy hai phút hội ý rồi chờ điều hành bấm **Bắt đầu trình bày**. Đồng hồ trình bày tối đa ba phút. Nếu đội kết thúc phần trình bày sớm, bấm **Kết thúc trình bày**.

Giám khảo gửi điểm trực tiếp hoặc điều hành nhập từng phiếu giấy theo số phiếu. Khi đủ phiếu, bấm **Công bố điểm Về đích** rồi chuyển đội tiếp theo. Hệ thống giữ nguyên từng phiếu và điểm công bố trong bản sao tải từ tài khoản điều hành.

## Sao lưu

Tải bản sao sau khi công bố điểm mỗi vòng. Dùng cùng khóa, ngân hàng và chế độ khi phục hồi. Dùng tệp trạng thái riêng khi chuyển từ bản tổng duyệt cũ sang V3. Xem hướng dẫn LAN để chuẩn bị máy chủ tại địa điểm thi.


## Thay ngân hàng Vòng 1 và Vòng 3

Trước khi bắt đầu, tải mẫu Excel trong mục **Ngân hàng câu hỏi**. Nhập 10 câu Khởi động chính, 12 câu dự phòng, 6 tình huống chính và 6 tình huống dự phòng. Giữ nguyên tên trang tính và tiêu đề. Cột đáp án dùng A, B, C hoặc D. Bấm chọn tệp để hệ thống kiểm tra và cập nhật ngân hàng. Khi dùng JSON, hai khóa gốc là `main` và `reserve`; mỗi khóa có mảng `1` (text, options, correct) và mảng `3` (text, guide).

Bộ Vòng 2 và câu phụ dùng tệp riêng trên máy chủ qua `PKS_OBSTACLE_PATH` và `PKS_TIE_PATH`. Mỗi hình có một từ khóa, bốn cặp gợi ý / đáp án và bốn mảnh JPEG theo thứ tự trên trái, trên phải, dưới trái, dưới phải. Không đưa tệp chính thức vào repository công khai.

## Chung cuộc

Sau khi công bố điểm Về đích cho cả sáu đội, bấm **Tổng hợp và phân hạng**. Nếu đồng điểm, điều hành phát hiệu lệnh câu phụ và công bố kết quả từng lượt. Xuất Excel, CSV, JSON hoặc in sau khi chốt hết hạng từ 1 đến 6.
