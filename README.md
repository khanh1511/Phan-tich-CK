# Phân tích tài chính & Định giá cổ phiếu VN30

Ứng dụng web dùng **Streamlit** và **vnstock** để tính toán, phân tích các chỉ số tài chính và định giá các mã cổ phiếu trong rổ VN30 (sàn HOSE).

## Chức năng

- **Tổng quan & Giá**: Thông tin công ty, biểu đồ diễn biến giá đóng cửa theo khoảng thời gian chọn.
- **Chỉ số tài chính**: Bảng chỉ số (P/E, P/B, ROE, ROA, EPS, …) và biểu đồ theo kỳ.
- **Báo cáo tài chính**: Kết quả kinh doanh, Bảng cân đối kế toán, Lưu chuyển tiền tệ (theo quý/năm).
- **Định giá**: Định giá theo P/E, P/B; ước tính DCF đơn giản (từ lợi nhuận sau thuế).
- **So sánh VN30**: So sánh P/E giữa một số mã trong VN30.

## Cài đặt

```bash
pip install -r requirements.txt
```

## Chạy ứng dụng

```bash
streamlit run app.py
```

Trình duyệt sẽ mở tại `http://localhost:8501`.

## Yêu cầu

- Python 3.10+
- Kết nối internet (vnstock lấy dữ liệu từ VCI/TCBS).
- Dữ liệu chỉ phục vụ **nghiên cứu**, không phải tư vấn đầu tư.

## Cấu trúc

- `app.py` — Ứng dụng Streamlit chính.
- `requirements.txt` — Thư viện Python.
