# -*- coding: utf-8 -*-
"""
Ứng dụng phân tích tài chính & định giá cổ phiếu VN30
Sử dụng Streamlit + vnstock
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# Danh sách mã VN30 (cập nhật theo kỳ tái cân bằng, dùng khi API không trả về)
VN30_FALLBACK = [
    "ACB", "BCM", "BID", "BVH", "CTG", "FPT", "GAS", "GVR", "HCM", "HPG",
    "MBB", "MSN", "MWG", "PLX", "POW", "SAB", "SSB", "SSI", "STB", "TCB",
    "TPB", "VCB", "VHM", "VIB", "VIC", "VNM", "VPB", "VRE", "MWG", "SBT"
]

# Loại bỏ trùng, giữ thứ tự
VN30_FALLBACK = list(dict.fromkeys(VN30_FALLBACK))


def get_vn30_symbols():
    """Lấy danh sách mã cổ phiếu VN30 từ vnstock hoặc fallback."""
    try:
        from vnstock import Listing
        df = None
        try:
            listing = Listing()
            if hasattr(listing, "symbols_by_group"):
                df = listing.symbols_by_group("VN30")
        except Exception:
            pass
        if df is None and hasattr(Listing, "symbols_by_group"):
            df = Listing.symbols_by_group("VN30")
        if df is not None and not df.empty and "ticker" in df.columns:
            return df["ticker"].dropna().astype(str).str.strip().unique().tolist()
        if df is not None and not df.empty:
            col = "ticker" if "ticker" in df.columns else df.columns[0]
            return df[col].dropna().astype(str).str.strip().unique().tolist()
    except Exception as e:
        st.sidebar.caption(f"Lấy VN30 từ API: {e}")
    return VN30_FALLBACK


def get_quote_history(symbol, start_date, end_date):
    """Lấy lịch sử giá từ vnstock Quote."""
    try:
        from vnstock import Quote
        for src in ["VCI", "TCBS", "KBS"]:
            try:
                q = Quote(symbol=symbol.upper(), source=src)
                if hasattr(q, "history"):
                    df = q.history(start=start_date, end=end_date, interval="1D")
                    if df is not None and not df.empty:
                        return df
            except Exception:
                continue
    except Exception as e:
        st.warning(f"Không lấy được lịch sử giá: {e}")
    return None


def get_finance_ratio(symbol):
    """Lấy chỉ số tài chính (ratio) từ vnstock Finance."""
    try:
        from vnstock import Finance
        for src in ["VCI", "TCBS", "KBS"]:
            try:
                f = Finance(symbol=symbol.upper(), source=src.lower(), standardize_columns=True)
                df = f.ratio()
                if df is not None and not df.empty:
                    return df
            except Exception:
                try:
                    f = Finance(symbol=symbol.upper(), source=src)
                    df = f.ratio()
                    if df is not None and not df.empty:
                        return df
                except Exception:
                    continue
    except Exception as e:
        st.warning(f"Không lấy được chỉ số tài chính: {e}")
    return None


def get_income_statement(symbol, period="quarter"):
    """Lấy báo cáo kết quả kinh doanh."""
    try:
        from vnstock import Finance
        for src in ["VCI", "TCBS", "KBS"]:
            try:
                f = Finance(symbol=symbol.upper(), source=src if len(src) > 3 else src.lower(), standardize_columns=True)
                df = f.income_statement(period=period)
                if df is not None and not df.empty:
                    return df
            except Exception:
                continue
    except Exception as e:
        st.warning(f"Không lấy được báo cáo KQKD: {e}")
    return None


def get_balance_sheet(symbol, period="quarter"):
    """Lấy bảng cân đối kế toán."""
    try:
        from vnstock import Finance
        for src in ["VCI", "TCBS", "KBS"]:
            try:
                f = Finance(symbol=symbol.upper(), source=src if len(src) > 3 else src.lower(), standardize_columns=True)
                df = f.balance_sheet(period=period)
                if df is not None and not df.empty:
                    return df
            except Exception:
                continue
    except Exception as e:
        st.warning(f"Không lấy được BCĐKT: {e}")
    return None


def get_cash_flow(symbol, period="quarter"):
    """Lấy báo cáo lưu chuyển tiền tệ."""
    try:
        from vnstock import Finance
        for src in ["VCI", "TCBS", "KBS"]:
            try:
                f = Finance(symbol=symbol.upper(), source=src if len(src) > 3 else src.lower(), standardize_columns=True)
                df = f.cash_flow(period=period)
                if df is not None and not df.empty:
                    return df
            except Exception:
                continue
    except Exception as e:
        st.warning(f"Không lấy được BCLCTT: {e}")
    return None


def get_company_overview(symbol):
    """Lấy tổng quan công ty."""
    try:
        from vnstock import StockSymbol
        obj = StockSymbol(symbol=symbol.upper())
        if hasattr(obj, "overview"):
            return obj.overview()
    except Exception:
        try:
            from vnstock import Company
            c = Company(symbol=symbol.upper())
            if hasattr(c, "overview"):
                return c.overview()
        except Exception as e:
            st.sidebar.caption(f"Overview: {e}")
    return None


def compute_valuation_from_ratio(ratio_df, current_price=None):
    """
    Từ bảng ratio (có thể chứa P/E, P/B, EPS, BVPS...), ước tính định giá.
    Trả về dict các chỉ số định giá.
    """
    if ratio_df is None or ratio_df.empty:
        return {}
    out = {}
    # Lấy hàng mới nhất (quý gần nhất)
    row = ratio_df.iloc[0] if len(ratio_df) > 0 else None
    if row is None:
        return out
    # Chuẩn hóa tên cột (vnstock có thể trả về tiếng Anh hoặc Việt)
    row = row.copy()
    col_map = {str(c).lower(): c for c in ratio_df.columns}
    def get_val(*keys):
        for k in keys:
            kk = k.lower()
            if kk in col_map and pd.notna(row.get(col_map[kk])):
                return float(row[col_map[kk]])
        return None
    pe = get_val("pe", "p/e", "peRatio")
    pb = get_val("pb", "p/b", "pbRatio")
    eps = get_val("eps", "eps")
    bvps = get_val("bvps", "bookValuePerShare")
    if current_price and eps and pe:
        out["Giá hợp lý (P/E)"] = eps * pe
        out["P/E hiện tại"] = current_price / eps if eps else None
    if current_price and bvps and pb:
        out["Giá hợp lý (P/B)"] = bvps * pb
        out["P/B hiện tại"] = current_price / bvps if bvps else None
    return out


def run_dcf_simple(income_df, symbol, discount_rate=0.12, growth_rate=0.05, years=5):
    """
    DCF đơn giản: dùng lợi nhuận sau thuế (net income) hoặc FCF nếu có.
    Giả định tăng trưởng đều growth_rate, chiết khấu discount_rate.
    """
    if income_df is None or income_df.empty:
        return None, "Không có dữ liệu KQKD"
    # Tìm cột lợi nhuận (net income, LNST, ...)
    cols = [c for c in income_df.columns if c]
    net_col = None
    for name in ["netIncome", "net_income", "lnst", "lợi nhuận sau thuế", "profit_after_tax"]:
        for c in cols:
            if name.lower() in str(c).lower():
                net_col = c
                break
        if net_col:
            break
    if net_col is None and len(income_df.columns) > 0:
        # Lấy cột số cuối (thường là năm gần nhất)
        net_col = income_df.columns[-1]
    if net_col is None:
        return None, "Không tìm thấy lợi nhuận sau thuế"
    try:
        # Giá trị có thể ở hàng cuối hoặc theo tên chỉ mục
        vals = income_df[net_col].dropna()
        if vals.empty:
            return None, "Không có giá trị lợi nhuận"
        base_cf = float(vals.iloc[-1]) if len(vals) > 0 else float(vals.iat[0])
    except Exception:
        return None, "Định dạng dữ liệu không đọc được"
    if base_cf <= 0:
        return None, "Lợi nhuận âm, không áp dụng DCF đơn giản"
    # Số cổ phiếu lưu hành: cần từ overview hoặc balance sheet (để đơn giản dùng ước lượng)
    # Ở đây trả về giá trị doanh nghiệp ước tính (EV), không chia số cổ phiếu
    cf_list = [base_cf * ((1 + growth_rate) ** t) for t in range(1, years + 1)]
    discount = [1 / ((1 + discount_rate) ** t) for t in range(1, years + 1)]
    pv = sum(c * d for c, d in zip(cf_list, discount))
    terminal = cf_list[-1] * (1 + 0.03) / (discount_rate - 0.03)  # g_terminal = 3%
    pv_terminal = terminal / ((1 + discount_rate) ** years)
    ev = pv + pv_terminal
    return {"EV_estimate": ev, "base_cf": base_cf, "growth_rate": growth_rate, "discount_rate": discount_rate}, None


# ---------- Giao diện Streamlit ----------
st.set_page_config(
    page_title="Phân tích tài chính & Định giá VN30",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .stMetric { background: linear-gradient(135deg, #1e3a5f 0%, #2d5a87 100%); padding: 12px; border-radius: 8px; }
    h1 { color: #1e3a5f; }
    h2, h3 { color: #2d5a87; }
</style>
""", unsafe_allow_html=True)

