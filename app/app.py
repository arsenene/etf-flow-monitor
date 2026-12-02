"""파킹형 ETF 자금 흐름 모니터 (Streamlit)

보고서 제안(고객 획득·재예치·법인 영업 지원)의 근거와 점유율 점검 화면. 데이터 기준일 2026-11-30, src/update_weekly.py 로 갱신.
데이터: KRX·한국은행 ECOS·네이버 데이터랩 공개 데이터를 가공한 집계값 (app/data/*.csv)
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="파킹형 ETF 자금 흐름 모니터", page_icon="📊", layout="wide")

# 운용사 색은 고정 (순위·필터와 무관하게 같은 회사 = 같은 색)
MGRS = ["삼성자산운용", "미래에셋자산운용", "KB자산운용", "기타"]
LABEL = {"삼성자산운용": "삼성(KODEX)", "미래에셋자산운용": "미래에셋(TIGER)", "KB자산운용": "KB(RISE)", "기타": "기타 운용사"}
COLOR = {"삼성자산운용": "#257de0", "미래에셋자산운용": "#f47230", "KB자산운용": "#00b894", "기타": "#9c9c9c"}
SUBS = ["전체", "머니마켓", "CD금리", "KOFR"]
RATE_NAME = {"base_rate": "기준금리", "cd91": "CD 91일", "kofr": "KOFR", "mmf7": "MMF 7일", "cma": "CMA", "dep_lt6m": "정기예금 6개월 미만"}
GITHUB_URL = "https://github.com/arsenene/etf-flow-monitor"
W = "stretch"
FONT = "Pretendard, -apple-system, 'Malgun Gothic', sans-serif"

# ── 스타일 ──
st.markdown("""
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<style>
html, body, [class*="st-"], .stMarkdown, button, input { font-family: Pretendard, -apple-system, 'Malgun Gothic', sans-serif !important; }
[data-testid="stAppViewContainer"] { background: #f4f6fa; }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"] { display: none !important; }
[data-testid="stSidebar"] { background: #0d2340 !important; min-width: 250px !important; max-width: 250px !important; }
[data-testid="stSidebar"] * { color: #d3e2f5; }
[data-testid="stSidebarHeader"] { height: 2.2rem !important; padding-bottom: 0 !important; }
[data-testid="stSidebarUserContent"] { padding: 0 18px 24px !important; }
.sb-brand { font-size: 19px; font-weight: 800; color: #fff !important; line-height: 1.3; margin: 0 4px 22px; }
.sb-brand span { display: block; font-size: 11.5px; letter-spacing: 1.5px; color: #9fc3ee !important; font-weight: 600; margin-bottom: 4px; }
.sb-label { font-size: 11.5px; font-weight: 700; letter-spacing: 1.2px; color: #7f9cc2 !important; margin: 0 4px 8px; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 4px !important; flex-direction: column !important; }
[data-testid="stSidebar"] [role="radiogroup"] label { width: 100%; padding: 10px 12px !important; border-radius: 10px; margin: 0 !important; cursor: pointer; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(255,255,255,.07); }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) { display: none !important; }
[data-testid="stIconMaterial"] { font-family: "Material Symbols Rounded" !important; color: #9fc3ee !important; }
[data-testid="stExpandSidebarButton"] { background: #163e6e !important; border-radius: 10px !important; box-shadow: 0 2px 8px rgba(13,35,64,.25); }
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] { color: #fff !important; }
[data-testid="stSidebar"] [role="radiogroup"] label p { font-size: 15px !important; font-weight: 600 !important; color: #c3d4ea !important; }
[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] { background: #257de0; }
[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] p { color: #fff !important; font-weight: 700 !important; }
.sb-info { margin: 26px 4px 0; padding-top: 18px; border-top: 1px solid rgba(255,255,255,.12); font-size: 12.5px; line-height: 1.7; }
.sb-info b { color: #9fc3ee !important; font-weight: 700; margin-right: 6px; }
.sb-info a { display: inline-block; margin-top: 12px; background: #fff; color: #163e6e !important; border-radius: 999px; padding: 5px 12px; font-weight: 700; text-decoration: none; }
.block-container { padding-top: 1.2rem !important; padding-bottom: 3rem !important; padding-left: 2.5rem !important; padding-right: 2.5rem !important; max-width: 1320px; }
.hero { background: linear-gradient(120deg, #0d2340 0%, #163e6e 60%, #1f5a9e 100%); border-radius: 18px;
        padding: 26px 32px 22px; color: #fff; margin-bottom: 18px; box-shadow: 0 8px 24px rgba(13,35,64,.18); }
.hero .eyebrow { font-size: 12.5px; letter-spacing: 1.5px; color: #9fc3ee; font-weight: 600; }
.hero h1 { font-size: 30px; font-weight: 800; margin: 6px 0 6px; color: #fff; padding: 0; }
.hero p { color: #d3e2f5; font-size: 14.5px; margin: 0 0 14px; }
.hero .chips { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.hero .chip { background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.18); border-radius: 999px;
              padding: 4px 12px; font-size: 12.5px; color: #eaf2fc; }
.hero a.btn { margin-left: auto; background: #fff; color: #163e6e !important; border-radius: 999px; padding: 6px 14px;
              font-size: 13px; font-weight: 700; text-decoration: none; }
[class*="st-key-card"] { background: #fff !important; border: 1px solid #e6eaf1 !important; border-radius: 16px !important; box-shadow: 0 1px 3px rgba(16,24,40,.05); padding: 18px 20px !important; }
[class*="st-key-card_go"] button { border-radius: 10px !important; background: #eaf2fc !important; border: none !important; }
[class*="st-key-card_go"] button p { color: #163e6e !important; font-weight: 700 !important; }
.phead { background: #fff; border: 1px solid #e6eaf1; border-left: 5px solid #163e6e; border-radius: 16px; padding: 22px 28px 18px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(16,24,40,.05); }
.phead .eyebrow { font-size: 13px; font-weight: 700; color: #257de0; letter-spacing: .3px; }
.phead h2 { font-size: 24px; font-weight: 800; color: #14213a; margin: 4px 0 6px; padding: 0; }
.phead p { font-size: 14.5px; color: #47546a; margin: 0 0 12px; line-height: 1.6; }
.pkeys { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.pkl { font-size: 12px; font-weight: 800; color: #fff; background: #163e6e; border-radius: 6px; padding: 3px 8px; }
.pk { font-size: 13px; font-weight: 700; color: #1f5a9e; background: #eaf2fc; border-radius: 999px; padding: 4px 12px; }
.hero, .phead { box-sizing: border-box; min-height: 196px; display: flex; flex-direction: column; justify-content: center; }
[data-testid="stHeaderActionElements"] { display: none !important; }
.ctitle { font-size: 17px; font-weight: 800; color: #14213a; margin: 2px 0 2px; }
.csub { font-size: 13px; color: #6b778c; margin-bottom: 8px; }
.insight { background: #f1f6fd; border-left: 4px solid #257de0; border-radius: 8px; padding: 10px 14px;
           font-size: 14px; color: #1f2d45; margin: 4px 0 6px; }
.note { font-size: 12.5px; color: #7a8599; margin-top: 2px; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 6px 0 16px; }
.kpi { background: #fff; border: 1px solid #e6eaf1; border-radius: 16px; padding: 16px 18px; box-shadow: 0 1px 3px rgba(16,24,40,.05); }
.kpi .l { font-size: 13px; color: #6b778c; font-weight: 600; }
.kpi .v { font-size: 30px; font-weight: 800; color: #14213a; margin: 4px 0 6px; letter-spacing: -0.5px; }
.kpi .d { display: inline-block; font-size: 12.5px; font-weight: 600; border-radius: 999px; padding: 2px 10px; }
.kpi .d.down { background: #fdecec; color: #c62828; } .kpi .d.up { background: #e8f6ee; color: #1b7f45; }
.kpi .d.flat { background: #eef1f6; color: #4a5568; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.grid2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
.fcard { background: #fff; border: 1px solid #e6eaf1; border-radius: 16px; padding: 18px; box-shadow: 0 1px 3px rgba(16,24,40,.05); }
.fcard .no { display: inline-flex; width: 28px; height: 28px; border-radius: 8px; background: #163e6e; color: #fff;
             font-weight: 800; align-items: center; justify-content: center; font-size: 14px; }
.fcard h4 { font-size: 16px; font-weight: 800; color: #14213a; margin: 10px 0 6px; line-height: 1.4; }
.fcard p { font-size: 13.8px; color: #47546a; margin: 0; line-height: 1.6; }
.fcard .big { font-size: 22px; font-weight: 800; color: #257de0; margin: 8px 0 2px; }
.fcard .tag { display: inline-block; font-size: 12px; font-weight: 700; color: #1f5a9e; background: #eaf2fc;
              border-radius: 6px; padding: 2px 8px; margin-top: 10px; }
.sec { font-size: 19px; font-weight: 800; color: #14213a; margin: 22px 0 10px; }
.sec .secsub { font-size: 13px; font-weight: 500; color: #7a8599; margin-left: 10px; }
.fcard details { margin-top: 10px; border-top: 1px dashed #e0e5ee; padding-top: 8px; }
.fcard summary { cursor: pointer; font-size: 13px; font-weight: 700; color: #257de0; }
.fcard details p { margin-top: 8px; font-size: 13px; }
.foot { text-align: center; color: #8a94a6; font-size: 12.5px; margin-top: 28px; }
.foot a { color: #1f5a9e; }
@media (max-width: 900px) { .kpis, .grid3, .grid2 { grid-template-columns: 1fr; } }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load():
    monthly = pd.read_csv(DATA / "monthly.csv", parse_dates=["month"])
    weekly = pd.read_csv(DATA / "weekly.csv", parse_dates=["week"])
    rates = pd.read_csv(DATA / "rates.csv", parse_dates=["month"])
    summ = pd.read_csv(DATA / "etf_summary.csv", dtype={"isu_cd": str}, parse_dates=["listed"])
    em = pd.read_csv(DATA / "etf_monthly.csv", dtype={"isu_cd": str}, parse_dates=["month"])
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    regimes = pd.read_csv(DATA / "regime_share.csv")
    search = pd.read_csv(DATA / "search_weekly.csv", parse_dates=["dt"])
    market = pd.read_csv(DATA / "market_category.csv")
    appx = {"theme": pd.read_csv(DATA / "appx_theme.csv"),
            "retail": pd.read_csv(DATA / "appx_retail.csv", dtype={"isu_cd": str}),
            "trend": pd.read_csv(DATA / "appx_share_trend.csv", parse_dates=["month"])}
    age = pd.read_csv(DATA / "age_search.csv")
    return monthly, weekly, rates, summ, em, meta, regimes, search, market, appx, age


monthly, weekly, rates, summ, em, meta, regimes, search, market, appx, age = load()


def pick(df, sub):
    return df if sub == "전체" else df[df["sub_category"] == sub]


def share_table(df, idx):
    p = df.groupby([idx, "mgr"])["net_asset"].sum().unstack().reindex(columns=MGRS).fillna(0)
    return p.div(p.sum(axis=1), axis=0) * 100


def style(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=36, b=8), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=1.1, x=0, font=dict(size=12)), hovermode="x unified",
                      font=dict(family=FONT, size=12.5, color="#47546a"), title_font=dict(size=14, color="#14213a"))
    fig.update_xaxes(showgrid=False, linecolor="#d5dbe5")
    fig.update_yaxes(gridcolor="#edf0f5", zeroline=True, zerolinecolor="#d5dbe5")
    return fig


def head(title, sub=None):
    st.markdown(f'<div class="ctitle">{title}</div>' + (f'<div class="csub">{sub}</div>' if sub else ""), unsafe_allow_html=True)


def insight(text):
    st.markdown(f'<div class="insight">{text}</div>', unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


# ── 공통 지표 ──
sh_all = share_table(monthly, "month")
wk_all = share_table(weekly, "week")
total_na = monthly.loc[monthly["month"] == monthly["month"].max(), "net_asset"].sum() / 1e12
flow_all, ind_all = summ["flow"].sum(), summ["ind"].sum()
sam_now = sh_all.iloc[-1]["삼성자산운용"]
sam_4w = wk_all.iloc[-1]["삼성자산운용"] - wk_all.iloc[-5]["삼성자산운용"]
kb_4w = wk_all.iloc[-1]["KB자산운용"] - wk_all.iloc[-5]["KB자산운용"]

NAV = ["① 요약", "② 점유율 모니터링", "③ 자금 흐름과 금리", "④ 누가 넣나", "⑤ 데이터와 방법", "⑥ 부록: 시장 전체"]
if "nav" not in st.session_state:
    st.session_state.nav = NAV[0]


def go_to(page):
    st.session_state.nav = page


with st.sidebar:
    st.markdown('<div class="sb-brand"><span>PARKING ETF</span>자금 흐름 모니터</div><div class="sb-label">목차</div>', unsafe_allow_html=True)
    st.radio("목차", NAV, key="nav", label_visibility="collapsed")
    st.markdown(f"""
    <div class="sb-info">
      <div><b>기준일</b> {meta['asof']}</div>
      <div>공개 데이터 집계값</div>
      <a href="{GITHUB_URL}" target="_blank">GitHub 코드 보기 →</a>
    </div>
    """, unsafe_allow_html=True)
page = st.session_state.nav or NAV[0]

# ── 메뉴별 머리말: 이 화면이 답하는 질문 · 무엇을 보는지 · 핵심 ──
PAGE_HEAD = {
    NAV[1]: ("KODEX 점유율, 지금 누가 가져가고 있나?",
             "운용사별 점유율을 매주 확인하고, KB 점유율이 4주 동안 0.5%p 넘게 오르면 경보를 띄웁니다. 경보가 켜지면 어느 유형·상품부터 볼지 아래에 정리합니다(요약의 제안 ①). 데이터 기준일 2026-11-30.",
             [f"KODEX {sam_now:.1f}% · 4주 {sam_4w:+.1f}%p", f"KB 4주 {kb_4w:+.1f}%p", "경보 시 점검 순서"]),
    NAV[2]: ("파킹형 자금은 언제 들어오고, 언제 빠지나?",
             "금리와 주식시장이 움직일 때 파킹형 ETF로 돈이 들어오고 빠지는 흐름을 보고, 금리가 오를 때·멈출 때 운용사 점유율이 어떻게 바뀌었는지 비교합니다.",
             ["저금리 유지기 KODEX 점유율 −5.0%p", "재인상기 10월 54.2% → 11월 52.2%", "예금 대비 금리차 3개월 뒤 유입"]),
    NAV[3]: ("누구의 돈이고, 개인은 무엇으로 찾나?",
             "개인 장내 순매수와 그 밖의 돈(주로 기관·법인 설정으로 추정)을 나눠 운용사별로 얼마씩 가져갔는지 보고, 네이버 검색량으로 개인이 어떤 말로 찾는지 확인합니다. 종목별 상세도 여기 있습니다.",
             ["KODEX 몫: 개인 64% vs 그 밖의 돈 52%", "상품명 검색 92% KODEX", '"파킹통장" 검색 59배']),
    NAV[4]: ("이 숫자들은 어떻게 만들었나?",
             "어떤 데이터를 썼는지, 들어오고 나간 돈을 어떻게 계산했는지, 처리 속도를 어떻게 줄였는지, 분석의 한계는 무엇인지 정리했습니다.",
             [f"ETF 일별 {meta['daily_rows'] / 1e4:.0f}만 행", "들어온 돈 = 늘어난 좌수 × 1좌 가격", "쿼리 6,076ms → 6.6ms"]),
    NAV[5]: ("파킹형 밖의 시장, 삼성은 어디서 약한가?",
             "전체 ETF 시장을 유형별로 비교하고, 돈이 가장 많이 들어오지만 삼성이 약한 해외주식을 따로 살펴봤습니다. 커버드콜에서도 같은 패턴이 보입니다.",
             ["재인상기 순유입 35.1조 중 파킹형 20%", "순유입 1위 해외주식, 삼성 점유율 25%", "해외주식은 개인 62%"]),
}

# ── 헤더: 요약에서만 큰 헤더, 나머지 메뉴는 화면 설명 머리말 ──
if page != NAV[0]:
    q, desc, keys = PAGE_HEAD[page]
    chips = "".join(f'<span class="pk">{k}</span>' for k in keys)
    st.markdown(f"""
    <div class="phead"><div class="eyebrow">{page}</div><h2>{q}</h2><p>{desc}</p>
      <div class="pkeys"><span class="pkl">핵심</span>{chips}</div></div>
    """, unsafe_allow_html=True)
else:
    st.markdown(f"""
<div class="hero">
  <div class="eyebrow">PARKING ETF FLOW MONITOR</div>
  <h1>파킹형 ETF 자금 흐름 모니터</h1>
  <p>잠깐 쉬는 돈을 넣어 두는 '증권판 파킹통장', 파킹형 ETF 시장에서 KODEX 점유율이 왜 줄었고 어떻게 되찾을지 분석했습니다</p>
  <div class="chips">
    <span class="chip">기준일 {meta['asof']}</span>
    <span class="chip">KRX · 한국은행 ECOS · 네이버 데이터랩</span>
    <span class="chip">ETF 일별 {meta['daily_rows'] / 1e4:.0f}만 행 분석</span>
    <a class="btn" href="{GITHUB_URL}" target="_blank">GitHub 코드 보기 →</a>
  </div>
</div>
""", unsafe_allow_html=True)

# ── 1. 요약 ──
if page == NAV[0]:
    tone = "down" if sam_4w < 0 else "up"
    st.markdown(f"""
    <div class="kpis">
      <div class="kpi"><div class="l">파킹형 ETF 시장 규모</div><div class="v">{total_na:.1f}조</div><span class="d flat">머니마켓·CD금리·KOFR 3종류</span></div>
      <div class="kpi"><div class="l">삼성(KODEX) 점유율</div><div class="v">{sam_now:.1f}%</div><span class="d {tone}">{sam_4w:+.1f}%p · 최근 4주</span></div>
      <div class="kpi"><div class="l">개인 매수로 설명되지 않는 돈</div><div class="v">{(1 - ind_all / flow_all) * 100:.0f}%</div><span class="d flat">개인 장내 순매수 {ind_all / flow_all * 100:.0f}%</span></div>
      <div class="kpi"><div class="l">기준금리</div><div class="v">{meta['base_rate']:.2f}%</div><span class="d flat">CD 91일 {meta['cd91']:.2f}% · KOFR {meta['kofr']:.2f}%</span></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">핵심 발견</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid3">
      <div class="fcard"><span class="no">1</span><h4>이번 저금리 유지기 1년 동안 KODEX 점유율이 5%p 떨어졌고, 아직 되찾지 못했다</h4>
        <div class="big">56.5% → 51.5%</div><p>2025.7~2026.7에 KODEX 점유율이 떨어지는 동안 KB는 9.6% → 13.1%로 올랐습니다. 금리가 다시 오르며 10월 54.2%까지 회복했지만 11월 52.2%로 되돌아왔습니다. 이전 고금리 유지기에는 오히려 올랐으므로, 금리가 멈추면 늘 잃는다는 뜻은 아닙니다.</p></div>
      <div class="fcard"><span class="no">2</span><h4>점유율을 움직이는 것은 개인 매수가 아니라 덩어리로 오가는 큰 자금이다</h4>
        <div class="big">87%</div><p>들어온 돈의 87%는 개인 장내 매수로 설명되지 않는 돈(주로 기관·법인 설정으로 추정)입니다. KODEX는 개인 순매수의 64%를 가져가지만 나머지 돈에서는 52%입니다. 머니마켓형에서는 개인이 KODEX를 사는데도 점유율이 떨어진 달이 27개월 중 6번 있었습니다.</p></div>
      <div class="fcard"><span class="no">3</span><h4>개인은 '파킹형 ETF'보다 '파킹통장'으로 찾는다</h4>
        <div class="big">59배</div><p>네이버에서 '파킹통장'이 '파킹형 ETF'보다 59배 많이 검색되고, 이 격차는 2024년 이후 줄지 않았습니다. 파킹형 상품명 검색의 92%가 KODEX라, 상품군으로 찾는 사람이 늘면 KODEX가 가장 큰 수혜를 봅니다.</p></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">마케팅 제안 <span class="secsub">카드의 「세부 계획」을 누르면 근거 숫자와 실행 방법이 펼쳐집니다</span></div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid2">
      <div class="fcard"><h4>① 경쟁사 점유율 상승 알림: 어디부터 확인할지 영업팀에 제공</h4>
        <p>KB 점유율이 빠르게 오르면 경보를 띄우고, 하락이 어느 유형에서 났는지, 그 유형의 KODEX 상품에서 언제 큰돈이 빠졌는지, 같은 때 경쟁사에 큰돈이 들어왔는지를 보여줍니다. 영업팀은 그 날짜의 판매사·법인에 사유를 확인합니다.</p>
        <span class="tag">목표 · 다음 정체기 하락폭 5%p → 2%p 이내 (경보 중 사유 확인 비율도 기록)</span>
        <details><summary>세부 계획 · 2026년 11월 실제 사례</summary><p><b>11월 사례</b> 11/30 기준 KB 4주 +0.7%p로 경보. KODEX 점유율 하락 2.0%p 중 머니마켓형 1.2%p. KODEX 머니마켓액티브는 순유출 2,934억(그중 11/26 하루 환매 5,201억)인데 개인은 1,456억 순매수. 같은 달 TIGER +4,724억(11/19 하루 설정 5,635억), KB(RISE) +3,561억 → 개인 광고보다 11/26 환매 건의 판매사·법인 확인이 먼저. 같은 고객의 이동인지는 공개 데이터로 알 수 없음<br><b>경보 규칙</b> 4주 +0.5%p를 처음 넘은 주에만 알림(75주 중 23주가 기준 초과, 연속된 주를 묶으면 7건)<br><b>분기말 점검</b> 분기말 월말 3일 일평균 −195억(보통 달 +924억)이 반복되어 분기 마지막 주에 재예치 일정 안내<br><b>설득 자료</b> KODEX CD금리 일평균 거래대금 4,563억, 자사 저보수 대안 KODEX CD금리(총보수 0.02%). KOFR 보수 인하는 신중(0.05% → 0.03%이면 보수 수입 유지에 순자산 +67% 필요)</p></details></div>
      <div class="fcard"><h4>② '파킹통장' 검색자 대상 콘텐츠 비교 실험</h4>
        <p>'파킹통장'·'CMA' 검색광고로 들어온 사람을 둘로 나눠, 한쪽에는 "파킹통장과 파킹형 ETF는 무엇이 다른가"(설명형), 다른 쪽에는 KODEX 상품 소개(상품형)를 4주간 보여줍니다. 증권사로 넘어가는 클릭이 더 많은 쪽을 키웁니다.</p>
        <span class="tag">판단 지표 · 상세 방문자 중 판매사 이동 클릭률, 클릭당 비용</span>
        <details><summary>세부 계획</summary><p><b>검색어·연령대</b> '파킹통장'과 'CMA' 두 검색어(모든 연령대에서 CMA가 파킹통장만큼 검색됨). 젊을수록 'ETF'라는 말로 찾지 않아(파킹통장÷파킹형 ETF: 20대 220배, 30대 86배, 40대 39배, 50대 이상 23배) 결과를 연령대별로 나눠 보고, 20~30대는 설명형·40대 이상은 상품형이 나을 것이라는 가설을 미리 적어 둠<br><b>메시지 원칙</b> 예금과 같은 선에서 비교하지 않고 예금자보호 미적용·원금 손실 가능·매도 대금 2영업일 후 입금·수익률 비보장을 함께 표시, 준법감시 사전 심의<br><b>채널</b> 검색광고, 증권사 앱 파킹형 테마 화면<br><b>시점</b> CD금리와 예금 금리 차이가 벌어진 뒤(유입이 약 3개월 시차로 따라옴)<br><b>확대·중단</b> 나은 쪽으로 확대, 둘 다 기준 미달이면 중단. 매수 전환은 판매사 집계를 받으면 추가</p></details></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">더 자세히 보기</div>', unsafe_allow_html=True)
    GUIDE = [(NAV[1], "운용사별 점유율 추이, KB 점유율 경보, 경보 시 점검 순서"),
             (NAV[2], "금리·주식시장과 자금 흐름, 금리 국면별 점유율 변화"),
             (NAV[3], "개인 순매수 vs 그 밖의 돈, 네이버 검색, 종목별 상세"),
             (NAV[4], "데이터 출처, 순유입 계산 방법, SQL 최적화, 한계")]
    cols = st.columns(4)
    for c, (pg_name, desc) in zip(cols, GUIDE):
        with c, st.container(border=True, key=f"card_go_{pg_name[0]}"):
            st.markdown(f'<div class="ctitle" style="font-size:15.5px">{pg_name}</div><div class="csub" style="min-height:42px">{desc}</div>',
                        unsafe_allow_html=True)
            st.button("바로 가기 →", key=f"go_{pg_name}", on_click=go_to, args=(pg_name,), width="stretch")

# ── 2. 점유율 모니터링 ──
if page == NAV[1]:
    sub = st.radio("유형", SUBS, horizontal=True, key="sub2", label_visibility="collapsed")
    m, w = pick(monthly, sub), pick(weekly, sub)
    ws = share_table(w, "week")
    last4 = ws.iloc[-5:]
    kb = last4["KB자산운용"].iloc[-1] - last4["KB자산운용"].iloc[0]

    c1, c2 = st.columns([2.2, 1])
    with c1, st.container(border=True, key="card1"):
        head("운용사별 순자산 점유율", f"{sub} · 월말 기준")
        sh = share_table(m, "month").loc["2022-06-01":]
        fig = go.Figure()
        for g in MGRS:
            fig.add_scatter(x=sh.index, y=sh[g], name=LABEL[g], line=dict(color=COLOR[g], width=2.6), hovertemplate="%{y:.1f}%")
        fig.update_yaxes(title="점유율 (%)", range=[0, 100])
        st.plotly_chart(style(fig, 400), width=W)
    with c2, st.container(border=True, key="card2"):
        head("최근 4주 변화", "주간 기준")
        for g in MGRS:
            d = last4[g].iloc[-1] - last4[g].iloc[0]
            col = "#1b7f45" if d > 0 else "#c62828" if d < 0 else "#4a5568"
            st.markdown(f"""<div style="display:flex;justify-content:space-between;align-items:center;padding:10px 2px;border-bottom:1px solid #eef1f6">
              <span style="display:flex;align-items:center;gap:8px;font-weight:600;color:#14213a"><span style="width:10px;height:10px;border-radius:3px;background:{COLOR[g]}"></span>{LABEL[g]}</span>
              <span style="text-align:right"><b style="font-size:17px;color:#14213a">{last4[g].iloc[-1]:.1f}%</b><br><span style="font-size:12.5px;color:{col};font-weight:700">{d:+.1f}%p</span></span></div>""",
                        unsafe_allow_html=True)
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        kb_prev = ws["KB자산운용"].iloc[-2] - ws["KB자산운용"].iloc[-6]
        if kb > 0.5:
            st.error(f"**경보{' (새로 발생)' if kb_prev <= 0.5 else ' (지난주부터 계속)'}** KB(RISE) 점유율 4주간 {kb:+.1f}%p 상승. 아래 점검 순서 참고")
        else:
            st.success(f"KB(RISE) 4주 변화 {kb:+.1f}%p · 경보 기준(+0.5%p) 미만")

    # ── 경보가 켜지면 어디부터 볼까: 유형별 하락 기여 → KODEX 상품 → 경쟁사 (제안 ①) ──
    with st.container(border=True, key="card24"):
        head("경보가 켜지면 어디부터 볼까", "파킹형 전체 · 최근 4주 KODEX 점유율 변화를 유형별로 나누고, 기여가 큰 유형의 최근 월 흐름을 표시")
        tw = weekly.groupby(["week", "sub_category"])["net_asset"].sum().unstack()
        kw = weekly[weekly["mgr"] == "삼성자산운용"].groupby(["week", "sub_category"])["net_asset"].sum().unstack().reindex(columns=tw.columns).fillna(0)
        w_now, w_old = tw.index[-1], tw.index[-5]
        wt = (tw.loc[w_now] / tw.loc[w_now].sum() + tw.loc[w_old] / tw.loc[w_old].sum()) / 2
        s_now, s_old = kw.loc[w_now] / tw.loc[w_now] * 100, kw.loc[w_old] / tw.loc[w_old] * 100
        contrib = (wt * (s_now - s_old)).sort_values()
        dec = pd.DataFrame({"유형": contrib.index, "유형 내 KODEX 점유율": [f"{s_old[c]:.1f}% → {s_now[c]:.1f}%" for c in contrib.index],
                            "기여(%p)": [f"{v:+.2f}" for v in contrib.values]})
        top = contrib.index[0]
        lm = monthly["month"].max()
        c1, c2, c3 = st.columns([1.35, 1.2, 0.9])
        with c1:
            st.markdown(f"**1. 어느 유형에서** ({w_old:%m/%d} → {w_now:%m/%d})")
            st.dataframe(dec, hide_index=True, width=W)
        with c2:
            st.markdown(f"**2. {top}형 KODEX 상품** ({lm:%Y.%m} 한 달, 억 원)")
            ks_ = summ[(summ["mgr"] == "삼성자산운용") & (summ["sub_category"] == top)][["isu_cd", "isu_nm"]]
            x_ = em[em["month"] == lm].merge(ks_, on="isu_cd")
            st.dataframe(pd.DataFrame({"상품": x_["isu_nm"], "순유입": (x_["net_flow"] / 1e8).round(0), "개인 장내 순매수": (x_["ind"] / 1e8).round(0)}),
                         hide_index=True, width=W)
        with c3:
            st.markdown(f"**3. 같은 유형 경쟁사** ({lm:%Y.%m} 순유입, 억 원)")
            cf = monthly[(monthly["month"] == lm) & (monthly["sub_category"] == top)].groupby("mgr")["net_flow"].sum().reindex(MGRS).fillna(0) / 1e8
            st.dataframe(pd.DataFrame({"운용사": [LABEL[g] for g in cf.index], "순유입": cf.round(0).values}), hide_index=True, width=W)
        insight("2026년 11월 실제 사례: KODEX 머니마켓액티브는 순유출 2,934억(그중 11/26 하루 환매 5,201억)인데 개인은 1,456억 순매수. "
                "같은 달 TIGER 머니마켓 +4,724억(11/19 하루 설정 5,635억), KB(RISE) +3,561억 → 개인 광고보다 11/26 환매 건의 판매사·법인 확인이 먼저")
        note("경보는 4주 +0.5%p를 처음 넘은 주에만 '새로 발생'으로 표시(2025.06 이후 75주 중 23주가 기준 초과, 연속된 주를 묶으면 7건). "
             "머니마켓형에서 개인이 KODEX를 사는데도 점유율이 떨어진 달은 27개월 중 6번이며, 그중 KODEX에서 돈이 실제로 빠진 달은 2026년 11월뿐. "
             "큰 날의 장내 거래는 수백억 수준이라 큰 금액은 장외 설정·환매이고, 같은 고객의 이동인지는 공개 데이터로 알 수 없음")

    with st.container(border=True, key="card3"):
        head("최근 8주 운용사별 주간 순유입", "억 원 · 상장좌수 변화 × NAV")
        wf = w.groupby(["week", "mgr"])["net_flow"].sum().unstack().reindex(columns=MGRS).fillna(0).iloc[-8:] / 1e8
        fig = go.Figure()
        for g in MGRS:
            fig.add_bar(x=wf.index, y=wf[g], name=LABEL[g], marker_color=COLOR[g], hovertemplate="%{y:,.0f}억")
        fig.update_layout(barmode="group")
        st.plotly_chart(style(fig, 320), width=W)

# ── 3. 자금 흐름과 금리 ──
if page == NAV[2]:
    with st.container(border=True, key="card4"):
        c1, c2 = st.columns([1, 2])
        sub = c1.radio("유형", SUBS, horizontal=True, key="sub3")
        sel = c2.multiselect("금리 지표", list(RATE_NAME), default=["base_rate", "cd91", "dep_lt6m"], format_func=RATE_NAME.get)
        insight("금리가 오르거나 높게 유지될 때 유입되고, 인하·정체기에는 정체·유출. 예금 대비 금리차가 벌어지면 약 3개월 뒤 유입. 주식이 떨어진 다음 달 유입되는 경향은 약하고 사례마다 다름")
        f = pick(monthly, sub).groupby("month")["net_flow"].sum() / 1e12
        r = rates.pivot(index="month", columns="series", values="value")
        k = (r["k200"].pct_change() * 100).reindex(f.index)
        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.45, 0.3, 0.25],
                            subplot_titles=("월간 순유입 (조 원)", "금리 (%)", "KODEX 200 종가 월 수익률 (%)"))
        fig.add_bar(x=f.index, y=f, marker_color=["#257de0" if v >= 0 else "#ec4647" for v in f], name="순유입", showlegend=False,
                    hovertemplate="%{y:.2f}조", row=1, col=1)
        palette = ["#14213a", "#257de0", "#f47230", "#00b894", "#6a4ce2", "#9c9c9c"]
        for i, s in enumerate(sel):
            fig.add_scatter(x=r.index, y=r[s], name=RATE_NAME[s], line=dict(color=palette[i % 6], width=2),
                            hovertemplate="%{y:.2f}%", row=2, col=1)
        fig.add_bar(x=k.index, y=k, marker_color="#b6bfcc", name="KODEX 200", hovertemplate="%{y:.1f}%", row=3, col=1)
        st.plotly_chart(style(fig, 640), width=W)

    c1, c2 = st.columns(2)
    with c1, st.container(border=True, key="card5"):
        head("금리 국면별 점유율 변화", "파킹형 순자산 점유율(%) · 국면 직전 → 국면 끝 (변화 %p)")
        rs = regimes[regimes["ord"] >= 2].pivot_table(index=["ord", "name"], columns=["pt", "mgr"], values="share").fillna(0)
        tbl = pd.DataFrame({"국면": [i[1] for i in rs.index]})
        for g in ["삼성자산운용", "미래에셋자산운용", "KB자산운용"]:
            tbl[LABEL[g]] = [f"{x:.1f}→{y:.1f} ({y - x:+.1f})" for x, y in zip(rs[("start", g)].values, rs[("end", g)].values)]
        st.dataframe(tbl, width=W, hide_index=True)
        note("저금리 유지기에 삼성 56.5% → 51.5%·KB 9.6% → 13.1%, 재인상기에는 10월 54.2%까지 회복했다가 11월 52.2%로 되돌아옴. "
             "고금리 유지기에는 삼성이 크게 올랐으므로 금리가 멈추면 늘 잃는 것은 아님. 국면 중 순유입 몫은 대형 설정 몇 건에 좌우되어 점유율 변화로 판단")
    with c2, st.container(border=True, key="card6"):
        head("무엇이 자금을 움직이나", "월간 유입률과의 상관계수 · 2023.01~")
        na_prev = pick(monthly, sub).groupby("month")["net_asset"].sum().shift(1)
        d = pd.DataFrame({"flow_pct": pick(monthly, sub).groupby("month")["net_flow"].sum() / na_prev * 100}).join(r)
        d["spread"] = d["cd91"] - d["dep_lt6m"]
        d["k200_ret"] = d["k200"].pct_change() * 100
        d = d.loc["2023-01-01":]
        rows = {"기준금리 수준": "base_rate", "CD91 − 정기예금(6개월 미만)": "spread", "KODEX 200 종가 월 수익률": "k200_ret"}
        corr = pd.DataFrame({name: [d["flow_pct"].corr(d[c].shift(l)) for l in range(4)] for name, c in rows.items()},
                            index=["당월", "1개월 후", "2개월 후", "3개월 후"]).T.round(2)
        st.dataframe(corr, width=W)
        note("약 46개월 표본의 상관이므로 인과가 아닌 경향. 예금 대비 스프레드는 약 3개월 시차로 유입을 선행. 주식 수익률과의 관계(−0.29)는 약해 광고 시점의 근거로 쓰지 않음")

# ── 4. 누가 넣나 ──
if page == NAV[3]:
    c1, c2 = st.columns([1.15, 1])
    with c1, st.container(border=True, key="card7"):
        head("개인 자금 vs 개인 외(기관·법인) 자금, 운용사별 몫", "파킹형 상장 28종목 · 상장일~기준일 누적")
        g = summ.groupby("mgr")[["flow", "ind"]].sum().reindex(MGRS)
        g["off"] = g["flow"] - g["ind"]
        share = pd.DataFrame({"개인 장내 순매수": g["ind"] / g["ind"].sum() * 100,
                              "개인 외 자금 (기관·법인)": g["off"] / g["off"].sum() * 100})
        fig = go.Figure()
        for nm, c in [("개인 장내 순매수", "#257de0"), ("개인 외 자금 (기관·법인)", "#b6bfcc")]:
            fig.add_bar(x=[LABEL[m] for m in share.index], y=share[nm], name=nm, marker_color=c,
                        text=[f"{v:.0f}%" for v in share[nm]], textposition="outside", hovertemplate="%{y:.1f}%")
        fig.update_layout(barmode="group")
        fig.update_yaxes(range=[0, 78])
        st.plotly_chart(style(fig, 340), width=W)
        note("개인 외 자금 = 순유입 − 개인 장내 순매수. 개인 매수로 설명되지 않는 돈이라는 뜻이며 주로 기관·법인 설정으로 추정(실제 설정 주체는 공개 데이터로 알 수 없음). 기관(금융투자 제외)·기타법인·외국인이 장내에서 산 몫까지 빼도 비중 84%, KODEX 몫 52%로 결론 동일 (기관 세부 데이터는 순유입 62%를 차지하는 5종목 기준)")
    with c2, st.container(border=True, key="card8"):
        head("고객 관심: 상품명 검색 점유율", "네이버 데이터랩 · 최근 52주")
        b = search[search["query"] == "brand"].pivot(index="dt", columns="term", values="value").iloc[-52:]
        sos = b.sum() / b.sum().sum() * 100
        order = [("KODEX 파킹형", "삼성자산운용"), ("TIGER 파킹형", "미래에셋자산운용"), ("RISE 파킹형", "KB자산운용")]
        fig = go.Figure(go.Bar(x=[LABEL[m] for _, m in order], y=[sos[t] for t, _ in order],
                               marker_color=[COLOR[m] for _, m in order], text=[f"{sos[t]:.0f}%" for t, _ in order],
                               textposition="outside", hovertemplate="%{y:.1f}%"))
        fig.update_layout(showlegend=False)
        fig.update_yaxes(range=[0, 108])
        st.plotly_chart(style(fig, 340), width=W)
        note("검색 점유율(92%)이 최근 1년 개인 장내 순매수 몫(95%)과 거의 일치. RISE 상품명은 검색이 적어 정밀도 낮음")

    with st.container(border=True, key="card9"):
        head('"파킹통장" ÷ "파킹형 ETF" 검색', "네이버 데이터랩 상대지수(같은 조회 안 비교) · 12주 이동평균 · 2024년~")
        cat = search[search["query"] == "category"].pivot(index="dt", columns="term", values="value")
        cat = cat[cat.index <= "2026-11-23"]  # 마지막 주(11/30~)는 불완전 → 제외 (보고서와 동일)
        y26 = cat[cat.index.year == 2026].mean()
        ratio = (cat["파킹통장"].rolling(12).mean() / cat["파킹형 ETF"].rolling(12).mean()).dropna()
        ratio = ratio[ratio.index >= "2024-01-01"]  # 2023년 초는 분모가 0에 가까워 비율이 튀므로 제외
        insight(f'2026년 평균 기준 파킹통장 검색이 파킹형 ETF의 약 {y26["파킹통장"] / y26["파킹형 ETF"]:.0f}배. "파킹통장" 검색 자체는 2024년 이후 줄었지만 두 검색어의 격차는 줄지 않음 → 개인은 여전히 "파킹통장"이라는 말로 찾음')
        fig = go.Figure(go.Scatter(x=ratio.index, y=ratio, line=dict(color="#257de0", width=2.6), fill="tozeroy",
                                   fillcolor="rgba(37,125,224,.08)", hovertemplate="%{y:.0f}배"))
        st.plotly_chart(style(fig, 280), width=W)
        note("검색지수는 조회 안의 상대값이라 검색자 수·인지도를 직접 재지 않음. 검색이 개인 순매수를 선행하는 관계도 확인되지 않음(주간 상관 ±0.1 이하) → 광고 검색어를 고르는 근거로만 사용")

    with st.container(border=True, key="card25"):
        head("연령대별: 어떤 말로 찾나", "네이버 데이터랩 · 연령대마다 따로 조회 · 최근 12개월(2025.12~2026.11) · 같은 조회 안 두 검색어의 비율")
        c1, c2 = st.columns([1.3, 1])
        with c1:
            fig = go.Figure(go.Bar(x=age["연령대"], y=age["파킹통장÷파킹형ETF"], marker_color="#257de0",
                                   text=[f"{v:.0f}배" for v in age["파킹통장÷파킹형ETF"]], textposition="outside",
                                   hovertemplate="%{x}: 파킹통장이 파킹형 ETF의 %{y:.0f}배"))
            fig.update_layout(showlegend=False, title='"파킹통장" ÷ "파킹형 ETF" 검색')
            fig.update_yaxes(range=[0, age["파킹통장÷파킹형ETF"].max() * 1.18], title="배")
            st.plotly_chart(style(fig, 300), width=W)
        with c2:
            st.dataframe(pd.DataFrame({"연령대": age["연령대"],
                                       "파킹통장 비중(%)": age["파킹통장"].round(0), "CMA 비중(%)": age["CMA"].round(0),
                                       "ETF 관련 비중(%)": (age["파킹형 ETF"] + age["금리형 ETF 상품"]).round(1)}),
                         hide_index=True, width=W)
            insight("젊을수록 'ETF'라는 말로 찾지 않음(20대 220배 → 50대 이상 23배). 모든 연령대에서 CMA가 파킹통장만큼 검색됨 "
                    "→ 제안 ② 실험은 '파킹통장'·'CMA' 두 검색어로, 연령대별로 결과를 나눠 봄")
        note("비중은 같은 연령대 안 5개 주제어(파킹통장·CMA·MMF·파킹형 ETF·금리형 ETF 상품) 합을 100으로 본 값. 지수는 조회마다 최댓값을 100으로 맞추므로 "
             "연령대끼리 검색량 크기는 비교할 수 없고, 같은 조회 안의 비율만 비교함. 20대의 파킹형 ETF 지수는 매우 작아 배수의 정밀도가 낮음")

    with st.container(border=True, key="card10"):
        head("종목별 요약", "파킹형 상장 28종목 · 순자산 순")
        view = pd.DataFrame({
            "종목": summ["isu_nm"], "운용사": summ["mgr"].map(LABEL), "유형": summ["sub_category"],
            "순자산(억)": (summ["net_asset"] / 1e8).round(0), "누적 순유입(억)": (summ["flow"] / 1e8).round(0),
            "개인 비중(%)": (summ["ind"] / summ["flow"] * 100).round(1), "총보수(%)": summ["fee_pct"],
            "일평균 거래대금(억)": (summ["trd_val"] / 1e8).round(0)})
        st.dataframe(view, width=W, hide_index=True, height=320)
        note("총보수는 28종목 중 22종목 확인(funetf·언론, 2026.12.02), 합성 ETF의 스왑 비용 미포함. 빈칸은 미확인. 일평균 거래대금은 최근 12개월 평균")

    with st.container(border=True, key="card11"):
        head("종목 상세", "월간 순유입과 투자자별 장내 순매수")
        name = st.selectbox("종목 선택", summ["isu_nm"], index=0, label_visibility="collapsed")
        code = summ.loc[summ["isu_nm"] == name, "isu_cd"].iloc[0]
        x = em[em["isu_cd"] == code].set_index("month")
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12,
                            subplot_titles=("월간 순유입 (억 원)", "투자자별 장내 순매수 (억 원)"))
        fig.add_bar(x=x.index, y=x["net_flow"] / 1e8, marker_color="#257de0", name="순유입", hovertemplate="%{y:,.0f}억", row=1, col=1)
        for col, nm, c in [("ind", "개인", "#257de0"), ("corp", "기타법인", "#f47230"), ("frgn", "외국인", "#9c9c9c")]:
            fig.add_scatter(x=x.index, y=x[col] / 1e8, name=nm, line=dict(color=c, width=2), hovertemplate="%{y:,.0f}억", row=2, col=1)
        st.plotly_chart(style(fig, 500), width=W)

# ── 5. 데이터와 방법 ──
if page == NAV[4]:
    c1, c2 = st.columns(2)
    with c1, st.container(border=True, key="card12"):
        head("데이터")
        st.markdown(f"""
| 데이터 | 출처 | 규모 |
|---|---|---|
| ETF 일별 시세·NAV·상장좌수·순자산 (전 종목) | KRX OPEN API | {meta['daily_rows']:,}행 |
| 투자자별 순매수 (파킹형 28종목) | KRX 정보데이터시스템 | 11.8만 행 |
| 기준금리·CD·KOFR·MMF·CMA·예금금리 | 한국은행 ECOS | 1.3만 행 |
| 검색어트렌드 (브랜드·상품군) | 네이버 데이터랩 | 주간·일간 5종 |
""")
        note("이 화면에는 KRX 원본이 아닌 가공된 집계값만 포함")
    with c2, st.container(border=True, key="card13"):
        head("SQL 최적화", "126만 행 · 운용사별 월간 순유입 쿼리 · 4개 버전 결과값 일치 검증")
        st.markdown("""
| 버전 | 방법 | 실행시간 |
|---|---|---|
| V0 | 순유입 뷰를 그대로 조회 | 6,076ms |
| V1 | 쿼리 재작성: 대상 종목·기간을 먼저 줄인 뒤 LAG | 84ms |
| V2 | V1 + 복합 인덱스 | 22ms |
| V3 | 일별 순유입을 미리 계산한 마트 조회 | **6.6ms** |
""")
        note("V3의 6.6ms는 마트 갱신 시간을 뺀 조회 시간. 마트는 주간 갱신 때 새로 계산")
    with st.container(border=True, key="card14"):
        head("방법과 한계")
        st.markdown("""
- **순유입 = 상장좌수 변화 × NAV.** 순자산 증가에서 가격 효과를 분리하고, 상장일 좌수(시드·LP 초기 설정분)는 제외
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류, 브랜드 변경(KBSTAR→RISE 등)은 운용사 매핑 테이블로 처리
- KRX API가 휴장일에도 반환하는 행(107일, 82,768행)을 찾아 제거하고 거래일 수를 교차검증
- **한계** 투자자별 데이터는 장내 매매 기준이라 설정·환매의 실제 주체(어느 법인인지)는 알 수 없음. "개인 외 87%"는 법인 고객 점유율이 아님. 장내 매수분을 빼는 검증은 기관 세부 데이터가 있는 5종목(순유입의 62%) 기준. 상관분석은 인과가 아닌 경향. 검색 지수는 조회 내 상대값
""")
    with st.container(border=True, key="card15"):
        head("입사 후 측정 설계", "공개 데이터로는 고객 단위 행동·캠페인 성과를 볼 수 없어, 내부 데이터를 붙여 검증·측정할 계획")
        st.markdown("""
| 제안 | 결합할 내부 데이터 | 측정 지표 |
|---|---|---|
| ① 경쟁사 점유율 상승 알림 | 판매사별 설정·환매 이력 (설정 주체·채널) | 경보 사례의 실제 원인, 영업팀 사유 확인 비율, 환매 법인의 재설정 여부 |
| ② 검색자 대상 콘텐츠 실험 | 검색광고 유입 → 상품 페이지 방문 → 증권사 이동 클릭 → 매수 | 판매사 이동 클릭률, 클릭당 비용, 매수 전환율 |
| 공통 | 파킹형으로 처음 들어온 고객의 이후 거래 | 다른 KODEX 상품 교차 매수율 (입문 상품 효과) |
""")
        note("위 표는 분석 결과가 아니라 제안입니다. 이 앱의 숫자는 모두 공개 데이터로 계산한 결과입니다")

# ── 6. 부록: ETF 시장 전체 ──
if page == NAV[5]:
    mk = market.copy()
    cat_tot = mk.groupby("cat")[["n", "net_asset", "flow_rehike"]].sum()
    sam = mk[mk["mgr"] == "삼성자산운용"].set_index("cat").reindex(cat_tot.index).fillna(0)
    cat_tot["sam_na"] = sam["net_asset"] / cat_tot["net_asset"] * 100
    cat_tot["sam_fl"] = sam["flow_rehike"] / cat_tot["flow_rehike"] * 100
    order = cat_tot.sort_values("net_asset").index.tolist()
    PARK = "파킹형(머니마켓·CD·KOFR)"
    insight(f"ETF 시장 {cat_tot['net_asset'].sum() / 1e12:.0f}조 중 삼성 {sam['net_asset'].sum() / cat_tot['net_asset'].sum() * 100:.0f}%. "
            f"2026 재인상기 순유입 {cat_tot['flow_rehike'].sum() / 1e12:.1f}조 중 파킹형이 {cat_tot.loc[PARK, 'flow_rehike'] / 1e12:.1f}조"
            f"({cat_tot.loc[PARK, 'flow_rehike'] / cat_tot['flow_rehike'].sum() * 100:.0f}%)로 해외주식·국내주식 다음. "
            f"순유입 1위 해외주식({cat_tot.loc['해외주식', 'flow_rehike'] / 1e12:.1f}조)은 삼성 점유율이 {cat_tot.loc['해외주식', 'sam_na']:.0f}%로 큰 시장 중 가장 낮음")
    c1, c2 = st.columns([1.15, 1])
    with c1, st.container(border=True, key="card16"):
        head("유형별 순자산과 운용사 구성", f"{meta['asof']} 기준 · 조 원 · 막대 끝 숫자는 삼성 점유율")
        fig = go.Figure()
        for m in MGRS:
            v = mk[mk["mgr"] == m].set_index("cat").reindex(order)["net_asset"].fillna(0) / 1e12
            fig.add_bar(y=order, x=v, orientation="h", name=LABEL[m], marker_color=COLOR[m],
                        marker_line=dict(color="#fff", width=1), hovertemplate="%{y}: %{x:.1f}조")
        fig.add_scatter(y=order, x=cat_tot.loc[order, "net_asset"] / 1e12, mode="text", showlegend=False, hoverinfo="skip",
                        text=[f"  {s:.0f}%" for s in cat_tot.loc[order, "sam_na"]], textposition="middle right",
                        textfont=dict(size=12, color="#14213a"))
        fig.update_layout(barmode="stack", hovermode="closest", legend_traceorder="normal")
        fig.update_xaxes(range=[0, cat_tot["net_asset"].max() / 1e12 * 1.15], showgrid=True, gridcolor="#edf0f5")
        st.plotly_chart(style(fig, 470), width=W)
    with c2, st.container(border=True, key="card17"):
        head("2026 재인상기 유형별 순유입", "2026.07.16~11.30 · 조 원 · 숫자는 그중 삼성 몫")
        f = cat_tot.loc[order, "flow_rehike"] / 1e12
        lab = [f"  {s:.0f}%" if v >= 1 else "" for s, v in zip(cat_tot.loc[order, "sam_fl"], f)]
        fig = go.Figure(go.Bar(y=order, x=f, orientation="h", text=lab, textposition="outside", cliponaxis=False,
                               marker_color=["#163e6e" if c == PARK else ("#b6bfcc" if v >= 0 else "#ec4647") for c, v in zip(order, f)],
                               hovertemplate="%{y}: %{x:.2f}조"))
        fig.update_layout(showlegend=False, hovermode="closest")
        fig.update_xaxes(range=[min(f.min() * 1.3, -0.5), f.max() * 1.25], showgrid=True, gridcolor="#edf0f5", zeroline=True)
        st.plotly_chart(style(fig, 470), width=W)
        note("삼성 몫은 순유입 1조 이상 유형만 표시 (작거나 음수면 비율이 왜곡됨)")
    with st.container(border=True, key="card18"):
        head("유형별 요약")
        tb = pd.DataFrame({"유형": cat_tot.index, "종목 수": cat_tot["n"].astype(int),
                           "순자산(조)": (cat_tot["net_asset"] / 1e12).round(1), "삼성 점유율(%)": cat_tot["sam_na"].round(1),
                           "재인상기 순유입(조)": (cat_tot["flow_rehike"] / 1e12).round(2)}).sort_values("순자산(조)", ascending=False)
        st.dataframe(tb, hide_index=True, width=W, height=(len(tb) + 1) * 35 + 3)
        note("유형은 종목명·기초지수 규칙으로 나눈 참고용 분류(sql/20_classify.sql). 본 분석 대상인 파킹형만 종목 단위로 검수했고, 나머지 유형은 일부 오분류가 있을 수 있음. "
             "단기자금은 파킹형(머니마켓·CD·KOFR)과 단기채로 나눠 표시")

    # ── 해외주식 깊이 보기 ──
    st.markdown('<div class="sec">해외주식 깊이 보기: 삼성은 왜, 어디서 약한가</div>', unsafe_allow_html=True)
    th = appx["theme"]
    th_tot = th.groupby("theme")[["net_asset", "flow_12m"]].sum()
    th_sam = th[th["mgr"] == "삼성자산운용"].set_index("theme").reindex(th_tot.index).fillna(0)
    lead = th.loc[th.groupby("theme")["net_asset"].idxmax()].set_index("theme")
    short = {"삼성자산운용": "삼성", "미래에셋자산운용": "미래에셋", "한국투자신탁운용": "한국투자", "KB자산운용": "KB", "신한자산운용": "신한"}
    tt = pd.DataFrame({
        "테마": th_tot.index,
        "순자산(조)": (th_tot["net_asset"] / 1e12).round(1),
        "삼성(%)": (th_sam["net_asset"] / th_tot["net_asset"] * 100).round(1),
        "1위": [f"{short.get(lead.loc[t, 'mgr'], lead.loc[t, 'mgr'])} {lead.loc[t, 'net_asset'] / th_tot.loc[t, 'net_asset'] * 100:.0f}%" for t in th_tot.index],
        "12개월 유입(조)": (th_tot["flow_12m"] / 1e12).round(1),
        "삼성 몫(%)": [f"{a / b * 100:.1f}" if b >= 1e12 else "–" for a, b in zip(th_sam["flow_12m"], th_tot["flow_12m"])],
    }).sort_values("순자산(조)", ascending=False)
    with st.container(border=True, key="card23"):
        head("해외주식 운용사별 순자산 점유율", "월말 기준 · 2020.01~")
        tr = appx["trend"].pivot(index="month", columns="mgr", values="net_asset").fillna(0)
        trs = tr.div(tr.sum(axis=1), axis=0) * 100
        tcol = {"삼성자산운용": COLOR["삼성자산운용"], "미래에셋자산운용": COLOR["미래에셋자산운용"], "한국투자신탁운용": "#7b61c9", "기타": COLOR["기타"]}
        tlab = {"삼성자산운용": "삼성(KODEX)", "미래에셋자산운용": "미래에셋(TIGER)", "한국투자신탁운용": "한국투자(ACE)", "기타": "기타 운용사"}
        fig = go.Figure()
        for m_ in ["삼성자산운용", "미래에셋자산운용", "한국투자신탁운용", "기타"]:
            fig.add_scatter(x=trs.index, y=trs[m_], name=tlab[m_], mode="lines", line=dict(color=tcol[m_], width=2.4), hovertemplate="%{y:.1f}%")
        fig.update_yaxes(title="점유율 (%)", range=[0, 80])
        st.plotly_chart(style(fig, 330), width=W)
        low = trs["삼성자산운용"].loc["2021-01-01":].idxmin()
        note(f"삼성은 {low:%Y.%m} {trs.loc[low, '삼성자산운용']:.0f}%에서 {trs.index[-1]:%Y.%m} {trs['삼성자산운용'].iloc[-1]:.0f}%로 회복, "
             f"미래에셋은 같은 기간 {trs.loc[low, '미래에셋자산운용']:.0f}% → {trs['미래에셋자산운용'].iloc[-1]:.0f}%. 격차는 좁혀지는 중")

    c1, c2 = st.columns([1.35, 1])
    with c1, st.container(border=True, key="card19"):
        head("해외주식 테마별 점유율", "최근 12개월 = 2025.12~2026.11 · 삼성 몫은 순유입 1조 이상 테마만")
        st.dataframe(tt, hide_index=True, width=W, height=(len(tt) + 1) * 35 + 3)
        note("나스닥100은 삼성이 신규 자금의 42%로 선전, S&P500(28%)·테크(8%)·배당(8%)에서 약함. 테마는 종목명 규칙으로 나눈 참고용")
    with c2, st.container(border=True, key="card20"):
        head("개인 매수: KODEX vs TIGER 대표 상품", "최근 1년 개인 장내 순매수 중 KODEX 몫 (두 상품 합 = 100)")
        rt = appx["retail"].set_index("isu_cd")["ind_1y"]
        pairs = [("S&P500", "379800", "360750"), ("나스닥100", "379810", "133690"), ("배당다우존스", "489250", "458730")]
        share = [rt[k] / (rt[k] + rt[t]) * 100 for _, k, t in pairs]
        fig = go.Figure(go.Bar(x=[p[0] for p in pairs], y=share, marker_color=COLOR["삼성자산운용"], text=[f"{v:.0f}%" for v in share],
                               textposition="outside", hovertemplate="KODEX 몫 %{y:.1f}%"))
        fig.add_hline(y=50, line_dash="dot", line_color="#9aa5b8", annotation_text="TIGER와 동률", annotation_position="top left")
        fig.update_layout(showlegend=False, hovermode="closest")
        fig.update_yaxes(range=[0, 75], title="KODEX 몫 (%)")
        st.plotly_chart(style(fig, 330), width=W)
        note("해외주식은 순유입의 62%가 개인 장내 순매수(파킹형은 13%) → 개인 브랜드 경쟁이 승부처")

    st.markdown('<div class="sec">가설과 마케팅 포인트</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid2" style="grid-template-columns: 2fr 1fr">
      <div class="fcard"><span class="no">1</span><h4>해외주식 개인 시장: 국내 기초는 KODEX, 해외 기초는 TIGER. 나스닥100은 반례이자 기회</h4>
        <p><b>근거</b> 해외주식은 순유입의 62%가 개인. 최근 1년 KODEX 개인 매수 몫(대 TIGER)은 S&P500 35%(17개월 내내 29~44%)·배당다우존스 10%지만 나스닥100은 59%. 같은 커버드콜도 국내 기초(13.2조)는 삼성 54%, 해외 기초(13.4조)는 미래에셋 48%이고, KODEX 200타겟위클리커버드콜은 RISE보다 9개월 늦게 상장했지만 5.1조 대 0.7조<br>
        <b>가설</b> 출시 순서만으로는 설명되지 않음(같은 지수를 여러 운용사가 낸 13개 지수 중 9개는 선점사가 1위지만 예외가 큼). 개인 고객 사이에서 기초자산 영역별로 브랜드 우위가 갈리는 것으로 보임. 단, 해외주식 보수 경쟁(특히 S&P500)과 상품 구조 차이는 이 분석에 포함되지 않음<br>
        <b>마케팅 포인트</b> 개인 매수에서 이미 TIGER를 앞선 KODEX 미국나스닥100을 해외 대표 상품으로 앞세워 S&P500·배당으로 넓히고, 해외 신상품도 KODEX의 국내 강점(대표 지수·유동성)과 묶어 소구. 연령대별 상품명 검색으로 타깃 확인</p>
        <span class="tag">검증 · 연령대별 "KODEX 미국" vs "TIGER 미국" 검색, 판매사 연금 계좌 기본 상품, 상품별 보수</span></div>
      <div class="fcard"><span class="no">2</span><h4>12월은 해외주식 개인 매수 성수기</h4>
        <p><b>근거</b> 2021·2024·2025년 12월 개인 순매수가 연간의 17~19%(12개월 균등이면 8.3%). 2022년(하락장)은 예외, 2023년은 연간 합이 0에 가까워 제외<br>
        <b>마케팅 포인트</b> 11월 말~12월 연금 계좌 적립 캠페인. 연말 미국 증시 흐름 효과와의 구분은 연금 계좌 데이터로 확인 필요</p>
        <span class="tag">검증 · 연금 계좌 월별 신규 적립 고객 수</span></div>
    </div>
    """, unsafe_allow_html=True)
    note("마케팅으로 풀 문제와 아닌 문제도 구분: 원자재는 2년 새 4.8배, 삼성 점유율 31% → 16%로 줄었지만 성장을 이끈 KRX 금현물 상품이 KODEX에 없음(상품 라인업 과제). "
         "위 내용은 공개 데이터 근거의 가설이며 인과 검증 결과가 아님. 해외주식 투자자 데이터는 순자산 0.1조 이상 87종목(fact_etf_investor_appx), 본 분석 테이블과 분리. "
         "커버드콜 국내·해외 구분은 종목명 기준(미국·나스닥·S&P·국채 등이 붙으면 해외)")

st.markdown(f'<div class="foot">공개 데이터(KRX · 한국은행 ECOS · 네이버 데이터랩)를 가공한 개인 분석 프로젝트입니다 · '
            f'<a href="{GITHUB_URL}" target="_blank">GitHub</a></div>', unsafe_allow_html=True)
