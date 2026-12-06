# Báo cáo kiểm thử bản tổng duyệt V3

Bản trực tuyến được xác minh ở commit `f933b48be0ba8c91d5ceacccbffaa1f426f3ffb1`.

- 22 ca kiểm thử máy chủ chạy đạt, gồm mô phỏng đủ ba vòng, sáu đội đồng điểm, xử lý lần đồng dấu thời gian và xuất ba định dạng.
- GitHub Actions chạy đạt kiểm thử TCP/WebSocket và tám phiên Chromium. Xem [kết quả CI](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/actions/runs/47605828688).
- Kiểm tra trên Render kết nối cùng lúc 11 vai trò, kiểm chứng khóa đáp án, thời gian 15 giây, thang 10–5, quyền nhận mảnh ảnh và lấy mẫu Excel. Đưa phiên tổng duyệt trở lại màn hình chờ sau kiểm tra.
- Trên Render, kiểm tra một đội bốc thăm kín, chờ đủ 120 giây, mở đồng hồ trình bày 180 giây, kết thúc trình bày sớm và nhận đủ ba phiếu giám khảo. Điểm chỉ hiện sau lệnh công bố. Đã khôi phục màn hình chờ.
- Kiểm tra trình khởi động LAN trên Linux qua loopback. Kiểm tra trên địa chỉ IPv4 ngoài loopback trong môi trường này không kết nối được. Chưa kiểm thử trên Windows và mạng tại trường.

## Phần cần nghiệm thu thêm

- Chạy một cuộc thi trọn vẹn trên Render với thiết bị thật, xác minh loa và màn hình Full HD, thử mất Internet và khôi phục trên Windows.
- Kiểm tra lại nội dung mẫu với BGK, duyệt và nhập bộ đề chính thức. Excel/JSON trên dashboard hiện hỗ trợ vòng 1 và vòng 3. Bộ hình vòng 2 và câu phụ vẫn cấu hình bằng tệp riêng.
- Hoàn thiện xử lý đồng dấu thời gian giành quyền ở vòng 2 và chạy ràng buộc nghiệp vụ cho đủ ca trong thể lệ.
- Xác minh khả năng giữ và phục hồi dữ liệu ngoài ổ đĩa tạm của Render.
- Bản tổng duyệt hỗ trợ các đường đi chính. Chưa đủ bằng chứng đạt toàn bộ tiêu chuẩn thi chính thức.

Đối chiếu với [danh sách kiểm thử](TEST_CASES.md) và [báo cáo Render](DEPLOYMENT_REPORT.md).

## Báo cáo V2 lưu để đối chiếu

# PKS Quiz Arena V2: Báo cáo kiểm định và quyết định phát hành

**Ngày kiểm tra:** 04/12/2026 (giờ Việt Nam)  
**Kết luận:** **Chưa đủ điều kiện tổ chức thi chính thức.** Bản ứng viên đủ để tổng duyệt với bộ câu hỏi thử. Không hợp nhất vào `main`, không triển khai ứng viên lên website đang dùng.

## Đối chiếu GitHub và Render