st.title("📊 Phân tích tài chính & Định giá cổ phiếu VN30")

sidebar = st.sidebar
sidebar.header("Cấu hình")
symbols = get_vn30_symbols()
selected = sidebar.selectbox("Chọn mã cổ phiếu", options=symbols, index=0)
period_type = sidebar.radio("Kỳ báo cáo", ["quarter", "year"], horizontal=True)

# Khoảng thời gian cho biểu đồ giá
end_dt = datetime.now()
start_dt = end_dt - timedelta(days=365)
start_str = sidebar.date_input("Từ ngày", value=start_dt.date())
end_str = sidebar.date_input("Đến ngày", value=end_dt.date())

st.sidebar.markdown("---")
st.sidebar.caption("Dữ liệu từ vnstock (VCI/TCBS). Chỉ phục vụ nghiên cứu, không phải tư vấn đầu tư.")

# ---------- Tab chính ----------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Tổng quan & Giá",
    "📉 Chỉ số tài chính",
    "📑 Báo cáo tài chính",
    "💰 Định giá",
    "📋 So sánh VN30",
])

with tab1:
    st.subheader(f"Tổng quan & Diễn biến giá — {selected}")
    overview = get_company_overview(selected)
    if overview is not None and isinstance(overview, pd.DataFrame) and not overview.empty:
        st.dataframe(overview, use_container_width=True, hide_index=True)
    elif overview is not None and isinstance(overview, dict):
        st.json(overview)
    else:
        st.info("Không có dữ liệu tổng quan từ API. Chọn tab Chỉ số / Báo cáo để xem số liệu.")

    df_price = get_quote_history(selected, str(start_str), str(end_str))
    if df_price is not None and not df_price.empty:
        # Chuẩn hóa tên cột (time, open, high, low, close, volume)
        cols = [str(c).lower() for c in df_price.columns]
        date_col = None
        for c in ["time", "date", "ngay", "tradingdate"]:
            if c in cols or any(c in str(x).lower() for x in df_price.columns):
                date_col = [x for x in df_price.columns if c in str(x).lower()][0] if len(df_price.columns) else df_price.columns[0]
                break
        if date_col is None:
            date_col = df_price.columns[0]
        close_col = None
        for c in ["close", "gia_dong_cua", "price"]:
            for col in df_price.columns:
                if c in str(col).lower():
                    close_col = col
                    break
            if close_col:
                break
        if close_col is None and len(df_price.columns) >= 5:
            close_col = df_price.columns[4]  # Thường là Close
        if close_col:
            fig = px.line(df_price, x=date_col, y=close_col, title=f"Diễn biến giá đóng cửa — {selected}")
            fig.update_layout(xaxis_title="Ngày", yaxis_title="Giá (VND)")
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df_price.tail(100), use_container_width=True, hide_index=True)
    else:
        st.warning("Chưa lấy được dữ liệu giá. Kiểm tra kết nối hoặc mã chứng khoán.")

