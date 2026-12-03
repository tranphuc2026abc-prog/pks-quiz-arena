[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2Ftranphuc2026abc-prog%2Fpks-quiz-arena)

# PKS QUIZ ARENA — Bản thử nghiệm trực tuyến

Hệ thống thi ngoại khóa 6 đội, 3 vòng, đồng bộ qua WebSocket.

## Chạy trên Windows / máy tính
Cài Python 3.11+, chạy `pip install -r requirements.txt`, sau đó:
```bash
uvicorn app:app --host 0.0.0.0 --port 8000
```
Mở http://localhost:8000, hoặc IP LAN của máy chủ.

## Triển khai Render
1. Render Dashboard > New > Blueprint > Connect repository này.
2. Render nhận `render.yaml`, cấu hình `PKS_TEAM_CODES` gồm 6 mã khác nhau phân cách bằng dấu phẩy.
3. `PKS_ADMIN_PIN` được tạo ngẫu nhiên trong Environment. Ghi nhận và giữ kín mã này.
4. Deploy và kiểm tra HTTPS/WebSocket với sáu thiết bị trước ngày thi.

Lưu ý: mã nguồn và **câu hỏi nháp** trong repo công khai. KHÔNG đưa câu hỏi chính thức/đáp án bí mật vào repo công khai; hãy đổi repository sang private trước khi sử dụng ngân hàng chính thức. Không sử dụng các mã PIN thử nghiệm cho ngày thi. Render free có thể tạm ngưng và không bảo đảm lưu trạng thái khi khởi động lại; cần kiểm thử và sao lưu trước khi thi chính thức.

## Tệp
- app.py: FastAPI + WebSocket + chấm điểm/điều hành.
- index.html: điều hành, sân khấu, giao diện đội thi.
- questions.json: 22 câu hỏi nháp, được thay khi nhận bộ chính thức.
- render.yaml: cấu hình dịch vụ.
- requirements.txt: thư viện.
- test_app.py: kiểm thử cốt lõi.

Phiên bản BETA. Chưa xác nhận có hosting đang hoạt động. Đăng nhập đồng thời tối đa 6 đội; quản trị, bảng sân khấu dùng cùng một trang web.