- Mốc ban đầu của `main` và `feature/competition-ready-v2`: [`ac2bd55`](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/commit/ac2bd55e0e23d4e1e31cb14476642e1b3051c7ab). Render Free báo deploy `dep-dc8dtrqjnfac73dim9kg` **Live** tại cùng commit, từ `main`, Auto-Deploy **bật**. Đây là kiểm tra **bản cũ**, không phải bản ứng viên.
- Kiểm tra HTTP trực tiếp: 1 lần trang chủ và 3 lần `/health` đều trả HTTP 200. Không tái hiện được 503 trong lượt này. Truy vấn nhật ký HTTP 502/503 của dịch vụ không có bản ghi trả về; điều đó không loại trừ lỗi ở lớp hạ tầng hoặc trước đó.
- [Render Free](https://render.com/docs/free) có thể tạm ngủ sau 15 phút không có lưu lượng và mất khoảng một phút để khởi động lại; tệp trên ổ đĩa tạm không được bảo đảm qua restart/redeploy. Giữ gói miễn phí thì không thể cam kết hết 503. Giảm tác động bằng kiểm tra trước giờ thi, kết nối lại có giãn cách, thử LAN và giữ bản sao/phiếu ghi điểm ngoài Render.
- Bản mã đã kiểm thử: [`0814537`](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/commit/0814537cc980b394d1df924e3b82eb2bc7586232). [Pull request nháp #1](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/pull/1), chưa hợp nhất.
- [Nhánh V2](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/tree/feature/competition-ready-v2) | [Lịch sử commit V2](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/commits/feature/competition-ready-v2/) | [So sánh thay đổi với main](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/compare/main...feature/competition-ready-v2)

## Những điểm đã xử lý trên bản ứng viên

| Hạng mục | Thay đổi |
|---|---|
| Xác thực & phân quyền | 8 mã riêng (6 đội, MC, sân khấu); loại mã mặc định cũ; một phiên hoạt động cho mỗi vai trò; giới hạn kết nối và thử mã; kiểm tra nguồn kết nối; không đưa PIN vào URL xuất kết quả. |
| Công bằng | Kiểm tra lệnh và lượt trên máy chủ; ghi nhận đúng một đội bấm chuông, chống trả lời hai lần; không gửi đáp án/hướng dẫn chấm cho đội và sân khấu trước công bố; khóa quyền đoán của đội đoán sai. |
| Âm thanh | MC điều khiển âm lượng, tắt/bật và phát hiệu ứng; loa nối màn hình sân khấu. Trình duyệt sân khấu phải được bấm kích hoạt trước. |
| Đồng hồ | Máy chủ dùng đồng hồ đơn điệu để quyết định hết giờ; trình duyệt ước lượng độ trễ; màn hình giữ 00:00 khi hết giờ. |
| Câu hỏi | Tích hợp cơ chế chọn bộ và thay câu theo ô. Bộ thử: 22 chính + 22 dự phòng, phân bổ 10/6/6 ở mỗi bộ. Chế độ chính thức từ chối bộ công khai và yêu cầu tệp riêng đủ 44 câu. |
| Thực hành | Chọn ô, nộp văn bản đúng lượt trong 180 giây, chỉ MC và đội nộp đọc được bài; chấm tay, chống chấm trùng theo luồng chấm thực hành. Không chấm tự động hoặc tải tệp bài làm. |
| Dữ liệu | Ghi nguyên tử, xuất bản sao ký xác thực, hoàn tác điểm, phục hồi có bản lưu trạng thái cũ và khóa lượt đang chạy. Chế độ rehearsal giữ dữ liệu cũ nếu đọc tệp phiên bản trước; không dùng chung tệp đó cho thi chính thức. |
| LAN | Có trình tạo cấu hình riêng, lệnh chạy offline và hướng dẫn chuyển máy chủ; một máy chủ có thẩm quyền tại một thời điểm. |

## Bằng chứng kiểm thử

| Phạm vi | Kết quả |
|---|---|
| [Máy chủ / API](evidence/server-tests.txt) | **15/15 đạt**. Bao gồm xác thực/phân quyền, kín đáp án, timer, chống tính điểm hai lần, chọn câu dự phòng, sao lưu/phục hồi, lỗi ghi, chế độ đề riêng mô phỏng và giữ dữ liệu phiên bản cũ. |
| [TCP/WebSocket với Uvicorn](evidence/network-rehearsal.txt) | **8/8 kết nối đồng thời**. Cả 6 đội gửi đáp án; 8 trạng thái thống nhất một đội giành chuông. |
| [Uvicorn + Chromium](evidence/browser-rehearsal.txt) | **8 phiên Chromium độc lập trên một máy mô phỏng**. Qua giao diện: 6 đội gửi đáp án, điểm và 00:00 đồng bộ, giấu đáp án trước công bố, tranh chuông, nộp/chấm/hoàn tác/tải bản sao; MC điều khiển được Web Audio chạy ở sân khấu. Không đo được loa vật lý. |
| Render | Chỉ kiểm tra read-only bản live cũ; không tạo phòng thi, không nhập bài hay ghi điểm thật. |
| LAN/thiết bị thật | Chưa chạy 6 máy đội + máy MC + sân khấu tại hội trường, chưa nghe loa, chưa thử cắt Internet trên LAN hội trường hoặc đo độ trễ từng máy. |

GitHub Actions: [lượt QA số 1](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/actions/runs/47219293750) đã đạt 15 ca đơn vị nhưng bị hủy do vượt thời gian ở bước TCP/WebSocket; không tính là đạt. Lần kiểm thử tiếp theo được giới hạn thời gian cho tiến trình thử và chạy trực tiếp với bộ câu hỏi tổng duyệt mới.

**GitHub Actions đã đạt:** [lượt QA số 3](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/actions/runs/47222254253) trên [commit `6d2fa9e`](https://github.com/tranphuc2026abc-prog/pks-quiz-arena/commit/6d2fa9e61fe3a0c971498b0bb5c73bd6db2e07da), hoàn tất khoảng **05:55 ngày 04/12/2026 (giờ Việt Nam)**. Đạt 16/16 ca máy chủ, 8 kết nối TCP/WebSocket và 8 phiên Chromium với ngân hàng tổng duyệt mới. Đây là kết quả mô phỏng, không thay cho tổng duyệt tại hội trường.

Bổ sung: [44 câu tổng duyệt 22/12](BO_CAU_HOI_TONG_DUYET.md), với 16/16 ca máy chủ và kiểm thử 8 phiên Chromium trên máy thử. Bộ chưa thay thế đề niêm phong của giám khảo.

## Điều kiện còn thiếu trước khi phát hành

1. Ban tổ chức bàn giao **22 câu chính thức và 22 câu dự phòng đã duyệt**, đáp án, thang điểm và yêu cầu chấm thực hành. 44 câu trong GitHub là bộ thử công khai, không được đem thi thật. Chưa tìm thấy bộ niêm phong trong các nguồn đã tra; không tự coi bộ thử là đề thật.
2. Chạy tổng duyệt đủ 8 máy vật lý: hai đội bấm gần đồng thời, khôi phục sau khi rớt mạng, 00:00, loa hội trường, và đối chiếu 6 điểm với phiếu giấy. Ghi rõ thời gian, thiết bị và người xác nhận. Nếu thi yêu cầu nộp tệp thay vì văn bản, bổ sung đúng thể lệ trước khi nghiệm thu.
3. Khi đủ bằng chứng mới chuẩn bị cấu hình bí mật trên Render, bảo toàn bản sao dữ liệu trước triển khai, hợp nhất và xác nhận commit thực tế trên Render. Không để website miễn phí là phương án duy nhất trong ngày thi nếu chưa thử tính ổn định. Xem [hướng dẫn vận hành](OPERATIONS.md).

**Giới hạn của kết quả:** 100% ca **đã chạy** đạt; không tuyên bố đạt 100% toàn bộ điều kiện nghiệp vụ và triển khai. Không đổi URL, không đổi gói hoặc môi trường đang dùng, không xóa dữ liệu cuộc thi.