with tab2:
    st.subheader(f"Chỉ số tài chính — {selected}")
    ratio_df = get_finance_ratio(selected)
    if ratio_df is not None and not ratio_df.empty:
        st.dataframe(ratio_df, use_container_width=True, hide_index=True)
        # Biểu đồ một số chỉ số theo thời gian nếu có nhiều kỳ
        if ratio_df.shape[0] > 1 and ratio_df.shape[1] > 1:
            num_cols = ratio_df.select_dtypes(include=["number"]).columns.tolist()
            if num_cols:
                # Tên cột có thể là str hoặc tuple (MultiIndex) -> luôn đưa về str để so sánh
                plot_cols = [c for c in num_cols if any(x in str(c).lower() for x in ["pe", "pb", "roe", "roa", "eps", "revenue"])][:4]
                if plot_cols:
                    fig = make_subplots(rows=2, cols=2, subplot_titles=[str(col) for col in plot_cols[:4]])
                    for i, col in enumerate(plot_cols[:4]):
                        r, c = i // 2 + 1, i % 2 + 1
                        fig.add_trace(go.Scatter(y=ratio_df[col], mode="lines+markers", name=str(col)), row=r, col=c)
                    fig.update_layout(height=400, title_text="Một số chỉ số theo kỳ")
                    st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("Không có dữ liệu chỉ số tài chính cho mã này.")

