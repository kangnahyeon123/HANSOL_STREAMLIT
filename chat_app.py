import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta
from openai import OpenAI
import pdfplumber
import io
import requests
from zoneinfo import ZoneInfo
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── 페이지 설정 ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="제지 업종 AI 대시보드",
    page_icon="📄",
    layout="wide",
)

# ── 폰트 & 스타일 ─────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap');
    html, body, [class*="css"] { font-family: 'Noto Sans KR', sans-serif; }

    /* ── 전체 배경 & 기본 텍스트 ── */
    .stApp { background-color: #fff0f3; }
    .stApp, .stApp p, .stApp li, .stApp span, .stApp label { color: #4a2030; }

    /* ── 사이드바 ── */
    section[data-testid="stSidebar"] {
        background: #ff9cbd;
        border-right: 1px solid #ff7aaa;
    }
    section[data-testid="stSidebar"] * { color: #4a2030; }

    /* ── 메인 콘텐츠 영역 ── */
    .block-container { background-color: #fff0f3; }

    /* ── 종목 현황 카드 ── */
    .card {
        background: #fff;
        border-radius: 14px;
        padding: 18px 22px;
        border: 1px solid #f8bbd0;
        height: 110px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        box-shadow: 0 2px 8px rgba(233,30,99,.08);
    }
    .card-name  { font-size: 13px; color: #c2185b; margin-bottom: 4px; }
    .card-price { font-size: 22px; font-weight: 700; color: #4a2030; }
    .card-up    { font-size: 14px; font-weight: 700; color: #e53935; }
    .card-down  { font-size: 14px; font-weight: 700; color: #1565c0; }
    .card-flat  { font-size: 14px; font-weight: 700; color: #999; }

    /* ── PDF 박스 ── */
    .pdf-box {
        background: #fce4ec;
        border: 1px dashed #f48fb1;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 10px;
        font-size: 13px;
        color: #880e4f;
    }
    .pdf-badge {
        display: inline-block;
        background: #f8bbd0;
        border-radius: 6px;
        padding: 2px 10px;
        font-size: 12px;
        color: #880e4f;
        margin-right: 6px;
    }

    /* ── 뉴스 카드 ── */
    .news-card {
        background: #fff;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 10px;
        border-left: 3px solid #f48fb1;
        box-shadow: 0 1px 5px rgba(233,30,99,.07);
        transition: border-color 0.2s;
    }
    .news-card:hover { border-left-color: #e91e63; }
    .news-title {
        font-size: 14px;
        font-weight: 700;
        color: #880e4f;
        line-height: 1.4;
        margin-bottom: 6px;
    }
    .news-title a { color: #ad1457; text-decoration: none; }
    .news-title a:hover { color: #e91e63; text-decoration: underline; }
    .news-meta    { font-size: 11px; color: #c2185b; margin-bottom: 4px; }
    .news-summary { font-size: 12px; color: #6d3a4a; line-height: 1.5; }
    .news-tag {
        display: inline-block;
        background: #fce4ec;
        border-radius: 4px;
        padding: 1px 8px;
        font-size: 11px;
        color: #ad1457;
        margin-right: 4px;
    }

    /* ── DART 공시 카드 ── */
    .dart-card {
        background: #fff;
        border-radius: 10px;
        padding: 13px 16px;
        margin-bottom: 8px;
        border-left: 3px solid #f06292;
        box-shadow: 0 1px 5px rgba(233,30,99,.07);
    }
    .dart-title { font-size: 14px; font-weight: 700; color: #880e4f; line-height: 1.4; margin-bottom: 5px; }
    .dart-title a { color: #ad1457; text-decoration: none; }
    .dart-title a:hover { color: #e91e63; text-decoration: underline; }
    .dart-meta  { font-size: 11px; color: #c2185b; margin-bottom: 3px; }
    .dart-type  {
        display: inline-block;
        background: #fce4ec;
        border-radius: 4px;
        padding: 1px 8px;
        font-size: 11px;
        color: #c2185b;
        margin-right: 5px;
    }

    /* ── Streamlit 기본 요소 핑크 오버라이드 ── */
    h1, h2, h3 { color: #880e4f !important; }
    .stTabs [data-baseweb="tab"] { color: #c2185b; }
    .stTabs [aria-selected="true"] { border-bottom-color: #e91e63 !important; color: #880e4f !important; }
    div[data-testid="stMetricValue"] { color: #4a2030 !important; }
    div[data-testid="stMetricLabel"] { color: #c2185b !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── 제지 종목 정의 ─────────────────────────────────────────────────────────────
PAPER_STOCKS = {
    "한솔제지":   "213500.KS",
    "무림페이퍼": "009580.KS",
    "아세아제지": "002310.KS",
    "깨끗한나라": "004540.KS",
    "대한제지":   "023000.KS",
}

# ── DART 기업코드 (corpcode.csv 기반) ─────────────────────────────────────────
DART_CORP_CODES = {
    "한솔제지":   "01060744",
    "무림페이퍼": "00136086",
    "아세아제지": "00138729",
    "깨끗한나라": "00113492",
    "대한제지":   "00113270",
}

# ── 사이드바 ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📄 제지 업종 대시보드")
    st.markdown("---")

    st.subheader("🔑 OpenAI API 설정")
    openai_api_key = st.text_input(
        "API Key",
        type="password",
        placeholder="sk-...",
        help="gpt-4o-mini 챗봇 사용을 위한 OpenAI API 키",
    )
    if openai_api_key:
        st.success("API 키 입력 완료", icon="✅")
    else:
        st.info("API 키를 입력하면 AI 챗봇을 사용할 수 있습니다.", icon="ℹ️")

    st.markdown("---")
    st.subheader("🏛️ OpenDART API 설정")
    dart_api_key = st.text_input(
        "DART API Key",
        type="password",
        placeholder="발급받은 DART API 키 입력",
        help="https://opendart.fss.or.kr 에서 발급",
    )
    if dart_api_key:
        st.success("DART API 키 입력 완료", icon="✅")
    else:
        st.info("공시 조회를 위해 DART API 키를 입력하세요.", icon="ℹ️")

    st.markdown("---")
    st.subheader("✉️ 이메일 발송 설정")
    smtp_sender   = st.text_input("발신 Gmail 계정", placeholder="example@gmail.com", key="smtp_sender")
    smtp_password = st.text_input("앱 비밀번호", type="password", placeholder="xxxx xxxx xxxx xxxx", key="smtp_password",
                                  help="Google 계정 → 보안 → 2단계 인증 → 앱 비밀번호에서 발급")
    smtp_receiver = st.text_input("수신 이메일", placeholder="receiver@email.com", key="smtp_receiver")
    if smtp_sender and smtp_password and smtp_receiver:
        st.success("이메일 설정 완료", icon="✅")
    else:
        st.info("Gmail 계정·앱 비밀번호·수신 주소를 입력하세요.", icon="ℹ️")

    st.markdown("---")
    st.subheader("📎 PDF 문서 업로드")
    uploaded_pdfs = st.file_uploader(
        "PDF 파일을 업로드하면 챗봇이 내용을 참고합니다.",
        type=["pdf"],
        accept_multiple_files=True,
        help="여러 파일 동시 업로드 가능. 최대 파일당 10MB 권장.",
    )
    if uploaded_pdfs:
        st.success(f"{len(uploaded_pdfs)}개 파일 업로드됨", icon="📄")

    st.markdown("---")
    st.subheader("⚙️ 조회 설정")
    period_map   = {"7일": 7, "30일": 30, "90일": 90, "180일": 180}
    period_label = st.radio("조회 기간", list(period_map.keys()), index=1)
    days         = period_map[period_label]

    if st.button("🔄 데이터 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.caption("데이터: Yahoo Finance (yfinance)\nAI: OpenAI gpt-4o-mini\n캐시: 5분")

end_date   = datetime.today()
start_date = end_date - timedelta(days=days)
start_str  = start_date.strftime("%Y-%m-%d")
end_str    = end_date.strftime("%Y-%m-%d")

# ── 데이터 수집 함수 ──────────────────────────────────────────────────────────
@st.cache_data(ttl=300)
def fetch_history(ticker: str, start: str, end: str) -> pd.DataFrame:
    return yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)

@st.cache_data(ttl=300)
def fetch_quote(ticker: str) -> dict:
    try:
        info     = yf.Ticker(ticker).fast_info
        price    = float(info.last_price)
        prev     = float(info.previous_close)
        change   = price - prev
        chg_pct  = (change / prev * 100) if prev else 0.0
        return {"price": price, "change": change, "change_pct": chg_pct}
    except Exception:
        return {"price": 0.0, "change": 0.0, "change_pct": 0.0}

@st.cache_data(ttl=600)
def fetch_news(ticker: str, max_items: int = 8) -> list[dict]:
    """yfinance로 종목 뉴스 수집. 최신순 반환."""
    try:
        raw = yf.Ticker(ticker).news or []
        results = []
        for item in raw[:max_items]:
            # yfinance 뉴스 구조: content 키 아래 중첩
            content = item.get("content", item)
            title   = content.get("title", "")
            summary = content.get("summary", "")
            url     = ""
            # URL 추출 (clickThroughUrl 또는 canonicalUrl)
            for url_key in ("clickThroughUrl", "canonicalUrl"):
                url_obj = content.get(url_key)
                if isinstance(url_obj, dict):
                    url = url_obj.get("url", "")
                elif isinstance(url_obj, str):
                    url = url_obj
                if url:
                    break
            # 발행 시각
            pub_raw = content.get("pubDate") or content.get("providerPublishTime", 0)
            try:
                if isinstance(pub_raw, (int, float)) and pub_raw > 0:
                    pub_dt = datetime.fromtimestamp(pub_raw, tz=ZoneInfo("Asia/Seoul"))
                else:
                    pub_dt = datetime.fromisoformat(str(pub_raw).replace("Z", "+00:00"))
                    pub_dt = pub_dt.astimezone(ZoneInfo("Asia/Seoul"))
                pub_str = pub_dt.strftime("%Y-%m-%d %H:%M")
            except Exception:
                pub_str = str(pub_raw)[:16]
            # 출처
            provider = content.get("provider", {})
            source = provider.get("displayName", "") if isinstance(provider, dict) else str(provider)
            if title:
                results.append({
                    "title":   title,
                    "summary": summary,
                    "url":     url,
                    "pub":     pub_str,
                    "source":  source,
                })
        return results
    except Exception:
        return []

@st.cache_data(ttl=1800)
def fetch_dart_disclosures(corp_code: str, api_key: str, max_count: int = 10) -> tuple[list[dict], str]:
    """OpenDART 공시 목록 조회. (결과 리스트, 에러메시지) 반환."""
    today     = datetime.today()
    bgn_date  = (today - timedelta(days=365)).strftime("%Y%m%d")
    end_date_ = today.strftime("%Y%m%d")
    url = "https://opendart.fss.or.kr/api/list.json"
    params = {
        "crtfc_key": api_key,
        "corp_code":  corp_code,
        "bgn_de":     bgn_date,
        "end_de":     end_date_,
        "page_count": max_count,
        "sort":       "date",
        "sort_mth":   "desc",
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        status = data.get("status", "")
        if status == "000":
            items = data.get("list", [])
            results = []
            for it in items:
                rcept_no = it.get("rcept_no", "")
                dart_url = f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcept_no}" if rcept_no else ""
                results.append({
                    "rcept_no":   rcept_no,
                    "title":      it.get("report_nm", ""),
                    "rcept_dt":   it.get("rcept_dt", ""),      # YYYYMMDD
                    "flr_nm":     it.get("flr_nm", ""),        # 제출인
                    "report_type": it.get("pblntf_ty", ""),    # 공시 유형
                    "url":        dart_url,
                })
            return results, ""
        elif status == "010":
            return [], "등록되지 않은 API 키입니다."
        elif status == "011":
            return [], "사용할 수 없는 API 키입니다. DART에서 IP를 확인하세요."
        elif status == "020":
            return [], "요청 한도를 초과했습니다. 잠시 후 다시 시도하세요."
        else:
            msg = data.get("message", f"오류 코드: {status}")
            return [], msg
    except requests.exceptions.Timeout:
        return [], "요청 시간이 초과됐습니다."
    except Exception as e:
        return [], str(e)

@st.cache_data(ttl=1800)
def fetch_dart_company_info(corp_code: str, api_key: str) -> tuple[dict, str]:
    """OpenDART 기업 개황 조회."""
    url = "https://opendart.fss.or.kr/api/company.json"
    params = {"crtfc_key": api_key, "corp_code": corp_code}
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") == "000":
            return data, ""
        return {}, data.get("message", "조회 실패")
    except Exception as e:
        return {}, str(e)

DART_REPORT_TYPES = {
    "A": "정기공시", "B": "주요사항보고", "C": "발행공시",
    "D": "지분공시", "E": "기타공시",   "F": "외부감사관련",
    "G": "펀드공시", "H": "자산유동화", "I": "거래소공시",
    "J": "공정위공시",
}

@st.cache_data(ttl=300)
def calc_volatility(start: str, end: str) -> pd.DataFrame:
    rows = []
    for name, ticker in PAPER_STOCKS.items():
        df = fetch_history(ticker, start, end)
        if df.empty or "Close" not in df.columns:
            continue
        returns = df["Close"].squeeze().pct_change().dropna()
        rows.append({
            "종목":     name,
            "변동성(%)": round(float(returns.std() * 100), 3),
        })
    return pd.DataFrame(rows)

# ── 제목 ──────────────────────────────────────────────────────────────────────
st.title("📄 제지 업종 AI 대시보드")
st.caption(f"기준일: {end_date.strftime('%Y년 %m월 %d일')}  |  조회 기간: {period_label}")
st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 1 — 종목 현황 카드
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📊 종목 현황")
cols = st.columns(5)

quotes = {}
for idx, (name, ticker) in enumerate(PAPER_STOCKS.items()):
    q = fetch_quote(ticker)
    quotes[name] = q

    if q["change_pct"] > 0:
        arrow, css, sign = "▲", "card-up", "+"
    elif q["change_pct"] < 0:
        arrow, css, sign = "▼", "card-down", ""
    else:
        arrow, css, sign = "–", "card-flat", ""

    price_str  = f"₩{q['price']:,.0f}" if q["price"] else "–"
    change_str = f"{sign}{q['change']:+,.0f}원 ({sign}{q['change_pct']:.2f}%)"

    with cols[idx]:
        st.markdown(
            f"""
            <div class="card">
              <div class="card-name">{name}
                <span style="font-size:10px;color:#555">&nbsp;{ticker}</span>
              </div>
              <div class="card-price">{price_str}</div>
              <div class="{css}">{arrow} {change_str}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown("<br>", unsafe_allow_html=True)
st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 2 — 종가 추이 라인 차트
# ══════════════════════════════════════════════════════════════════════════════
st.subheader(f"📈 종가 추이 (최근 {period_label})")

fig_line = go.Figure()
for name, ticker in PAPER_STOCKS.items():
    df = fetch_history(ticker, start_str, end_str)
    if df.empty or "Close" not in df.columns:
        continue
    close = df["Close"].squeeze()
    base  = close.iloc[0]
    norm  = (close / base - 1) * 100 if base != 0 else close
    fig_line.add_trace(go.Scatter(
        x=close.index, y=norm,
        mode="lines", name=name,
        hovertemplate="%{x|%Y-%m-%d}<br>수익률: %{y:.2f}%<extra>" + name + "</extra>",
    ))

fig_line.update_layout(
    xaxis_title="날짜",
    yaxis_title="수익률 (%)",
    hovermode="x unified",
    legend=dict(orientation="h", y=1.08),
    height=420,
    margin=dict(t=30, b=40),
    font=dict(family="Noto Sans KR", color="#4a2030"),
    plot_bgcolor="#fff0f3",
    paper_bgcolor="#fff0f3",
    xaxis=dict(gridcolor="#f8bbd0", color="#4a2030"),
    yaxis=dict(gridcolor="#f8bbd0", zeroline=True, zerolinecolor="#f48fb1", color="#4a2030"),
)
st.plotly_chart(fig_line, use_container_width=True)
st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 3 — 일간 변동성 막대 차트
# ══════════════════════════════════════════════════════════════════════════════
st.subheader(f"📉 일간 변동성 (최근 {period_label} 기준 표준편차)")

vol_df = calc_volatility(start_str, end_str)

if not vol_df.empty:
    vol_sorted = vol_df.sort_values("변동성(%)", ascending=False)
    fig_bar = go.Figure(go.Bar(
        x=vol_sorted["종목"],
        y=vol_sorted["변동성(%)"],
        marker_color=["#f06292" if i % 2 == 0 else "#f48fb1" for i in range(len(vol_sorted))],
        text=vol_sorted["변동성(%)"].apply(lambda v: f"{v:.3f}%"),
        textposition="outside",
        textfont=dict(color="#880e4f"),
        hovertemplate="%{x}<br>변동성: %{y:.3f}%<extra></extra>",
    ))
    fig_bar.update_layout(
        yaxis_title="변동성 (%)",
        height=360,
        margin=dict(t=20, b=20),
        font=dict(family="Noto Sans KR", color="#4a2030"),
        plot_bgcolor="#fff0f3",
        paper_bgcolor="#fff0f3",
        xaxis=dict(gridcolor="#f8bbd0", color="#4a2030"),
        yaxis=dict(gridcolor="#f8bbd0", color="#4a2030"),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 4 — 기업 관련 뉴스
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📰 기업 관련 뉴스")

news_ctrl1, news_ctrl2 = st.columns([2, 1])
with news_ctrl1:
    selected_news_stock = st.selectbox(
        "종목 선택",
        list(PAPER_STOCKS.keys()),
        key="news_stock_select",
    )
with news_ctrl2:
    news_count = st.slider("뉴스 수", min_value=3, max_value=10, value=5, key="news_count")

news_ticker = PAPER_STOCKS[selected_news_stock]

with st.spinner(f"{selected_news_stock} 뉴스 수집 중..."):
    news_items = fetch_news(news_ticker, max_items=news_count)

if not news_items:
    st.info(f"**{selected_news_stock}** 관련 최신 뉴스를 불러오지 못했습니다.", icon="ℹ️")
else:
    st.caption(
        f"**{selected_news_stock}** 최신 뉴스 {len(news_items)}건"
        f" · 수집 시각: {datetime.now().strftime('%H:%M:%S')}"
    )
    for item in news_items:
        title_html = (
            f'<a href="{item["url"]}" target="_blank">{item["title"]}</a>'
            if item["url"] else item["title"]
        )
        source_tag   = f'<span class="news-tag">{item["source"]}</span>' if item["source"] else ""
        summary_html = (
            f'<div class="news-summary">{item["summary"]}</div>'
            if item["summary"] else ""
        )
        st.markdown(
            f"""
            <div class="news-card">
              <div class="news-meta">{source_tag}&nbsp;{item["pub"]}</div>
              <div class="news-title">{title_html}</div>
              {summary_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 5 — OpenDART 공시 정보
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("🏛️ OpenDART 공시 정보")
st.caption("금융감독원 전자공시시스템(DART) 기반 최신 공시 목록입니다.")

if not dart_api_key:
    st.warning("사이드바에서 **DART API 키**를 입력하면 공시 정보를 조회할 수 있습니다.", icon="🔑")
else:
    dart_ctrl1, dart_ctrl2, dart_ctrl3 = st.columns([2, 1, 1])
    with dart_ctrl1:
        dart_selected = st.selectbox("종목 선택", list(PAPER_STOCKS.keys()), key="dart_stock")
    with dart_ctrl2:
        dart_count = st.slider("공시 수", min_value=5, max_value=20, value=10, key="dart_count")
    with dart_ctrl3:
        show_company_info = st.checkbox("기업 개황 표시", value=True, key="dart_company")

    dart_corp_code = DART_CORP_CODES[dart_selected]

    # 기업 개황
    if show_company_info:
        with st.spinner(f"{dart_selected} 기업 정보 조회 중..."):
            co_info, co_err = fetch_dart_company_info(dart_corp_code, dart_api_key)
        if co_err:
            st.error(f"기업 개황 조회 실패: {co_err}", icon="⚠️")
        elif co_info:
            with st.expander(f"🏢 {dart_selected} 기업 개황", expanded=False):
                ci1, ci2, ci3, ci4 = st.columns(4)
                ci1.metric("업종",     co_info.get("induty_code", "–"))
                ci2.metric("법인 유형", co_info.get("corp_cls_nm", co_info.get("corp_cls", "–")))
                ci3.metric("대표자",   co_info.get("ceo_nm", "–"))
                ci4.metric("설립일",   co_info.get("est_dt", "–"))
                if co_info.get("adres"):
                    st.caption(f"📍 {co_info.get('adres','')}")
                if co_info.get("hm_url"):
                    st.caption(f"🌐 {co_info.get('hm_url','')}")

    # 공시 목록
    with st.spinner(f"{dart_selected} 공시 목록 조회 중..."):
        dart_items, dart_err = fetch_dart_disclosures(dart_corp_code, dart_api_key, dart_count)

    if dart_err:
        st.error(f"공시 조회 실패: {dart_err}", icon="⚠️")
    elif not dart_items:
        st.info(f"**{dart_selected}** 최근 1년간 공시 내역이 없습니다.", icon="ℹ️")
    else:
        # 공시 유형 필터
        all_types = sorted({DART_REPORT_TYPES.get(it["report_type"], it["report_type"]) for it in dart_items if it["report_type"]})
        if all_types:
            selected_types = st.multiselect(
                "공시 유형 필터",
                all_types,
                default=all_types,
                key="dart_type_filter",
            )
        else:
            selected_types = []

        filtered = [
            it for it in dart_items
            if not selected_types or DART_REPORT_TYPES.get(it["report_type"], it["report_type"]) in selected_types
        ]

        st.caption(
            f"**{dart_selected}** 공시 {len(filtered)}건 "
            f"(최근 1년 · corp_code: {dart_corp_code})"
        )

        # 테이블 + 카드 병렬 표시
        view_mode = st.radio("표시 방식", ["카드형", "테이블형"], horizontal=True, key="dart_view")

        if view_mode == "테이블형":
            tbl_data = []
            for it in filtered:
                dt = it["rcept_dt"]
                fmt_dt = f"{dt[:4]}-{dt[4:6]}-{dt[6:]}" if len(dt) == 8 else dt
                link = f'<a href="{it["url"]}" target="_blank">📎 보기</a>' if it["url"] else "–"
                tbl_data.append({
                    "접수일":    fmt_dt,
                    "보고서명":  it["title"],
                    "제출인":    it["flr_nm"],
                    "유형":      DART_REPORT_TYPES.get(it["report_type"], it["report_type"]),
                    "링크":      it["url"],
                })
            tbl_df = pd.DataFrame(tbl_data)
            st.dataframe(
                tbl_df,
                column_config={"링크": st.column_config.LinkColumn("링크", display_text="📎 보기")},
                use_container_width=True,
                hide_index=True,
            )
        else:
            for it in filtered:
                dt = it["rcept_dt"]
                fmt_dt = f"{dt[:4]}-{dt[4:6]}-{dt[6:]}" if len(dt) == 8 else dt
                type_label = DART_REPORT_TYPES.get(it["report_type"], it["report_type"])
                title_html = (
                    f'<a href="{it["url"]}" target="_blank">{it["title"]}</a>'
                    if it["url"] else it["title"]
                )
                flr_tag = f'<span class="dart-type">{it["flr_nm"]}</span>' if it["flr_nm"] else ""
                type_tag = f'<span class="dart-type">{type_label}</span>' if type_label else ""
                st.markdown(
                    f"""
                    <div class="dart-card">
                      <div class="dart-meta">{type_tag}{flr_tag}&nbsp;{fmt_dt}</div>
                      <div class="dart-title">{title_html}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

st.markdown("---")

# ── 컨텍스트 생성 ──────────────────────────────────────────────────────────────
def build_context() -> str:
    lines = [
        f"[기준일: {end_date.strftime('%Y-%m-%d')} | 조회 기간: {period_label}]",
        "",
        "## 제지 업종 종목 현황 (현재가 / 전일 대비)",
    ]
    for name, q in quotes.items():
        sign = "▲" if q["change_pct"] > 0 else ("▼" if q["change_pct"] < 0 else "–")
        lines.append(
            f"- {name}: ₩{q['price']:,.0f}  "
            f"{sign} {q['change']:+,.0f}원 ({q['change_pct']:+.2f}%)"
        )

    lines += ["", "## 종목별 일간 변동성 (표준편차 %)"]
    if not vol_df.empty:
        for _, row in vol_df.sort_values("변동성(%)", ascending=False).iterrows():
            lines.append(f"- {row['종목']}: {row['변동성(%)']:.3f}%")

    lines += ["", "## 조회 기간 내 수익률 요약"]
    for name, ticker in PAPER_STOCKS.items():
        df = fetch_history(ticker, start_str, end_str)
        if df.empty or "Close" not in df.columns:
            continue
        close = df["Close"].squeeze()
        if len(close) >= 2:
            ret = (close.iloc[-1] / close.iloc[0] - 1) * 100
            lines.append(f"- {name}: {ret:+.2f}% ({period_label} 기준)")

    return "\n".join(lines)

# ── PDF 텍스트 추출 ────────────────────────────────────────────────────────────
def extract_pdf_text(files) -> dict[str, str]:
    """업로드된 PDF 파일들에서 텍스트를 추출. {파일명: 텍스트} 반환."""
    results = {}
    for f in files:
        try:
            with pdfplumber.open(io.BytesIO(f.read())) as pdf:
                pages_text = []
                for i, page in enumerate(pdf.pages, 1):
                    text = page.extract_text() or ""
                    if text.strip():
                        pages_text.append(f"[{i}페이지]\n{text.strip()}")
            results[f.name] = "\n\n".join(pages_text) if pages_text else "(텍스트 추출 불가)"
            f.seek(0)  # 다음 읽기를 위해 포인터 리셋
        except Exception as e:
            results[f.name] = f"(오류: {e})"
    return results

def build_pdf_context(pdf_texts: dict[str, str]) -> str:
    if not pdf_texts:
        return ""
    lines = ["", "## 업로드된 PDF 문서 내용"]
    for filename, text in pdf_texts.items():
        # 토큰 절약: 파일당 최대 4000자로 제한
        truncated = text[:4000] + ("\n...(이하 생략)" if len(text) > 4000 else "")
        lines.append(f"\n### 파일명: {filename}\n{truncated}")
    return "\n".join(lines)

def build_news_context() -> str:
    """현재 선택된 종목 뉴스를 텍스트 컨텍스트로 변환."""
    if not news_items:
        return ""
    lines = [f"\n## {selected_news_stock} 최신 뉴스"]
    for i, item in enumerate(news_items, 1):
        lines.append(f"{i}. [{item['pub']}] {item['title']}")
        if item["summary"]:
            lines.append(f"   요약: {item['summary'][:200]}")
        if item["source"]:
            lines.append(f"   출처: {item['source']}")
    return "\n".join(lines)

def build_dart_context() -> str:
    """DART 공시 데이터를 텍스트 컨텍스트로 변환."""
    if not dart_api_key:
        return ""
    lines = []
    for name, corp_code in DART_CORP_CODES.items():
        items, err = fetch_dart_disclosures(corp_code, dart_api_key, max_count=5)
        if err or not items:
            continue
        lines.append(f"\n## {name} 최근 공시 (DART)")
        for it in items:
            dt = it["rcept_dt"]
            fmt_dt = f"{dt[:4]}-{dt[4:6]}-{dt[6:]}" if len(dt) == 8 else dt
            type_label = DART_REPORT_TYPES.get(it["report_type"], "")
            lines.append(f"- [{fmt_dt}] {it['title']} ({type_label})")
    return "\n".join(lines)

# ── 보고서 HTML 생성 ──────────────────────────────────────────────────────────
def generate_report_html(report_md: str) -> str:
    """마크다운 보고서를 이메일용 HTML로 변환."""
    # 간단한 마크다운 → HTML 변환 (헤더, 볼드, 리스트)
    lines = report_md.split("\n")
    html_lines = []
    in_list = False
    for line in lines:
        if line.startswith("### "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h3 style='color:#ad1457;border-bottom:1px solid #f8bbd0;padding-bottom:4px'>{line[4:]}</h3>")
        elif line.startswith("## "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h2 style='color:#880e4f;margin-top:24px'>{line[3:]}</h2>")
        elif line.startswith("# "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h1 style='color:#4a2030'>{line[2:]}</h1>")
        elif line.startswith("- ") or line.startswith("* "):
            if not in_list: html_lines.append("<ul style='margin:6px 0;padding-left:20px'>"); in_list = True
            content = line[2:].replace("**", "<strong>", 1).replace("**", "</strong>", 1)
            html_lines.append(f"<li style='margin:3px 0;color:#333'>{content}</li>")
        else:
            if in_list: html_lines.append("</ul>"); in_list = False
            if line.strip() == "---":
                html_lines.append("<hr style='border:none;border-top:1px solid #dde;margin:16px 0'>")
            elif line.strip():
                content = line.replace("**", "<strong>", 1).replace("**", "</strong>", 1)
                html_lines.append(f"<p style='margin:6px 0;color:#333;line-height:1.6'>{content}</p>")
            else:
                html_lines.append("<br>")
    if in_list:
        html_lines.append("</ul>")
    body = "\n".join(html_lines)
    return f"""
    <html><body style="font-family:'Malgun Gothic',sans-serif;max-width:800px;margin:0 auto;padding:30px;background:#fff0f3">
    <div style="background:#fff;border-radius:12px;padding:32px;box-shadow:0 2px 12px rgba(233,30,99,.08)">
    {body}
    <hr style="border:none;border-top:1px solid #eef;margin-top:32px">
    <p style="font-size:11px;color:#aaa;text-align:right">
        생성 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 제지 업종 AI 대시보드
    </p>
    </div></body></html>
    """

def send_email(sender: str, password: str, receiver: str, subject: str, html_body: str) -> str:
    """Gmail SMTP로 HTML 이메일 발송. 성공 시 빈 문자열, 실패 시 에러 메시지 반환."""
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = sender
        msg["To"]      = receiver
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx) as server:
            server.login(sender, password)
            server.sendmail(sender, receiver, msg.as_string())
        return ""
    except smtplib.SMTPAuthenticationError:
        return "인증 실패: Gmail 계정 또는 앱 비밀번호를 확인하세요."
    except smtplib.SMTPRecipientsRefused:
        return "수신 주소가 올바르지 않습니다."
    except Exception as e:
        return f"발송 오류: {e}"

SYSTEM_PROMPT = """\
당신은 제지 업종 전문 주식 분석 AI 어시스턴트입니다.
아래 제공된 실시간 주식 데이터, 최신 뉴스, DART 공시 정보, 업로드된 PDF 문서 내용을 함께 참고하여 사용자의 질문에 답변하세요.

규칙:
1. 답변 시 출처를 명확히 밝히세요. (예: "뉴스에 따르면...", "DART 공시에 따르면...", "PDF 문서에서...", "주식 데이터 기준으로...")
2. 데이터나 문서에 없는 내용은 추측하지 말고 "정보가 없습니다"라고 명확히 답하세요.
3. 투자 권유나 단정적 예측은 삼가고, 데이터 기반 분석 의견을 제공하세요.
4. 답변은 반드시 한국어로 작성하세요.
5. 수치는 가독성 있게 포매팅하고, 근거를 구체적으로 제시하세요.
6. 필요시 불릿포인트나 표 형식을 활용하세요.
"""

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 5 — 보고서 생성 & 이메일 발송
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📧 보고서 생성 & 이메일 발송")
st.caption("주식 데이터와 뉴스를 기반으로 AI가 보고서를 작성하고 이메일로 발송합니다.")

if not openai_api_key:
    st.warning("보고서 생성을 위해 사이드바에서 **OpenAI API 키**를 입력하세요.", icon="🔑")
else:
    rep_col1, rep_col2 = st.columns([3, 1])
    with rep_col1:
        report_stocks = st.multiselect(
            "보고서에 포함할 종목",
            list(PAPER_STOCKS.keys()),
            default=list(PAPER_STOCKS.keys()),
            key="report_stocks",
        )
    with rep_col2:
        report_tone = st.selectbox("보고서 스타일", ["전문적", "요약형", "상세형"], key="report_tone")

    if "report_content" not in st.session_state:
        st.session_state.report_content = ""

    gen_col, send_col = st.columns([1, 1])

    with gen_col:
        if st.button("📝 보고서 생성", use_container_width=True, type="primary"):
            if not report_stocks:
                st.warning("종목을 하나 이상 선택하세요.", icon="⚠️")
            else:
                # 보고서용 데이터 컨텍스트 수집
                rep_stock_lines = [
                    f"[기준일: {end_date.strftime('%Y-%m-%d')} | 조회 기간: {period_label}]",
                    "", "## 종목 현황",
                ]
                for name in report_stocks:
                    q = quotes.get(name, {})
                    sign = "▲" if q.get("change_pct", 0) > 0 else ("▼" if q.get("change_pct", 0) < 0 else "–")
                    rep_stock_lines.append(
                        f"- {name}: ₩{q.get('price',0):,.0f} {sign} {q.get('change',0):+,.0f}원 ({q.get('change_pct',0):+.2f}%)"
                    )
                    df = fetch_history(PAPER_STOCKS[name], start_str, end_str)
                    if not df.empty and "Close" in df.columns:
                        close = df["Close"].squeeze()
                        ret = (close.iloc[-1] / close.iloc[0] - 1) * 100 if len(close) >= 2 else 0
                        rep_stock_lines.append(f"  {period_label} 수익률: {ret:+.2f}%")

                if not vol_df.empty:
                    rep_stock_lines += ["", "## 변동성"]
                    for _, row in vol_df[vol_df["종목"].isin(report_stocks)].iterrows():
                        rep_stock_lines.append(f"- {row['종목']}: {row['변동성(%)']:.3f}%")

                rep_news_lines = ["", "## 최신 뉴스"]
                for name in report_stocks:
                    n_items = fetch_news(PAPER_STOCKS[name], max_items=3)
                    if n_items:
                        rep_news_lines.append(f"\n### {name}")
                        for it in n_items:
                            rep_news_lines.append(f"- [{it['pub']}] {it['title']}")
                            if it["summary"]:
                                rep_news_lines.append(f"  {it['summary'][:150]}")

                data_ctx = "\n".join(rep_stock_lines + rep_news_lines)

                tone_guide = {
                    "전문적": "전문 애널리스트 톤으로, 데이터 근거를 명확히 제시하며 객관적으로 작성",
                    "요약형": "바쁜 임원을 위한 핵심만 간결하게 bullet point 위주로 작성",
                    "상세형": "투자자를 위한 상세 분석으로, 각 종목별 심층 분석 포함",
                }[report_tone]

                report_prompt = f"""
아래 제지 업종 주식 데이터와 뉴스를 기반으로 {tone_guide} 보고서를 한국어로 작성하세요.

보고서 구조:
# 제지 업종 시장 동향 보고서
## 1. 요약 (Executive Summary)
## 2. 종목별 현황 분석
## 3. 주요 뉴스 & 시사점
## 4. 리스크 & 주의사항
---
*본 보고서는 AI가 수집된 데이터를 기반으로 자동 생성한 참고 자료입니다.*

[데이터]
{data_ctx}
"""
                with st.spinner("AI가 보고서를 작성 중입니다..."):
                    try:
                        client = OpenAI(api_key=openai_api_key)
                        resp = client.chat.completions.create(
                            model="gpt-4o-mini",
                            messages=[{"role": "user", "content": report_prompt}],
                            temperature=0.4,
                            max_tokens=2000,
                        )
                        st.session_state.report_content = resp.choices[0].message.content
                        st.success("보고서 생성 완료!", icon="✅")
                    except Exception as e:
                        st.error(f"보고서 생성 오류: {e}", icon="⚠️")

    with send_col:
        email_ready = all([smtp_sender, smtp_password, smtp_receiver])
        if st.button(
            "📨 이메일 발송",
            use_container_width=True,
            disabled=not (st.session_state.report_content and email_ready),
            help="보고서를 먼저 생성하고 이메일 설정을 완료하세요." if not email_ready else "",
        ):
            subject = f"[제지 업종 보고서] {end_date.strftime('%Y-%m-%d')} · {', '.join(report_stocks)}"
            html_body = generate_report_html(st.session_state.report_content)
            with st.spinner("이메일 발송 중..."):
                err = send_email(smtp_sender, smtp_password, smtp_receiver, subject, html_body)
            if err:
                st.error(err, icon="❌")
            else:
                st.success(f"**{smtp_receiver}** 으로 발송 완료!", icon="📬")

    # 생성된 보고서 미리보기
    if st.session_state.report_content:
        with st.expander("📄 생성된 보고서 미리보기", expanded=True):
            st.markdown(st.session_state.report_content)
            st.download_button(
                "⬇️ 보고서 텍스트 다운로드",
                data=st.session_state.report_content.encode("utf-8"),
                file_name=f"제지업종_보고서_{end_date.strftime('%Y%m%d')}.txt",
                mime="text/plain",
            )

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 섹션 6 — AI 챗봇
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("🤖 AI 주식 분석 챗봇")
st.caption("수집된 제지 업종 주식 데이터 및 업로드한 PDF 문서를 기반으로 질문해보세요.")

if not openai_api_key:
    st.warning("왼쪽 사이드바에서 **OpenAI API 키**를 입력하면 챗봇을 사용할 수 있습니다.", icon="🔑")
else:
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    # ── PDF 상태 표시 ────────────────────────────────────────────────────────
    pdf_texts = {}
    if uploaded_pdfs:
        pdf_texts = extract_pdf_text(uploaded_pdfs)
        badges = "".join(
            f'<span class="pdf-badge">📄 {name}</span>' for name in pdf_texts
        )
        st.markdown(
            f'<div class="pdf-box">참고 중인 PDF 문서: {badges}</div>',
            unsafe_allow_html=True,
        )

    # ── 초기화 / 빠른 질문 ───────────────────────────────────────────────────
    ctrl_col, _ = st.columns([1, 5])
    with ctrl_col:
        if st.button("🗑️ 대화 초기화"):
            st.session_state.chat_messages = []
            st.rerun()

    st.markdown("**💡 빠른 질문**")
    quick_questions = [
        "오늘 가장 많이 오른 종목은?",
        "변동성이 가장 높은 종목은?",
        f"{period_label} 수익률 1위 종목은?",
        "제지 업종 전반적인 흐름을 분석해줘",
        f"{selected_news_stock} 최신 뉴스 요약해줘",
    ]
    if pdf_texts:
        quick_questions.append("PDF 문서의 핵심 내용을 요약해줘")

    q_cols = st.columns(len(quick_questions))
    for i, (qcol, qq) in enumerate(zip(q_cols, quick_questions)):
        if qcol.button(qq, key=f"quick_{i}", use_container_width=True):
            st.session_state.chat_messages.append({"role": "user", "content": qq})
            st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    # ── 대화 기록 표시 ────────────────────────────────────────────────────────
    chat_container = st.container(height=460)
    with chat_container:
        if not st.session_state.chat_messages:
            hint_pdf = "<br><small>📎 PDF 업로드 시 문서 내용도 함께 분석합니다.</small>" if not pdf_texts else ""
            st.markdown(
                "<div style='color:#555;text-align:center;padding-top:60px;'>"
                "💬 제지 업종 주식 데이터에 대해 질문해보세요.<br>"
                "<small>한솔제지 · 무림페이퍼 · 아세아제지 · 깨끗한나라 · 대한제지</small>"
                f"{hint_pdf}</div>",
                unsafe_allow_html=True,
            )
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    # ── 채팅 입력 ──────────────────────────────────────────────────────────────
    placeholder_text = (
        "주식 데이터 또는 PDF 문서에 대해 질문하세요..."
        if pdf_texts else
        "질문을 입력하세요 (예: 한솔제지 오늘 등락률은?)"
    )
    user_input = st.chat_input(placeholder_text)

    if user_input:
        st.session_state.chat_messages.append({"role": "user", "content": user_input})

        stock_ctx = build_context()
        news_ctx  = build_news_context()
        dart_ctx  = build_dart_context()
        pdf_ctx   = build_pdf_context(pdf_texts)
        system_content = SYSTEM_PROMPT + "\n\n## 현재 주식 데이터\n" + stock_ctx + news_ctx + dart_ctx + pdf_ctx

        api_messages = [
            {"role": "system", "content": system_content},
        ] + st.session_state.chat_messages

        try:
            client = OpenAI(api_key=openai_api_key)
            with chat_container:
                with st.chat_message("user"):
                    st.markdown(user_input)
                with st.chat_message("assistant"):
                    placeholder = st.empty()
                    full_response = ""
                    for chunk in client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=api_messages,
                        stream=True,
                        temperature=0.3,
                        max_tokens=1500,
                    ):
                        delta = chunk.choices[0].delta.content or ""
                        full_response += delta
                        placeholder.markdown(full_response + "▌")
                    placeholder.markdown(full_response)

            st.session_state.chat_messages.append(
                {"role": "assistant", "content": full_response}
            )

        except Exception as e:
            err = str(e)
            if "invalid_api_key" in err or "Incorrect API key" in err:
                st.error("API 키가 올바르지 않습니다. 사이드바에서 다시 확인해주세요.", icon="🔑")
            else:
                st.error(f"오류 발생: {err}", icon="⚠️")

st.markdown("---")
st.caption(
    f"⏱ 마지막 갱신: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  |  "
    "데이터: Yahoo Finance · OpenDART  |  AI: OpenAI gpt-4o-mini  |  메일: Gmail SMTP  |  PDF: pdfplumber"
)
