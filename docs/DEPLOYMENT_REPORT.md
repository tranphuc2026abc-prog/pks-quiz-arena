# Bản tổng duyệt PKS Quiz Arena 3.0

| Mục | Kết quả |
| --- | --- |
| Thời điểm xác nhận live | 10:58:25 ngày 06/12/2026, giờ Việt Nam |
| Website tổng duyệt | https://pks-quiz-arena-v3-tong-duyet.onrender.com |
| Nhánh triển khai | `feature/pks-quiz-arena-v3` |
| Commit Render đang phục vụ | `f933b48be0ba8c91d5ceacccbffaa1f426f3ffb1` |
| Render deploy | `dep-dcadqet9el5s7392gv60`, trạng thái `live` |
| HTTPS | GET `/health` trả `ok: true`, `storage_warning: false` và đúng commit |
| WSS | 11 phiên đồng thời, gồm sáu đội, điều hành, sân khấu và ba giám khảo |
| GitHub Actions | [Lượt 14](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/actions/runs/47605828688) thành công |
| Pull request | [#2](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/pull/2), bản nháp |
| Render chính | Dịch vụ cũ còn ở commit `ac2bd55` trên `main` |

Bản tổng duyệt dùng gói miễn phí, triển khai thủ công để ghim đúng commit thử nghiệm. Hai lượt đầu lỗi vì cây GitHub thiếu tệp cần lúc khởi động. Lượt hiện tại tạo lại toàn bộ cây tệp, đối chiếu SHA với cây đã kiểm thử cục bộ và kiểm tra HTTPS/WSS sau triển khai.

## Giới hạn vận hành

Render miễn phí có thể ngủ, dùng hạn mức chung và không bảo đảm giữ tệp runtime. Tải bản sao trước khi rời buổi tổng duyệt. Dữ liệu chính thức phải nằm ngoài kho mã công khai và cần xác minh riêng phương án sao lưu dài hạn.

Kiểm tra [hướng dẫn LAN](LAN_BACKUP_GUIDE.md) để chuẩn bị phương án dự phòng. Tệp khởi động đã kiểm tra đường đi HTTP và WebSocket trong môi trường Linux. Cần nghiệm thu máy Windows và mạng thực tế tại trường.
