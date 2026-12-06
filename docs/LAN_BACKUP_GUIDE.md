# Khởi động LAN trên Windows

Nhánh V3 đang phát triển và chỉ dùng để tổng duyệt kỹ thuật. Chuẩn bị Python 3 và cài các gói trong `requirements.txt` trên máy chủ LAN khi còn Internet.

1. Kết nối máy điều hành, máy sân khấu và sáu máy đội thi vào mạng nội bộ riêng của địa điểm thi.
2. Mở `Start-LAN.cmd` trên máy chủ. Lần đầu ứng dụng tạo tệp mã riêng `private/lan-v3.json`. Giữ tệp này trên máy điều hành và chỉ phát mã phù hợp cho từng thiết bị. Cho phép Windows Firewall nhận kết nối trên mạng riêng nếu được hỏi.
3. Máy chủ mở `http://localhost:8000`. Máy khác nhập địa chỉ IPv4 của máy chủ, dùng cổng 8000. Chọn vai trò và nhập mã riêng.
4. Trên máy sân khấu, bấm kích hoạt loa rồi mở toàn màn hình. Trên máy điều hành, chọn một câu vòng 1, chiếu trước hiệu lệnh và kiểm tra đủ sáu đội nộp.
5. Khi mất kết nối, giữ nguyên tiến trình cho tới khi máy đội kết nối lại. Dùng nút tạm dừng nếu đồng hồ đang chạy. Sau khi sửa kết nối, tiếp tục đồng hồ hoặc áp dụng quyết định hủy và thay câu của BGK.

Dữ liệu LAN nằm cạnh tệp cấu hình, có thể tải bản sao ký số từ máy điều hành. Khi chuyển một buổi thi từ máy chủ khác, bản sao yêu cầu cùng chế độ, ngân hàng và khóa sao lưu. Việc chuyển đổi Render sang Windows giữa buổi thi chưa được nghiệm thu. Chỉ dùng HTTP trong mạng LAN riêng do ban tổ chức kiểm soát.

## Xử lý nhanh tại sân khấu

| Tình huống | Thao tác |
| --- | --- |
| Một đội mất mạng giữa lượt | Tạm dừng, chờ thiết bị kết nối lại bằng đúng mã. Nếu không còn công bằng, dùng nút hủy và thay câu hoặc hình theo quyết định BGK. |
| Máy sân khấu không phát tiếng | Kiểm tra máy điều hành đã bật âm thanh, sân khấu đã kích hoạt loa và Windows chọn đúng thiết bị xuất. |
| Render báo lỗi tạm thời | Kiểm tra `/health` và trạng thái nguồn. Nếu không hồi phục, đối chiếu bản sao gần nhất và chuyển sang máy LAN đã chuẩn bị. |
| Hình hoặc từ khóa bị lộ | Hủy hình hiện tại, nhập lý do BGK xác nhận rồi dùng hình dự phòng. |
| Điểm có khiếu nại | Giữ nguyên hiện trạng, đối chiếu nhật ký và bản sao. Chỉ điều chỉnh điểm theo quyết định BGK và ghi rõ lý do. |
