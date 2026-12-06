# Đối chiếu thể lệ ngoại khóa 22/12/2026

Nguồn nghiệp vụ là bản dự thảo điều chỉnh đính kèm, gồm ba vòng và phần xử lý tình huống. Tài liệu này ghi nhận yêu cầu triển khai và phạm vi của nhánh đang phát triển.

## Khởi động

- Chiếu nội dung để MC đọc. Hiệu lệnh mở đúng 15 giây. Mỗi đội xác nhận một đáp án, máy chủ ghi thời điểm nhận.
- Xếp hạng các đáp án đúng theo thời điểm nhận. Điểm lần lượt là 10, 9, 8, 7, 6 và 5. Cùng thời điểm thì cùng hạng và cùng điểm. Hai đội cùng hạng nhất đều có 10 điểm, đội đúng tiếp theo hạng ba có 8 điểm.
- Chốt khi đủ sáu lượt nộp hoặc hết giờ. Chỉ hiển thị đáp án và điểm sau lệnh công bố. Tạm dừng có lưu số giây còn lại.
- BGK xác nhận lý do hủy. Bộ phận điều hành thay bằng câu dự phòng chưa dùng. Máy chủ đảo điểm của câu bị hủy.
- Bộ tổng duyệt 22/12 gồm 10 câu chính và 12 câu dự phòng ở vòng này. Bộ mẫu cũ và ngân hàng 10 câu dự phòng vẫn đọc được.

## Vượt chướng ngại vật

- Sáu đội bốc thăm sáu hình và thi theo thứ tự số hình. Đội chủ chọn một gợi ý chưa mở, có 15 giây và nhận 10 điểm khi đúng.
- Nếu đội chủ sai hoặc hết giờ, năm đội khác có một cửa sổ giành quyền 5 giây. Đội thắng có 10 giây trả lời và nhận 5 điểm nếu đúng. Mỗi gợi ý có tối đa một lượt cướp quyền.
- Sau công bố gợi ý, mở quyền đoán từ khóa 5 giây. Đội giành quyền có 10 giây trả lời. Sai hoặc hết giờ làm mất quyền đoán ở hình hiện tại. Mở lại cho các đội còn đủ điều kiện. Nếu không có đội đăng ký thì chuyển gợi ý.
- Điểm từ khóa đội chủ là 90, 60, 40, 20. Điểm đội khác là 45, 30, 20, 10. Giải đúng kết thúc hình ngay. Sau bốn gợi ý chưa có đội đúng, MC công bố từ khóa. Mỗi đội giải đúng tối đa hai từ khóa của đội khác và vẫn được cướp gợi ý sau khi đủ hai. Tổng điểm vòng không giới hạn. Điểm trên hình của chính đội tối đa 100.
- Nếu không xác định được đội giành quyền đầu tiên, BGK cho các đội liên quan giành quyền lại. Nếu từ khóa lộ, hủy điểm của cả hình và dùng hình dự phòng.
- Nhánh V3 đã lưu tiến trình riêng cho mỗi hình và có thể đảo điểm khi hủy hình. Bộ dữ liệu thử có sáu bộ gợi ý chính và một bộ dự phòng. Sáu hình chính và một hình dự phòng có ảnh minh họa tổng duyệt. Máy chủ gửi từng mảnh đã mở tới riêng màn hình sân khấu.

## Về đích và xếp hạng

- Mỗi đội bốc một tình huống khi đến lượt, giữ kín các tình huống chưa dùng. Hội ý 120 giây và trình bày tối đa 180 giây.
- Giám khảo chấm độc lập theo ba tiêu chí 40, 30, 30 điểm. Lấy trung bình cộng tổng điểm và làm tròn đến một chữ số thập phân.
- Cộng điểm ba vòng. Các đội đồng điểm trả lời câu phụ trong 15 giây. Đội đúng nhanh nhất xếp trên. Dùng câu khác khi không có câu đúng hoặc thời điểm đúng nhanh nhất không phân biệt được. Xác định tiếp các vị trí còn đồng điểm. Điểm phụ không cộng vào tổng.
- Nhánh V3 đã có luồng bốc thăm, đồng hồ hội ý và trình bày, phiếu giám khảo, nhập phiếu giấy và công bố điểm Về đích. Nhánh V3 có bảng điểm từng vòng, lượt phân hạng và xuất kết quả sau khi giải quyết đồng điểm.

## Khác biệt cần ghi nhận

Bản tóm tắt chưa nêu cách đồng hạng theo thời điểm ở vòng 1, cách xử lý khi không phân biệt được thời điểm giành quyền, việc mở lại quyền đoán từ khóa và cách dùng câu phụ nếu không có một đội đúng nhanh nhất. Các quy định trên lấy từ thể lệ đính kèm.
