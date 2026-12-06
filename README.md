# PKS Quiz Arena V2

Hệ thống ngoại khóa 6 đội, 1 điều hành, 1 sân khấu. Một máy chủ FastAPI đồng bộ trạng thái qua WebSocket. Nhánh V2 là bản ứng viên, chưa đồng nghĩa với phiên bản đang chạy trên Render.

- [Hướng dẫn LAN và vận hành](docs/OPERATIONS.md)
- [Báo cáo kiểm định](docs/QA_FINAL_REPORT.md)

## Tổng duyệt nhanh

Cần Python 3.11 trở lên. Chạy trong thư mục dự án:

```text
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python lan.py --init
python lan.py
```

Mở `http://localhost:8000`. Mã đăng nhập được tạo riêng trong `private/lan.json`. Chỉ gửi cho đội mã của đội đó. Giữ mã quản trị, mã sân khấu và khóa sao lưu trong Ban tổ chức.

## Ngân hàng câu hỏi

- Cấu hình LAN tạo mới dùng [bộ câu hỏi tổng duyệt 22/12](docs/BO_CAU_HOI_TONG_DUYET.md) từ `questions.rehearsal.json`.
- Cấu hình cũ không bị đổi nguồn hoặc đường dẫn trạng thái; nếu vẫn dùng bộ cũ, giữ nguyên cấu hình đó.

`questions.json` là **bộ công khai dùng tổng duyệt**: chính 10+6+6, dự phòng 10+6+6. Quản trị có thể chọn chạy cả bộ dự phòng trước khi bắt đầu hoặc thay từng ô chưa mở bằng câu dự phòng chưa dùng. Không công bố câu hỏi/đáp án chính thức qua GitHub, kể cả nhánh thử hoặc lịch sử commit.

Bộ chính thức dùng cùng cấu trúc JSON, lưu riêng ở `PKS_BANK_PATH` và chạy với `PKS_MODE=competition`. Phần mềm kiểm tra số câu theo từng vòng, đủ hướng dẫn chấm, không trùng câu trong bộ hoặc trùng nguyên văn với bộ công khai. Ban tổ chức vẫn phải duyệt nội dung và thang điểm; kiểm tra cấu trúc không thay cho duyệt đề.

## Kiểm thử

```text
python -m pip install httpx playwright
python -m playwright install chromium
python -m unittest -v test_app
python test_network.py
python test_browser.py
```

Các ca dùng mã và dữ liệu mô phỏng; không đăng nhập hoặc ghi điểm vào Render. Nếu đã có Chromium tương thích, đặt `PKS_CHROMIUM` trỏ tới tệp thực thi.
