# Kiểm thử và nghiệm thu V3

| Phạm vi | Bằng chứng hiện có | Việc cần xác minh thêm |
| --- | --- | --- |
| 6 đội, điều hành, sân khấu | TCP/WebSocket 8 kết nối và thử nghiệm trình duyệt ở commit V3 trước | Kiểm tra trên đúng bản Render đang phục vụ |
| Vòng 1 | Thang 10–5, đồng hạng, sai, quá giờ, ẩn đáp án, dừng, thay câu | Tổng duyệt thiết bị tại trường |
| Vòng 2 | Bốc thăm, các cửa sổ 5/10/15 giây, quyền tham gia, điểm gợi ý/từ khóa, hủy hình, bảo mật mảnh ảnh | Kiểm tra đầy đủ mọi ngưỡng điểm, trường hợp hòa thời điểm giành quyền và giới hạn hai từ khóa |
| Vòng 3 | Máy chủ kiểm tra mốc 120/180 giây, lộ đề, phạm vi điểm, hai hình thức chấm và làm tròn | Tổng duyệt tất cả các thiết bị giám khảo tại trường |
| Kết quả | Mô phỏng ba vòng, sáu đội đồng điểm, bỏ câu phụ khi trùng thời điểm, xuất Excel/CSV/JSON | Kiểm tra luồng công bố thực tế trên máy chiếu Full HD |
| Dữ liệu | Thử nhập lại Excel vòng 1/3, kiểm tra dữ liệu và phục hồi từ bản sao ký số | Nhập bộ chính thức và xác minh độc lập |
| Âm thanh | Trình duyệt đã kiểm tra phát điều khiển từ xa ở commit QA và sân khấu là nơi phát | Nghe loa thật trên máy sân khấu |
| LAN | Có trình khởi động Windows và hướng dẫn | Chưa chạy trên máy Windows trong mạng trường |

Chạy `python -m unittest -v test_app` để kiểm tra nghiệp vụ. Ca mô phỏng ba vòng dùng đồng hồ kiểm thử cho các mốc dài. Chạy `PKS_TEST_BANK_PATH=questions.rehearsal.json python -u test_network.py` và bài tương ứng `test_browser.py` để kiểm tra đa thiết bị.
