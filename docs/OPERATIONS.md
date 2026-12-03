# Vận hành PKS Quiz Arena V2

## Chuẩn bị trước ngày thi

1. Cài Python và thư viện khi có Internet. Để dự phòng, lưu bộ cài phù hợp và gói pip đã tải sẵn, ví dụ `python -m pip download -r requirements.txt -d wheelhouse` trên đúng nền tảng; kiểm tra cài ngoại tuyến bằng `python -m pip install --no-index --find-links wheelhouse -r requirements.txt`.
2. Tạo cấu hình riêng với `python lan.py --init`. Giữ tệp cấu hình ngoài Git. Dùng mã tạo ngẫu nhiên cho 6 đội, MC và sân khấu. Cài ngân hàng đề đã duyệt vào thư mục `private/`; thiết lập `PKS_MODE=competition`, `PKS_BANK_PATH` và đường dẫn mới riêng cho `PKS_STATE_PATH`. Không ghi đè tệp của cuộc thi cũ. Giữ một bản dự phòng ngoài máy chủ.
3. Trên máy MC hoặc máy chủ dự phòng, chạy `python lan.py --host 0.0.0.0 --port 8000`. Chỉ dùng **LAN tin cậy, cách ly, không có khách** vì HTTP nội bộ không mã hóa. Nối máy chủ bằng dây nếu được; trên Windows chỉ mở TCP 8000 cho mạng riêng/subnet hội trường. Không mở cổng trên router ra Internet. Tra IPv4 bằng `ipconfig`. Mở `http://<IPv4-máy-chủ>:8000` trên 8 máy, kiểm tra Wi-Fi không bật cách ly giữa máy trạm và máy chủ.
4. Với Render, giữ địa chỉ cũ và chỉ một worker. Không đổi gói hoặc tạo datastore tính phí. Nếu sau này đủ điều kiện phát hành, chuẩn bị 8 mã và khóa sao lưu riêng trên đúng dịch vụ trước khi triển khai; không đưa tệp đề vào Git. Nếu chạy cả LAN và Render, không vận hành hai bảng điểm cùng lúc. Dùng một máy chủ duy nhất làm nguồn chính.
5. Tổng duyệt đủ 6 máy đội + MC + máy sân khấu; ghi kết quả và người xác nhận. Dùng bộ thử, thử cắt Internet khi chạy LAN, thử chuyển máy chủ sau khi phục hồi, và đối chiếu bảng điểm với sổ giấy.

## MC

- **Khởi động:** Mở câu, đội chọn A/B/C/D và bấm Gửi. Máy chủ khóa khi hết giờ; MC cũng có thể khóa. Chỉ chấm tự động khi MC công bố. Chuyển câu sau khi công bố.
- **Mảnh ghép:** Đội đến lượt chọn một ô. Sau khi khóa, MC có thể mở chuông câu hỏi cho các đội khác hoặc mở chuông từ khóa. Chỉ động tác hợp lệ đầu tiên được ghi. Nếu đội giành quyền đoán sai từ khóa, MC bấm khóa quyền đoán, rồi mở chuông tiếp nếu thể lệ cho phép. Mở mảnh là xác nhận ô đã xử lý; muốn hiện từ khóa phải dùng nút công bố riêng. Hỗ trợ nhãn mảnh số; hình minh họa hội trường nếu được duyệt có thể chiếu riêng.
- **Về đích:** Đội chọn ô, làm bài văn bản và nộp trong 180 giây. MC đọc bài rồi chấm tay theo thể lệ. Hệ thống không nhận tệp bài làm hoặc chạy mã học sinh. Có thể đối chiếu phần trình bày/bài làm ngoài hệ thống theo thể lệ và dùng Ghi điểm.
- **Âm thanh:** Trên máy nối loa, mở vai trò sân khấu và bấm **Kích hoạt loa sân khấu** một lần. MC xác nhận trạng thái đã kích hoạt, bấm **Thử loa**, nghe và chỉnh mức âm lượng. Chỉ sân khấu phát; lệnh phát đúng/sai điều khiển tay, không suy từ việc điểm tăng.
- **Sao lưu:** Tải bản sao sau mỗi vòng và trước khi thay hệ thống; lưu vào USB/thư mục riêng của MC. Bản sao có chữ ký chống sửa, **không mã hóa**. Không chia sẻ bản sao cho đội hoặc đăng lên Git. Đối chiếu 6 số điểm với phiếu trọng tài. Hoàn tác điểm gần nhất không xóa bài nộp hoặc phiếu chấm đã lưu trong lịch sử điều hành.

## Nếu Render 503 hoặc rớt Internet

1. Tạm dừng lượt; giữ nguyên bảng điểm giấy và không liên tục bấm lại. Kiểm tra `/health` và trạng thái triển khai. Khi Render Free vừa ngủ, lần khởi động có thể mất khoảng một phút. Mở sớm trước buổi thi; không dùng dịch vụ tạo truy cập giả can thiệp giới hạn gói.
2. Nếu không ổn định, MC thông báo dừng; mở **máy LAN đã tổng duyệt**. Phục hồi bản sao gần nhất ở vai trò quản trị. Cùng chế độ, ngân hàng và khóa ký sao lưu mới phục hồi được. Dữ liệu hiện có của máy dự phòng được lưu thành một tệp riêng trước khi thay.
3. Bản phục hồi không tự cho chạy lại lượt đang mở. MC và trọng tài đối chiếu dữ liệu/phiếu giấy, chọn thời lượng công bằng nếu phải mở lại. Nếu thiếu bản sao, dùng phiếu giấy làm nguồn, không tự suy đoán điểm.
4. Kết nối đủ 8 máy vào địa chỉ LAN, thử loa, đối chiếu số câu và điểm rồi mới tiếp tục. Không chạy song song với phiên Render cũ.
5. Sau thi: xuất bản sao cuối; cất riêng mã, đề và tệp, giữ nguyên kho và máy chủ cho đối soát.

Render Free sử dụng ổ đĩa tạm; lần khởi động lại có thể mất thay đổi chưa sao lưu. Khi điều kiện thực tế cho phép, dùng LAN làm nguồn chính, Render chỉ hỗ trợ tổng duyệt hoặc truy cập dự phòng.