with tab3:
    st.subheader(f"Báo cáo tài chính — {selected}")
    sub_tab_a, sub_tab_b, sub_tab_c = st.tabs(["Kết quả kinh doanh", "Cân đối kế toán", "Lưu chuyển tiền tệ"])
    with sub_tab_a:
        inc = get_income_statement(selected, period=period_type)
        if inc is not None and not inc.empty:
            st.dataframe(inc, use_container_width=True, hide_index=True)
        else:
            st.info("Chưa có dữ liệu báo cáo kết quả kinh doanh.")
    with sub_tab_b:
        bal = get_balance_sheet(selected, period=period_type)
        if bal is not None and not bal.empty:
            st.dataframe(bal, use_container_width=True, hide_index=True)
        else:
            st.info("Chưa có dữ liệu bảng cân đối kế toán.")
    with sub_tab_c:
        cf = get_cash_flow(selected, period=period_type)
        if cf is not None and not cf.empty:
            st.dataframe(cf, use_container_width=True, hide_index=True)
        else:
            st.info("Chưa có dữ liệu báo cáo lưu chuyển tiền tệ.")

with tab4:
    st.subheader(f"Định giá — {selected}")
    ratio_df = get_finance_ratio(selected)
    income_df = get_income_statement(selected, period="year")
    current_price = None
    if ratio_df is not None and not ratio_df.empty:
        # Lấy giá hiện tại từ bảng ratio nếu có (hoặc từ quote)
        for col in ratio_df.columns:
            if "price" in str(col).lower() or "gia" in str(col).lower():
                try:
                    current_price = float(ratio_df[col].iloc[0])
                    break
                except Exception:
                    pass
    if current_price is None:
        price_df = get_quote_history(selected, str(end_dt.date() - timedelta(days=30)), str(end_dt.date()))
        if price_df is not None and not price_df.empty:
            cols = price_df.columns
            for c in ["close", "gia_dong_cua", "price"]:
                for col in cols:
                    if c in str(col).lower():
                        try:
                            current_price = float(price_df[col].iloc[-1])
                            break
                        except Exception:
                            pass
                if current_price is not None:
                    break

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Định giá theo chỉ số (P/E, P/B)**")
        valuation = compute_valuation_from_ratio(ratio_df, current_price)
        if valuation:
            for k, v in valuation.items():
                if v is not None:
                    st.metric(k, f"{v:,.2f}" if isinstance(v, (int, float)) else v)
        else:
            st.caption("Cần dữ liệu ratio và giá hiện tại.")
    with col2:
        st.markdown("**DCF đơn giản (ước tính)**")
        dcf_dr = st.number_input("Tỷ lệ chiết khấu (WACC)", value=0.12, min_value=0.01, max_value=0.50, step=0.01, format="%.2f")
        dcf_gr = st.number_input("Tỷ lệ tăng trưởng (g)", value=0.05, min_value=-0.10, max_value=0.30, step=0.01, format="%.2f")
        res, err = run_dcf_simple(income_df, selected, discount_rate=dcf_dr, growth_rate=dcf_gr)
        if res:
            st.metric("Ước tính EV (từ LNST)", f"{res['EV_estimate']:,.0f} tỷ VND")
            st.caption(f"LNST cơ sở: {res['base_cf']:,.0f} | g={res['growth_rate']*100:.0f}% | r={res['discount_rate']*100:.0f}%")
        else:
            st.caption(err or "Không đủ dữ liệu cho DCF.")

with tab5:
    st.subheader("So sánh một số chỉ số trong VN30")
    limit = sidebar.number_input("Số mã lấy (tối đa)", value=10, min_value=3, max_value=30)
    symbols_sub = symbols[:limit]
    pe_list = []
    for sym in symbols_sub:
        r = get_finance_ratio(sym)
        if r is not None and not r.empty:
            row = r.iloc[0]
            pe = None
            for c in r.columns:
                if "pe" in str(c).lower() and "p/e" in str(c).lower():
                    try:
                        pe = float(row[c])
                        break
                    except Exception:
                        pass
            if pe is None:
                for c in r.columns:
                    if "pe" in str(c).lower():
                        try:
                            pe = float(row[c])
                            break
                        except Exception:
                            pass
            pe_list.append({"Mã": sym, "P/E": pe})
    if pe_list:
        compare_df = pd.DataFrame(pe_list)
        compare_df = compare_df.dropna(subset=["P/E"])
        if not compare_df.empty:
            fig = px.bar(compare_df, x="Mã", y="P/E", title="P/E so sánh (VN30)")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(compare_df, use_container_width=True, hide_index=True)
    else:
        st.info("Chọn ít mã và thử lại (API có thể giới hạn).")

st.sidebar.markdown("---")
st.sidebar.caption("© Phân tích VN30 — Streamlit + vnstock")
