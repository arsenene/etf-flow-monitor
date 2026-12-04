"""국내 ETF 주간 점검 (Streamlit)

국내 상장 ETF 시장에서 이번 주 KODEX는 어디부터 점검해야 하는가? 매주 최근 4주 변화 기준.
① 국내 ETF 주간 점검 · ② 유형별 경쟁 현황 · ③ 데이터·SQL·검증. 데이터 기준일 2026-11-30, src/update_weekly.py 로 갱신.
데이터: KRX·한국은행 ECOS·네이버 데이터랩 공개 데이터를 가공한 집계값 (app/data/*.csv)
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="국내 ETF 주간 점검", page_icon="📊", layout="wide")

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
.block-container { padding-top: 0 !important; padding-bottom: 3rem !important; padding-left: 2.5rem !important; padding-right: 2.5rem !important; max-width: 1320px; }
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
.phead { background: linear-gradient(120deg, #0d2340 0%, #163e6e 60%, #1f5a9e 100%); border-radius: 18px; padding: 22px 28px 18px;
         margin-bottom: 18px; box-shadow: 0 8px 24px rgba(13,35,64,.18); color: #fff; }
.phead .eyebrow { font-size: 12.5px; font-weight: 600; color: #9fc3ee; letter-spacing: 1.5px; }
.phead h2 { font-size: 24px; font-weight: 800; color: #fff; margin: 4px 0 6px; padding: 0; }
.phead p { font-size: 14.5px; color: #e1ecf9; margin: 0; line-height: 1.6; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:first-child { display: none; }  /* 스타일만 담은 첫 요소: 배너 위 16px 간격 제거 */
.phead { border-top-left-radius: 0 !important; border-top-right-radius: 0 !important; margin-top: 0 !important; }
.hero, .phead { box-sizing: border-box; min-height: 128px; display: flex; flex-direction: column; justify-content: center; }
[data-testid="stHeaderActionElements"] { display: none !important; }
.ctitle { font-size: 17px; font-weight: 800; color: #14213a; margin: 2px 0 2px; }
.csub { font-size: 13px; color: #6b778c; margin-bottom: 8px; }
.tip { position: relative; display: inline-flex; align-items: center; justify-content: center; width: 18px; height: 18px; border-radius: 50%;
       background: #e6eaf1; color: #47546a; font-size: 12px; font-weight: 800; margin-left: 7px; vertical-align: 2px; cursor: help; outline: none; }
.tip .tipbox { display: none; position: absolute; left: 50%; top: 26px; transform: translateX(-50%); z-index: 50; width: max-content; max-width: min(440px, 86vw);
       background: #14213a; color: #fff; font-size: 12.5px; font-weight: 500; line-height: 1.6; padding: 9px 12px; border-radius: 8px;
       box-shadow: 0 4px 14px rgba(16,24,40,.18); white-space: normal; text-align: left; }
.tip:hover .tipbox, .tip:focus .tipbox { display: block; }
.tipbox .tt { display: block; font-size: 11.5px; font-weight: 800; color: #8fc0f5; letter-spacing: .3px; margin-top: 10px; padding-top: 9px; border-top: 1px solid rgba(255,255,255,.14); }
.tipbox .tt:first-child { margin-top: 0; padding-top: 0; border-top: 0; }
.tipbox .td { display: block; font-weight: 400; color: #e8eef7; margin-top: 3px; }
.insight { background: #f1f6fd; border-left: 4px solid #257de0; border-radius: 8px; padding: 10px 14px;
           font-size: 14px; color: #1f2d45; margin: 4px 0 6px; }
.note { font-size: 12.5px; color: #7a8599; margin-top: 2px; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 6px 0 16px; }
.kpi { background: #fff; border: 1px solid #e6eaf1; border-radius: 16px; padding: 16px 18px; box-shadow: 0 1px 3px rgba(16,24,40,.05); }
.kpi .l { font-size: 13px; color: #6b778c; font-weight: 600; }
.kpi .v { font-size: 30px; font-weight: 800; color: #14213a; margin: 4px 0 6px; letter-spacing: -0.5px; }
.kpi .d { display: inline-block; font-size: 12.5px; font-weight: 600; border-radius: 999px; padding: 2px 10px; }
.kpi .d.down { background: #eaf1fc; color: #1f5fc4; } .kpi .d.up { background: #fdecec; color: #c62828; }
.kpi .d.flat { background: #eef1f6; color: #4a5568; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.grid2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
.fcard { background: #fff; border: 1px solid #e6eaf1; border-radius: 16px; padding: 18px; box-shadow: 0 1px 3px rgba(16,24,40,.05); }
.fcard .no { display: inline-flex; width: 28px; height: 28px; border-radius: 8px; background: #163e6e; color: #fff;
             font-weight: 800; align-items: center; justify-content: center; font-size: 14px; }
.fcard h4 { font-size: 16px; font-weight: 800; color: #14213a; margin: 10px 0 6px; line-height: 1.4; }
.fcard p { font-size: 13.8px; color: #47546a; margin: 0; line-height: 1.6; }
.fcard .big { font-size: 22px; font-weight: 800; color: #257de0; margin: 8px 0 2px; }
.fcard .bigsub { font-size: 12px; color: #7a8599; margin: -2px 0 6px; }
.fcard .case { background: #f1f6fd; border-left: 4px solid #257de0; border-radius: 8px; padding: 9px 12px; font-size: 13.5px; color: #1f2d45; line-height: 1.6; margin-top: 10px; }
.fcard .tag { display: inline-block; font-size: 12px; font-weight: 700; color: #1f5a9e; background: #eaf2fc;
              border-radius: 6px; padding: 2px 8px; margin-top: 10px; }
.sec { font-size: 19px; font-weight: 800; color: #14213a; margin: 22px 0 10px; }
.bridge { margin: 16px 0 0; padding: 12px 18px; background: #eef3fa; border-radius: 12px; font-size: 14.5px; color: #1f2d45; line-height: 1.6; }
.sec .secsub { font-size: 13px; font-weight: 500; color: #7a8599; margin-left: 10px; }
.fcard details { margin-top: 10px; border-top: 1px dashed #e0e5ee; padding-top: 8px; }
.fcard summary { cursor: pointer; font-size: 13px; font-weight: 700; color: #257de0; }
.fcard details p { margin-top: 8px; font-size: 13px; }
.st-key-card32 { background: #fff5eb !important; border: 1px solid #f5d9bc !important; padding: 12px 20px 18px !important; }  /* 결론 카드 전용 색 */
.st-key-card32 .rh { font-size: 22px; font-weight: 800; color: #14213a; margin: 0; letter-spacing: -0.3px; }
.st-key-card32 .rh.mob { display: none; }
.st-key-card32 .rh .hl { color: #c2560c; }
.st-key-card32 .bang { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 50%; background: #e8730f; color: #fff; font-size: 15px; font-weight: 900; margin-right: 9px; vertical-align: 2px; }
.st-key-card32 [data-baseweb='select'] div { font-size: 13px !important; }
.st-key-card32 .rb { font-size: 15.5px; color: #14213a; line-height: 1.75; }
.foot { text-align: center; color: #8a94a6; font-size: 12.5px; margin-top: 28px; }
.foot a { color: #1f5a9e; }
@media (max-width: 900px) {
  .grid3, .grid2 { grid-template-columns: 1fr; }
  .kpis { grid-template-columns: 1fr 1fr; gap: 10px; }
  .kpi { padding: 12px 14px; } .kpi .v { font-size: 22px; } .kpi .l { font-size: 12px; }
  .kpi .d { font-size: 11px; padding: 2px 8px; border-radius: 10px; }
  .hero, .phead { min-height: 0; padding: 18px 20px 16px; }
  .hero .eyebrow, .hero .chip.src, .phead .eyebrow { display: none; }
  .hero h1 { font-size: 23px; } .phead h2 { font-size: 20px; }
  .phead { padding-top: 52px !important; }  /* 왼쪽 위 사이드바 열기 버튼(»)과 겹치지 않게 */
  .st-key-card32 [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 6px !important; }
  .st-key-card32 [data-testid="stColumn"] { min-width: 0 !important; width: auto !important; flex: 1 1 0 !important; }
  .st-key-card32 [data-testid="stColumn"]:first-child { display: none !important; }
  .st-key-card32 [data-testid="stColumn"]:nth-child(3) { flex: 2.6 1 0 !important; }
  .ctitle { position: relative; } .ctitle .tip { position: static; }
  .tip .tipbox { left: 0; right: 0; top: calc(100% + 6px); transform: none; width: auto; max-width: none; }
  .st-key-card32 .rh.mob { display: block; font-size: 17px; margin: 4px 0 4px; letter-spacing: -0.5px; } .st-key-card32 .bang { width: 20px; height: 20px; font-size: 13px; margin-right: 6px; }
  .st-key-card32 button { padding: 4px 4px !important; } .st-key-card32 button p { font-size: 13px !important; white-space: nowrap; }
  .st-key-card32 .rb { font-size: 14.5px; }
}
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
    ew = pd.read_csv(DATA / "etf_weekly.csv", dtype={"isu_cd": str}, parse_dates=["week"])
    big = pd.read_csv(DATA / "etf_bigdays.csv", dtype={"isu_cd": str}, parse_dates=["bas_dd"])
    mkt = pd.read_csv(DATA / "market_weekly.csv", parse_dates=["week", "dd"])
    ewa = pd.read_csv(DATA / "etf_weekly_all.csv", dtype={"isu_cd": str}, parse_dates=["week"])
    dima = pd.read_csv(DATA / "etf_dim_all.csv", dtype={"isu_cd": str})
    return monthly, weekly, rates, summ, em, meta, regimes, search, market, appx, age, ew, big, mkt, ewa, dima


monthly, weekly, rates, summ, em, meta, regimes, search, market, appx, age, ew, bigdays, mkt_w, ew_all, dim_all = load()

# ── 국내 상장 ETF 전체 주간 점검: 유형별 순자산(T)·KODEX 순자산(K)·운용사별 추정 순유입(F) ──
MKT_T = mkt_w.pivot_table(index="week", columns="cat", values="net_asset", aggfunc="sum").fillna(0)
MKT_K = (mkt_w[mkt_w["mgr"] == "삼성자산운용"].pivot_table(index="week", columns="cat", values="net_asset", aggfunc="sum")
         .reindex(index=MKT_T.index, columns=MKT_T.columns).fillna(0))
WEEK_DD = mkt_w.groupby("week")["dd"].first()
WEEKS = list(MKT_T.index)


def mkt_decomp(w_old, w_now):
    """전체 KODEX 점유율 변화 = Σ 유형 내 효과(평균 유형 비중 × 유형 내 KODEX 점유율 변화) + Σ 시장 구성 효과(유형 비중 변화 × 평균 유형 내 점유율). 중간점 분해라 합이 정확히 일치."""
    t0, t1, k0, k1 = MKT_T.loc[w_old], MKT_T.loc[w_now], MKT_K.loc[w_old], MKT_K.loc[w_now]
    w0, w1 = t0 / t0.sum(), t1 / t1.sum()
    s0, s1 = (k0 / t0).where(t0 > 0, 0.0), (k1 / t1).where(t1 > 0, 0.0)
    within, mix = (w0 + w1) / 2 * (s1 - s0) * 100, (w1 - w0) * (s0 + s1) / 2 * 100
    return dict(S0=k0.sum() / t0.sum() * 100, S1=k1.sum() / t1.sum() * 100, within=within, mix=mix, s0=s0 * 100, s1=s1 * 100, t1=t1)


def mkt_flow(w_old, w_now):
    """w_old 다음 주부터 w_now 주까지 4주간 유형·운용사별 추정 순유입액(원)."""
    f = mkt_w[(mkt_w["week"] > w_old) & (mkt_w["week"] <= w_now)]
    return f.pivot_table(index="cat", columns="mgr", values="net_flow", aggfunc="sum").reindex(columns=MGRS).fillna(0)


MK_NOW, MK_OLD = WEEKS[-1], WEEKS[-5]
MK_LAST = mkt_decomp(MK_OLD, MK_NOW)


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


def head(title, sub=None, tip=None):
    """카드 제목. tip을 주면 제목 옆 ? 아이콘에 마우스를 올리거나 누를 때 계산 방법 설명이 뜸"""
    if isinstance(tip, list):  # [(소제목, 내용), ...] → 소제목과 내용을 구분해 표시
        tip = "".join(f'<span class="tt">{t}</span><span class="td">{d}</span>' for t, d in tip)
    q = f'<span class="tip" tabindex="0">?<span class="tipbox">{tip}</span></span>' if tip else ""
    st.markdown(f'<div class="ctitle">{title}{q}</div>' + (f'<div class="csub">{sub}</div>' if sub else ""), unsafe_allow_html=True)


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
# 점검 알림: 파킹형 전체 KODEX 점유율이 4주 동안 1%p 이상 하락 (KB 4주 +0.5%p 이상은 경쟁사 동향 신호로 함께 표시)
ALERT_DROP, KB_SIG = -1.0, 0.5
k4_s = wk_all["삼성자산운용"].diff(4).dropna()
kb4_s = wk_all["KB자산운용"].diff(4).dropna()
alert_on = k4_s <= ALERT_DROP
alert_eps = alert_on & ~alert_on.shift(1, fill_value=False)
ep_id = alert_eps.cumsum()[alert_on]
eps_no_kb = sum(not (kb4_s[g.index] > KB_SIG).any() for _, g in ep_id.groupby(ep_id))


NAV = ["① 국내 ETF 주간 점검", "② 유형별 경쟁 현황", "③ 데이터·SQL·검증"]
if "nav" not in st.session_state:
    st.session_state.nav = NAV[0]


def go_nav(target, case_first=False):
    st.session_state.nav = target
    st.session_state.case_first = case_first  # ①의 해외주식 버튼으로 오면 ②에서 사례를 맨 위에


with st.sidebar:
    st.markdown('<div class="sb-brand"><span>KODEX WEEKLY CHECK</span>국내 ETF 주간 점검</div><div class="sb-label">목차</div>', unsafe_allow_html=True)
    st.radio("목차", NAV, key="nav", label_visibility="collapsed")
    st.markdown(f"""
    <div class="sb-info">
      <div><b>데이터 최신일</b> {meta['asof']}</div>
      <div>매주, 최근 4주 변화 기준</div>
      <div>공개 데이터 집계값</div>
      <a href="{GITHUB_URL}" target="_blank">GitHub 코드 보기 →</a>
    </div>
    """, unsafe_allow_html=True)
page = st.session_state.nav or NAV[0]


def fmt_week(w_):
    return f"{WEEK_DD[w_]:%Y.%m.%d}"


def inflow_drop_msg(name, kf, k0, k1, c0, c1, lead=""):
    """유형 안 KODEX 점유율이 떨어졌고 KODEX 추정 순유입액이 0 이상일 때: 순자산 증감으로 하락 방식을 나눈다."""
    rk = (k1 / k0 - 1) * 100 if k0 > 0 else 0.0
    rc = (c1 / c0 - 1) * 100 if c0 > 0 else 0.0
    if k1 < k0 and c1 < c0:
        return (f"<b>{name} KODEX에는 {kf:+,.0f}억 순유입됐지만 KODEX·경쟁사 순자산이 모두 줄었고 KODEX 감소율이 더 큼</b>"
                f"(순자산 KODEX {rk:+.1f}%, 경쟁사 {rc:+.1f}%) → 상품별 가격 변화 확인")
    if k1 < k0:
        return (f"<b>{name} KODEX에는 {kf:+,.0f}억 순유입됐지만 KODEX 순자산은 줄고 경쟁사 순자산은 늘었음</b>"
                f"(순자산 KODEX {rk:+.1f}%, 경쟁사 {rc:+.1f}%) → 상품별 가격 변화와 경쟁 상품 신규 자금 확인")
    return (f"<b>{name} KODEX에도 {kf:+,.0f}억 순유입됐지만 경쟁사가 더 빨리 큼</b>(순자산 KODEX {rk:+.1f}%, 경쟁사 {rc:+.1f}%)" + lead)


def sec_trend(sel, sel_dd):
    """파킹형 점유율·자금 흐름 추이: 월별 점유율(기준 주까지)과 최근 8주 주간 추정 순유입액"""
    m, w = monthly, weekly
    ws = share_table(w, "week")
    with st.container(border=True, key="card1"):
        head("운용사별 순자산 점유율", f"파킹형 전체 · 월말 기준, 마지막 점은 {sel_dd:%Y.%m.%d}", tip=[("기준", "마지막 점은 고른 주의 주말 값이고, 그 뒤 자료는 표시하지 않습니다.")])
        sh = share_table(m, "month").loc["2022-06-01":]
        sh.index = sh.index + pd.offsets.MonthEnd(0)
        sh = sh[sh.index < sel_dd]
        sh.loc[sel_dd] = ws.loc[sel]
        fig = go.Figure()
        for g in MGRS:
            fig.add_scatter(x=sh.index, y=sh[g], name=LABEL[g], line=dict(color=COLOR[g], width=2.6), hovertemplate="%{y:.1f}%")
        fig.update_yaxes(title="점유율 (%)", range=[0, 100])
        st.plotly_chart(style(fig, 360), width=W)
    with st.container(border=True, key="card3"):
        head(f"{sel_dd:%m/%d}까지 8주 운용사별 주간 추정 순유입액", "파킹형 전체 · 억 원", tip=[("계산", "추정 순유입액 = 상장좌수 변화 × NAV")])
        wf = w.groupby(["week", "mgr"])["net_flow"].sum().unstack().reindex(columns=MGRS).fillna(0).loc[:sel].iloc[-8:] / 1e8
        fig = go.Figure()
        for g in MGRS:
            fig.add_bar(x=wf.index, y=wf[g], name=LABEL[g], marker_color=COLOR[g], hovertemplate="%{y:,.0f}억")
        fig.update_layout(barmode="group")
        st.plotly_chart(style(fig, 320), width=W)


def parking_sub(sel):
    """파킹형 세부 유형(머니마켓·CD금리·KOFR)별 KODEX 점유율 4주 변화 기여. 2단계 판단 한 줄과 거래일 점검이 같은 계산을 씀"""
    tw = weekly.groupby(["week", "sub_category"])["net_asset"].sum().unstack()
    kw = weekly[weekly["mgr"] == "삼성자산운용"].groupby(["week", "sub_category"])["net_asset"].sum().unstack().reindex(columns=tw.columns).fillna(0)
    w_old = tw.index[tw.index.get_loc(sel) - 4]
    wt = (tw.loc[sel] / tw.loc[sel].sum() + tw.loc[w_old] / tw.loc[w_old].sum()) / 2
    s_now, s_old = kw.loc[sel] / tw.loc[sel] * 100, kw.loc[w_old] / tw.loc[w_old] * 100
    return tw, kw, w_old, s_old, s_now, (wt * (s_now - s_old)).sort_values()


def sec_parking(sel, sel_dd, old_dd):
    st.markdown(f'<div class="sec">파킹형 거래일 점검 <span class="secsub">{sel_dd:%Y.%m.%d} 기준 주 · 세부 유형 → 상품 → 추정 순유입·순유출이 큰 날</span></div>', unsafe_allow_html=True)

    # ── 점검 알림이 켜지면 이번 주 무엇을 확인할까: 유형별 하락 기여 → KODEX 상품의 큰 환매일 → 경쟁사 큰 설정일 (제안 ①) ──
    with st.container(border=True, key="card24"):
        tw, kw, w_old, s_old, s_now, contrib = parking_sub(sel)
        w_now = sel
        top = contrib.index[0]
        d0, d1 = pd.Timestamp(tw.index[tw.index.get_loc(sel) - 3]), pd.Timestamp(w_now) + pd.Timedelta(days=6)  # 비교 시작 주 다음 주 월요일 ~ 마지막 주 일요일
        info = summ[["isu_cd", "isu_nm", "mgr", "sub_category"]]
        wk_ = ew[(ew["week"] >= d0) & (ew["week"] <= w_now)].merge(info, on="isu_cd")
        wk_ = wk_[wk_["sub_category"] == top].groupby(["isu_cd", "isu_nm", "mgr"], as_index=False)[["net_flow", "ind"]].sum()
        bd = bigdays[(bigdays["bas_dd"] >= d0) & (bigdays["bas_dd"] <= d1)].merge(info, on="isu_cd")
        bd = bd[bd["sub_category"] == top]
        kx, kbd = wk_[wk_["mgr"] == "삼성자산운용"], bd[bd["mgr"] == "삼성자산운용"]
        alert_now = bool(alert_on.get(sel, False))  # 알림이 켜진 주에만 영업팀 확인 요청, 기준 미달 주는 참고용
        ask = "영업팀에 확인할 상품·거래일" if alert_now else "참고할 상품·거래일"
        head(f"{ask} · {'점검 알림 켜짐' if alert_now else '알림 기준 미달, 영업팀 요청 없음'}", f"파킹형 전체 · {d0:%m/%d}~{sel_dd:%m/%d} 4주",
             tip=[("찾는 방법", "KODEX 점유율 변화를 유형별로 나누고, 기여가 가장 큰 유형에서 추정 순유입·순유출이 큰 날(하루 300억 이상, 설정·환매가 상계된 순액)을 자동으로 찾습니다."), ("날짜 기준", "KRX 상장좌수 반영일. 파킹형은 순자산이 하루 먼저 움직이므로 전 거래일 순자산 변화와 함께 봅니다.")])
        if alert_on.get(sel, False):
            st.error(f"**점검 알림{' (새로 발생)' if alert_eps.get(sel, False) else ' (지난주부터 계속)'}** 파킹형 전체 KODEX 점유율 4주간 {k4_s.loc[sel]:+.1f}%p")
        else:
            st.success(f"파킹형 전체 KODEX 4주 변화 {k4_s.loc[sel]:+.1f}%p · 알림 기준({ALERT_DROP:.0f}%p) 미달 → 아래 상품·거래일은 참고용")
        kb_on = kb4_s.loc[sel] > KB_SIG
        st.markdown(f"<div class='note'>경쟁사 동향: KB(RISE) 4주 {kb4_s.loc[sel]:+.1f}%p{' · 빠르게 상승 중' if kb_on else ''}</div>", unsafe_allow_html=True)

        k_flow = kx["net_flow"].sum() / 1e8
        cbd = bd[(bd["mgr"] != "삼성자산운용") & (bd["net_flow"] > 0)]
        kN0, kN1 = kw.loc[w_old, top], kw.loc[w_now, top]
        cN0, cN1 = tw.loc[w_old, top] - kN0, tw.loc[w_now, top] - kN1
        tail = "" if alert_now else f" · 파킹형 전체 4주 {k4_s.loc[sel]:+.1f}%p로 알림 기준({ALERT_DROP:.0f}%p) 미달이라 영업팀 확인 요청은 하지 않음"
        if contrib.min() >= 0:
            if alert_now:  # 파킹형 전체는 알림 기준을 넘었지만 세부 유형 안에서는 하락 없음 → 세부 유형 간 비중 변화 때문
                insight(f"<b>세부 유형 안에서는 KODEX 점유율이 떨어진 곳이 없습니다</b>(파킹형 전체 4주 {k4_s.loc[sel]:+.1f}%p). "
                        "전체 하락은 세부 유형 간 비중 변화 때문이라 특정 상품·거래일을 고르지 않고, 영업팀에는 세부 유형 비중 변화를 공유")
            else:
                insight(f"<b>이 주에는 파킹형 어느 세부 유형에서도 KODEX 점유율이 떨어지지 않았습니다</b>(파킹형 전체 4주 {k4_s.loc[sel]:+.1f}%p). 확인 요청 없음")
        elif k_flow < 0 and not kbd[kbd["net_flow"] < 0].empty:
            # (나) KODEX 상품에서 실제로 돈이 빠짐 → 그 환매 건 확인
            big = kbd.loc[kbd["net_flow"].idxmin()]
            ind_b = kx.loc[kx["isu_cd"] == big["isu_cd"], "ind"].sum() / 1e8
            if ind_b > 0:
                why = f"같은 기간 이 상품의 개인 장내 순매수는 {ind_b:+,.0f}억" + (". 누가 환매했는지는 공개 데이터로 알 수 없어 판매사 경위 확인이 먼저" if alert_now else "")
            else:
                why = f"같은 기간 이 상품의 개인 장내 순매수도 {ind_b:+,.0f}억"
            insight(f"<b>하락 방식: KODEX 상품에서 돈이 빠짐</b>({top}형 KODEX 4주 추정 순유입액 {k_flow:+,.0f}억) → {ask}: <b>{big['isu_nm']} {big['bas_dd']:%m/%d} 추정 순유출 {abs(big['net_flow']) / 1e8:,.0f}억</b>(상장좌수 기준, 전 거래일 순자산 변화와 함께)"
                    + ("의 판매사 경위와 후속 자금 일정. " if alert_now else ". ")
                    + f"{why}. 경쟁사 추정 순유입 최대일은 비교할 시장 사건으로만 표시" + tail)
        elif k_flow < 0:
            # (나') KODEX 상품에서 돈이 빠졌지만 하루 300억 이상 추정 순유출일은 없음
            insight(f"<b>하락 방식: KODEX 상품에서 돈이 빠짐</b>({top}형 KODEX 4주 추정 순유입액 {k_flow:+,.0f}억). 하루 300억 이상 추정 순유출일은 없음 → {ask}: "
                    "2번 표에서 4주 동안 많이 빠진 상품" + (" (판매사 경위 확인)" if alert_now else "") + tail)
        else:
            # (가) KODEX에는 순유입 → 순자산 증감으로 경쟁사가 더 빨리 컸는지, 둘 다 줄었는지 구분
            top_c = cbd.loc[cbd["net_flow"].idxmax()] if not cbd.empty else None
            where = (f" → {ask}: 경쟁사에 큰돈이 들어온 <b>{top_c['isu_nm']} {top_c['bas_dd']:%m/%d} +{top_c['net_flow'] / 1e8:,.0f}억</b> 등을 보고, "
                     "자사 판매 채널에서 같은 시기 신규 자금을 얼마나 확보했는지" if top_c is not None
                     else f" → {ask}: 같은 유형 경쟁 상품의 신규 자금과 자사 판매 채널의 신규 자금 확보")
            insight("<b>하락 방식:</b> " + inflow_drop_msg(f"{top}형", k_flow, kN0, kN1, cN0, cN1, where) + tail)
        # 4주 누적 순유출이 가장 큰 KODEX 상품과, 하락 기여 1위 세부 유형에서 고른 거래일이 다를 때 그 이유
        allk = ew[(ew["week"] >= d0) & (ew["week"] <= w_now)].merge(info, on="isu_cd")
        allk = allk[allk["mgr"] == "삼성자산운용"].groupby(["isu_nm", "sub_category"], as_index=False)["net_flow"].sum().sort_values("net_flow")
        if contrib.min() < 0 and not allk.empty and allk.iloc[0]["net_flow"] < 0 and allk.iloc[0]["sub_category"] != top:
            a_ = allk.iloc[0]
            st.markdown(f"<div class='note' style='color:#14213a'><b>왜 이 상품인가:</b> 4주 누적 순유출은 {a_['isu_nm']}({a_['net_flow'] / 1e8:+,.0f}억)가 가장 컸지만, "
                        f"{a_['sub_category']}형 안 KODEX 점유율은 {s_old[a_['sub_category']]:.1f}% → {s_now[a_['sub_category']]:.1f}%로 {'덜 떨어져' if s_now[a_['sub_category']] < s_old[a_['sub_category']] else '오히려 올라'} 기여가 {contrib[a_['sub_category']]:+.2f}%p입니다. "
                        f"파킹형 점유율 하락에 가장 크게 기여한 세부 유형은 {top}형({contrib[top]:+.2f}%p)이어서, {ask}은 {top}형에서 골랐습니다.</div>",
                        unsafe_allow_html=True)
        dec = pd.DataFrame({"세부 유형": contrib.index, "세부 유형 안 KODEX 점유율": [f"{s_old[c]:.1f}% → {s_now[c]:.1f}%" for c in contrib.index],
                            "기여(%p)": [f"{v:+.2f}" for v in contrib.values]})
        if contrib.min() >= 0:  # 하락한 세부 유형이 없으면 상품·거래일 표 없이 세부 유형 표만
            st.markdown("**세부 유형별**")
            st.dataframe(dec, hide_index=True, width=W)
        else:
            note("날짜는 KRX 상장좌수 반영일 기준 (파킹형은 순자산이 하루 먼저 움직임)")
            c1, c2, c3 = st.columns([1.15, 1.45, 1.3])
            with c1:
                st.markdown("**1. 어느 세부 유형에서**")
                st.dataframe(dec, hide_index=True, width=W)
            with c2:
                st.markdown(f"**2. {top}형 KODEX 상품** (억 원, 개인 = 장내 순매수)")
                rows = []
                for _, r in kx.iterrows():
                    d_ = kbd[(kbd["isu_cd"] == r["isu_cd"]) & (kbd["net_flow"] < 0)]
                    mn = d_.loc[d_["net_flow"].idxmin()] if not d_.empty else None
                    rows.append({"상품": r["isu_nm"].replace("KODEX ", ""), "4주 추정 순유입액": f"{r['net_flow'] / 1e8:+,.0f}", "개인": f"{r['ind'] / 1e8:+,.0f}",
                                 "순유출 최대일": f"{mn['bas_dd']:%m/%d} {mn['net_flow'] / 1e8:,.0f}" if mn is not None else "-"})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width=W)
            with c3:
                st.markdown("**3. 같은 유형 경쟁사** (억 원)")
                rows = []
                for g_ in [m for m in MGRS if m != "삼성자산운용"]:
                    g, gd = wk_[wk_["mgr"] == g_], bd[(bd["mgr"] == g_) & (bd["net_flow"] > 0)]
                    if g.empty:
                        continue
                    mx = gd.loc[gd["net_flow"].idxmax()] if not gd.empty else None
                    rows.append({"운용사": LABEL[g_], "4주 추정 순유입액": f"{g['net_flow'].sum() / 1e8:+,.0f}",
                                 "순유입 최대일": f"{mx['bas_dd']:%m/%d} {mx['isu_nm'].split()[0]} +{mx['net_flow'] / 1e8:,.0f}" if mx is not None else "-"})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width=W)
        ao_, ae_ = alert_on.loc[:sel], alert_eps.loc[:sel]  # 기준 주까지의 이력만 (과거 주를 고르면 그 시점에 알 수 있던 건수)
        n_w, n_on, n_ep = len(ao_), int(ao_.sum()), int(ae_.sum())
        ep_ = ae_.cumsum()[ao_]
        miss_ = sum(not (kb4_s[g.index] > KB_SIG).any() for _, g in ep_.groupby(ep_))
        hist = (f"{k4_s.index[0]:%Y.%m.%d}~{sel_dd:%Y.%m.%d} {n_w}주 중 {n_on}주, 연속된 주를 묶으면 {n_ep}건" +
                (f"이며 그중 {miss_}건은 'KB 4주 +0.5%p' 기준이었다면 놓쳤을 건." if n_ep else "."))
        note(f"알림 기준: 파킹형 전체 KODEX 점유율이 4주간 {abs(ALERT_DROP):.0f}%p 이상 하락(운영하며 조정할 값). 기준 주까지 알림 이력: {hist}  표의 숫자·날짜와 하락 방식(KODEX 순유출인지, 순유입인데 경쟁사가 더 빨리 컸는지, 양쪽 순자산이 모두 줄었는지)에 따른 문구는 데이터에서 매주 자동 산출하며, 영업팀 확인 요청은 알림이 켜진 주에만 표시(기준 미달 주는 참고용). "
             "누가 설정·환매했는지, 같은 고객의 이동인지는 공개 데이터로 알 수 없음")


def sec_case11():
    """11월 고정 사례: 국내 ETF 전체(0단계) → 파킹형 → 머니마켓 → 11/25 순자산·11/26 상장좌수 감소."""
    w_o = next(w_ for w_ in WEEKS if WEEK_DD[w_] == pd.Timestamp("2026-10-30"))
    w_n = next(w_ for w_ in WEEKS if WEEK_DD[w_] == pd.Timestamp("2026-11-30"))
    d_ = mkt_decomp(w_o, w_n)
    pk = d_["within"]["파킹형"]
    rank = int((d_["within"] < pk).sum()) + 1
    insight(f"<b>0단계 국내 ETF 전체</b> 11월(월말 대비, 2026.10.30 → 11.30) KODEX 점유율 {d_['S0']:.2f}% → {d_['S1']:.2f}%. "
            f"유형별로 나누면 파킹형 기여 {pk:+.2f}%p로 하락 기여 {rank}위(파킹형 안 KODEX 점유율 {d_['s0']['파킹형']:.1f}% → {d_['s1']['파킹형']:.1f}%). "
            "위 주간 점검의 최근 4주(11/06 → 11/30)와는 비교 시작일이 달라 숫자가 다름")
    st.markdown('''
<div class="fcard"><h4>제안 ① 국내 ETF 전체 → 파킹형 2단계 주간 점검: 자사 유출인지 경쟁사 성장인지 가려 확인할 상품·날짜를 전달</h4>
        <p>매주 국내 ETF 전체 KODEX 점유율의 최근 4주 변화를 유형별로 나눠 가장 크게 끌어내린 유형과 상품을 찾고(1단계), 파킹형은 KODEX 점유율이 4주간 1%p 이상 떨어지면 알림을 띄워 하락이 난 유형의 KODEX 상품과 경쟁사의 추정 순유입·순유출이 큰 날(상장좌수 기준)을 개인 순매수와 나란히 자동으로 찾습니다. KODEX 상품에서 돈이 빠졌으면 그 거래일 전후의 경위를, 돈은 들어왔지만 시장보다 덜 늘었으면 경쟁사 신규 자금과 자사 판매 채널을 점검하도록 영업팀에 요청합니다.</p>
        <div class="case"><b>2026년 11월 실제 사례</b> 머니마켓형 시장은 3,041억 커졌고 개인도 1,456억 순매수했는데 KODEX 머니마켓액티브에서 2,934억이 빠졌습니다. 이 상품의 <b>순자산은 11/25에 5,187억 줄었고, 다음 거래일인 11/26에 상장좌수가 489만 좌 줄었습니다(26일 NAV로 환산 5,201억)</b>. 같은 유출이 두 지표에 하루 차이로 잡힌 것이라 25~26일을 함께 봅니다. 이 규모는 이틀의 장내 총거래대금(625억·672억)보다 훨씬 컸고, 이틀 모두 개인은 순매수했습니다(+74억·+297억). 누가 환매했는지는 공개 데이터로 알 수 없어, 개인 광고보다 이 이틀의 경위를 판매사에 먼저 확인합니다.</div>
        <span class="tag">목표 · 다음 정체기 하락폭 5%p → 2%p 이내 (알림 중 경위를 확인한 비율도 기록)</span>
        <details><summary>세부 계획</summary><p><b>왜 11월인가</b> 머니마켓형에서 KODEX 점유율이 떨어진 달은 27개월 중 8번. 5번은 KODEX에도 돈이 들어왔지만 경쟁사가 더 빨리 컸고, 2번은 분기말·반기말에 시장 전체가 줄며 KODEX에서도 빠짐. 시장이 커졌는데 KODEX에서 돈이 빠진 달은 2026년 11월 한 번(ACE·1Q도 순유출). 8번 모두 개인은 KODEX 머니마켓을 순매수. 월간 순유출(2,934억)보다 11/26 추정 순유출(5,201억, 상장좌수 기준)이 큰 것은 다른 날 순유입과 상계됐기 때문. 11월 KODEX 점유율 하락 2.0%p 중 머니마켓형 1.2%p. 같은 달 TIGER +4,724억(11/19 추정 순유입 5,635억, 상장좌수 기준), KB(RISE) +3,561억은 비교할 시장 사건으로만 표시. 같은 고객의 이동인지는 공개 데이터로 알 수 없음<br><b>알림 규칙</b> 파킹형 전체 KODEX 점유율 4주 −1%p 이상(운영하며 조정). 75주 중 21주, 연속된 주를 묶으면 7건이며 그중 2건은 'KB 4주 +0.5%p' 기준이었다면 놓쳤을 건. KB 급상승은 경쟁사 동향 신호로 따로 표시<br><b>분기말 점검</b> 분기말 월말 3일 일평균 −195억(보통 달 +924억)이 반복되어 분기 마지막 주에 재예치 일정 안내<br><b>설득 자료</b> KODEX CD금리 일평균 거래대금 4,563억, 자사 저보수 대안 KODEX CD금리(총보수 0.02%). KOFR 보수 인하는 신중(0.05% → 0.03%이면 보수 수입 유지에 순자산 +67% 필요)</p></details></div>
''', unsafe_allow_html=True)


def sec_rates():
    st.markdown('''
<div class="fcard"><h4>저금리 유지기에 5%p 잃은 KODEX 점유율, 11월 말에도 회복 못 했다</h4>
        <div class="big">56.5% → 51.5% → 52.2%</div><div class="bigsub">2025.6 말 → 2026.7.15 → 2026.11 말 (파킹형 전체 순자산 기준)</div><p>그사이 KB는 9.6% → 13.1%로 올랐습니다. 10월 54.2%까지 회복했지만 11월 52.2%로 되돌아왔습니다. 이전 고금리 유지기에는 오히려 올랐습니다.</p></div>
''', unsafe_allow_html=True)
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
        fig.add_bar(x=f.index, y=f, marker_color=["#e0464a" if v >= 0 else "#2f6fd6" for v in f], name="순유입", showlegend=False,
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



def sec_retail():
    c1, c2 = st.columns([1.15, 1])
    with c1, st.container(border=True, key="card7"):
        head("운용사별 상품 순유입과 개인 장내 순매수 (조 원)", "파킹형 상장 28종목 · 상장일~기준일 누적")
        g = summ.groupby("mgr")[["flow", "ind"]].sum().reindex(MGRS)
        amt = pd.DataFrame({"상품 순유입": g["flow"] / 1e12, "개인 장내 순매수": g["ind"] / 1e12})
        fig = go.Figure()
        for nm, c in [("상품 순유입", "#1d2d50"), ("개인 장내 순매수", "#257de0")]:
            fig.add_bar(x=[LABEL[m] for m in amt.index], y=amt[nm], name=nm, marker_color=c,
                        text=[f"{v:.1f}조" for v in amt[nm]], textposition="outside", hovertemplate="%{y:.2f}조")
        fig.update_layout(barmode="group")
        fig.update_yaxes(range=[0, amt.values.max() * 1.18])
        st.plotly_chart(style(fig, 340), width=W)
        ratio = " · ".join(f"{LABEL[m]} {g.loc[m, 'ind'] / g.loc[m, 'flow'] * 100:.0f}%" for m in g.index)
        note(f"순유입 대비 개인 순매수: {ratio}. 순유입(상장좌수 변화 × NAV)은 설정·환매를, 개인 순매수는 거래소 매매를 재는 서로 다른 값이라 둘의 차이로 누가 설정·환매했는지 추정하지 않음")
    with c2:
        st.markdown('''
<div class="fcard"><h4>저금리 유지기, 개인은 KODEX를 순매수했지만 상품 전체에서는 자금이 빠졌다</h4>
        <div class="big">개인 순매수의 82%가 KODEX</div><div class="bigsub">2025.7~2026.7.15 · 파킹형 28종목 개인 순매수 1.52조 중 1.25조</div><p>개인은 KODEX를 1.25조 순매수했지만 같은 기간 KODEX 파킹형 ETF 전체로는 0.37조 순유출이었습니다. 반대로 KB(RISE)는 개인이 0.14조 순매도했는데도 상품 전체로는 1.47조가 들어와 점유율이 올랐습니다.</p></div>
''', unsafe_allow_html=True)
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



def sec_search():
    c1, c2 = st.columns([1, 1.15])
    with c1:
        st.markdown('''
<div class="fcard"><h4>네이버에서 '파킹통장' 검색은 '파킹형 ETF'보다 59배 많았다</h4>
        <div class="big">59배</div><div class="bigsub">2026년 1~11월 · 네이버 데이터랩</div><p>2024년 이후 매년 50배 이상(2024년 54배, 2025년 53배, 2026년 59배). 상품명 검색(KODEX·TIGER·RISE, 최근 52주)은 92%가 KODEX입니다. '파킹통장' 검색자에게 ETF를 어떻게 설명해야 판매사 이동으로 이어질지는 실험으로 확인합니다(제안 ②).</p></div>
''', unsafe_allow_html=True)
    with c2:
        with st.container(border=True, key="card8"):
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
        head('"파킹통장" ÷ "파킹형 ETF" 검색', "네이버 데이터랩 · 12주 이동평균 · 2024년~", tip=[("계산", "데이터랩 값은 같은 조회 안에서만 비교 가능한 상대지수라, 두 검색어를 한 번에 조회해 비율을 냈습니다.")])
        cat = search[search["query"] == "category"].pivot(index="dt", columns="term", values="value")
        cat = cat[cat.index <= "2026-11-23"]  # 마지막 주(11/30~)는 불완전 → 제외 (보고서와 동일)
        y26 = cat[cat.index.year == 2026].mean()
        ratio = (cat["파킹통장"].rolling(12).mean() / cat["파킹형 ETF"].rolling(12).mean()).dropna()
        ratio = ratio[ratio.index >= "2024-01-01"]  # 2023년 초는 분모가 0에 가까워 비율이 튀므로 제외
        insight(f'2026년 평균 기준 파킹통장 검색이 파킹형 ETF의 약 {y26["파킹통장"] / y26["파킹형 ETF"]:.0f}배. "파킹통장" 검색 자체는 2024년 이후 줄었지만 두 검색어의 비율은 매년 50배 이상 → 네이버 검색에서는 여전히 "파킹통장"이라는 말이 압도적')
        fig = go.Figure(go.Scatter(x=ratio.index, y=ratio, line=dict(color="#257de0", width=2.6), fill="tozeroy",
                                   fillcolor="rgba(37,125,224,.08)", hovertemplate="%{y:.0f}배"))
        st.plotly_chart(style(fig, 280), width=W)
        note("검색지수는 조회 안의 상대값이라 검색자 수·인지도를 직접 재지 않음. 검색이 개인 순매수를 선행하는 관계도 확인되지 않음(주간 상관 ±0.1 이하) → 광고 검색어를 고르는 근거로만 사용")

    with st.container(border=True, key="card25"):
        head("연령대별: 어떤 말로 찾나", "네이버 데이터랩 · 최근 12개월(2025.12~2026.11)", tip=[("계산", "연령대마다 따로 조회해, 같은 조회 안 두 검색어의 비율을 비교했습니다.")])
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

    st.markdown('''
<div class="fcard"><h4>제안 ② '파킹통장' 검색자 대상 설명 방식 비교 실험</h4>
        <p>'파킹통장 비교'·'파킹통장 대신'·'CMA' 검색으로 KODEX 광고에 들어온 방문자를 무작위로 둘로 나눠, 출금 시점부터 설명하는 본문("이 돈을 언제 다시 쓸 예정인가요?")과 상품부터 설명하는 본문을 4주간 보여줍니다. 판매사 이동 버튼을 누른 비율로 어느 설명을 쓸지 정하고, 광고비 확대는 판매사 집계로 순증 잔액과 유지 기간을 확인한 뒤 판단합니다.</p>
        <span class="tag">판단 지표 · 판매사 이동 버튼을 누른 고유 방문자 ÷ 배정된 고유 방문자</span>
        <details><summary>세부 계획</summary><p><b>왜 이 검색자인가</b> 파킹통장 검색이 파킹형 ETF의 59배. 유튜브 검색 상위 50건 중 원화 파킹형 ETF 관련 제목은 '파킹통장' 0건, '파킹통장 비교' 2건, '파킹형 ETF' 47건(12/3, 제목 기준이며 설명란에만 언급한 영상은 따로 있음). 12/3 확인한 네이버 '파킹통장' 검색광고 화면에는 은행·증권금융·보험 상품만<br><b>검색어 순서</b> 이미 다른 선택지를 찾는 '파킹통장 비교'·'파킹통장 대신'·'CMA'부터 시작하고 '파킹통장' 단독은 그다음에 시험(검색 의도가 통장이라 전환이 낮을 수 있어 작은 예산으로 확인)<br><b>채널</b> 네이버 검색광고(파워링크), 다음으로 유튜브 검색광고<br><b>두 본문</b> 상품 정보·위험 안내·비교표(예금자보호·세금·비용)·판매사 이동 버튼은 같게 두고 첫 설명의 순서만 바꿈. 설명형은 "이 돈을 언제 다시 쓸 예정인가요?"로 시작해 다시 쓸 시점 → 원금 변동 가능성 → 매도 후 현금이 들어오는 날(2영업일 뒤) 순으로, 상품형은 KODEX 머니마켓액티브 소개부터 시작. 수집한 영상들이 다룬 주제(<a href="https://youtu.be/10vzD2N4iio" target="_blank">손실</a>·<a href="https://youtu.be/s-bQCRShmj0" target="_blank">세금</a>·<a href="https://youtu.be/zh1VhoqePfg" target="_blank">수수료</a>)를 두 안의 소재로 사용<br><b>연령대</b> 판단은 전체 결과로 먼저 하고, 방문자가 충분히 모이면 연령대별로 확인. 젊을수록 'ETF'라는 말로 찾지 않아(파킹통장÷파킹형 ETF 검색 비율: 20대 220배, 50대 이상 23배) "20~30대는 설명형이 낫다"는 가설을 미리 적어 둠<br><b>메시지 원칙</b> 광고·본문 모두 "예금이 아닌 투자상품"임을 먼저 밝히고, 예금과 같은 선에서 비교하지 않으며 예금자보호 미적용·원금 손실 가능·매도 대금 2영업일 후 입금·수익률 비보장을 표시, 준법감시 사전 심의<br><b>확대·중단</b> 집행 전에 클릭당 허용 비용과 의미 있는 최소 개선폭을 정함. 4주 뒤 그 이상 차이가 나면 나은 쪽을 채택, 불분명하면 보류, 둘 다 허용 비용을 넘으면 중단<br><b>광고비 확대</b> 클릭 비율은 어느 설명을 쓸지 정하는 데만 쓰고, 예산 확대는 판매사 집계로 순증 잔액·유지 기간을 확인한 뒤 판단(보수가 낮은 상품이라 클릭만으로는 비용 회수를 알 수 없음)</p></details></div>
''', unsafe_allow_html=True)


# ── 메뉴별 머리말 (② ③) ──
PAGE_HEAD = {
    NAV[1]: ("유형별 경쟁 현황 · 2026.11.30 기준",
             "유형별 시장 규모·KODEX 점유율·추정 순유입액을 비교하고, 해외주식은 미국 대표지수 ETF 사례를 봅니다."),
    NAV[2]: ("이 숫자들은 어떻게 만들었나?",
             "데이터 출처, 추정 순유입액과 점유율 분해 방법, SQL 최적화, 주간 갱신·검증, 한계를 정리했습니다."),
}

# ── ②에서 쓰는 유형별 고정 집계 (2026.11.30) ──
mkc = market.copy()
cat_tot = mkc.groupby("cat")[["n", "net_asset", "flow_rehike"]].sum()
sam_c = mkc[mkc["mgr"] == "삼성자산운용"].set_index("cat").reindex(cat_tot.index).fillna(0)
cat_tot["sam_na"] = sam_c["net_asset"] / cat_tot["net_asset"] * 100
cat_tot["sam_fl"] = sam_c["flow_rehike"] / cat_tot["flow_rehike"] * 100
cat_tot["na_rank"] = cat_tot["net_asset"].rank(ascending=False, method="min").astype(int)
cat_tot["fl_rank"] = cat_tot["flow_rehike"].rank(ascending=False, method="min").astype(int)
OV = "해외주식"

# ── 헤더: 세 메뉴 같은 형식 (메뉴 이름 → 질문 → 한 줄 설명) ──
PAGE_HEAD[NAV[0]] = ("이번 주 KODEX 점유율, 어디부터 점검할까?",
                     "국내 상장 ETF 전체의 최근 4주 KODEX 점유율 변화를 유형별로 나눠, 먼저 살펴볼 유형과 상품을 찾습니다.")
q, desc = PAGE_HEAD[page]
st.markdown(f"""
<div class="phead"><div class="eyebrow">{page}</div><h2>{q}</h2><p>{desc}</p></div>
""", unsafe_allow_html=True)

# ── ① 국내 ETF 주간 점검 ──
if page == NAV[0]:
    # 기준 주: 위젯 상태는 화면을 떠나면 지워지므로 별도 값(week_sel)에 보관해 ② → ① 으로 돌아와도 유지
    qw = st.query_params.get("week")  # ?week=2025-08-29 처럼 주 안의 날짜를 주면 그 주로 열기 (특정 주차 공유용)
    if "week_sel" not in st.session_state:
        st.session_state.week_sel = next((w_ for w_ in WEEKS[4:] if qw and w_ <= pd.Timestamp(qw) < w_ + pd.Timedelta(days=7)), WEEKS[-1])
    if "wk1" not in st.session_state:
        st.session_state.wk1 = st.session_state.week_sel

    OPTS = WEEKS[4:]

    def _keep_week():
        st.session_state.week_sel = st.session_state.wk1

    def _move_week(step):  # 이전 주·다음 주·최신 주 버튼 (위젯보다 먼저 실행되는 콜백이라 슬라이더 값을 바꿀 수 있음)
        i = OPTS.index(st.session_state.wk1)
        st.session_state.wk1 = OPTS[-1] if step is None else OPTS[min(max(i + step, 0), len(OPTS) - 1)]
        st.session_state.week_sel = st.session_state.wk1

    # 기준 주 선택은 점검 결과 카드의 제목 줄에 (따로 카드를 두지 않아 자리를 적게 차지)
    box = st.container(border=True, key="card32")
    with box:
        cur = st.session_state.wk1
        h0, h1, h2, h3 = st.columns([4.2, 0.32, 0.88, 0.32], vertical_alignment="center")
        ttl = h0.empty()  # 제목(이번 주 우선 점검)은 고른 주가 정해진 뒤 채움
        h1.button("◀", on_click=_move_week, args=(-1,), disabled=cur == OPTS[0], width="stretch", help="이전 주")
        with h2:
            sel = st.selectbox("기준 주", options=OPTS[::-1], key="wk1", on_change=_keep_week, format_func=fmt_week, label_visibility="collapsed")
        h3.button("▶", on_click=_move_week, args=(1,), disabled=cur == OPTS[-1], width="stretch", help="다음 주")
    st.session_state.week_sel = sel
    sel_i = WEEKS.index(sel)
    sel_old, sel_dd, old_dd = WEEKS[sel_i - 4], WEEK_DD[sel], WEEK_DD[WEEKS[sel_i - 4]]
    mk = mkt_decomp(sel_old, sel)
    mf = mkt_flow(sel_old, sel)
    dS, wsum, msum = mk["S1"] - mk["S0"], mk["within"].sum(), mk["mix"].sum()
    worst = mk["within"].idxmin()
    order = mk["within"].sort_values().index
    cats = list(order)
    wv = mk["within"][worst]
    # 첫 화면의 답: "이번 주 우선 점검은 ○○입니다"를 가장 크게, 근거 두 문장은 그 아래
    move = "올랐습니다" if dS > 0.005 else "내렸습니다" if dS < -0.005 else "거의 변하지 않았습니다"
    live = f"({sel_dd.month}월 {sel_dd.day}일 현재, 진행 중인 주 포함) " if sel == WEEKS[-1] else ""
    s1 = f"최근 4주간 {live}국내 ETF 전체에서 KODEX 점유율은 <b>{mk['S0']:.2f}% → {mk['S1']:.2f}%</b>로 {move}."
    if wv < 0:
        headline = f"<span class='bang'>!</span>이번 주 우선 점검은 <span class='hl'>{worst}</span>입니다."
        s2 = (f"같은 기간 {worst}에서는 <b>{mk['s0'][worst]:.1f}% → {mk['s1'][worst]:.1f}%</b>로 떨어져, "
              f"{len(cats)}개 유형 중 전체 점유율을 가장 크게 끌어내렸습니다.")
    else:
        headline = "이번 주 우선 점검 대상은 없습니다."
        s2 = "유형별로 보면 KODEX 점유율이 떨어진 시장이 없어, 이번 주 확인 요청은 없습니다."
    ttl.markdown(f"<div class='rh'>{headline}</div>", unsafe_allow_html=True)
    box.markdown(f"""<div class="rh mob">{headline}</div><div class="rb">{s1}<br>{s2}</div>""", unsafe_allow_html=True)

    st.markdown('<div class="sec">1단계 · 국내 상장 ETF 전체에서 어디가 밀렸나 <span class="secsub">KRX 상장 전 종목 · 주말(그 주 마지막 거래일) 순자산 기준</span></div>', unsafe_allow_html=True)


    with st.container(border=True, key="card30"):
        head("유형별 KODEX 점유율 변화 기여와 4주 추정 순유입액", f"{old_dd:%Y.%m.%d} → {sel_dd:%Y.%m.%d} · 기여 %p · 추정 순유입액 억 원",
             tip=[("계산", "· 기여(%p) = 두 시점 평균 유형 비중 × 유형 안 KODEX 점유율 변화<br>· 추정 순유입액 = 상장좌수 변화 × NAV"),
                  ("검산", f"유형 안 효과 합 {wsum:+.3f}%p + 시장 구성 효과 {msum:+.3f}%p = 전체 변화 {dS:+.3f}%p"),
                  ("읽는 법", "기여는 유형 안에서 KODEX 점유율이 바뀐 몫만 따로 본 값입니다. 주식형처럼 가격이 크게 움직이는 유형은 "
                              "상품 간 가격 차이도 점유율에 섞이므로 추정 순유입액을 함께 봅니다."),
                  ("분류", "단기자금형은 파킹형(머니마켓·CD금리·KOFR)과 단기채로 나눴습니다.")])
        c1, c2 = st.columns([0.85, 1.6])
        with c1:
            fig = go.Figure(go.Bar(x=mk["within"][order], y=list(order), orientation="h",
                                   marker_color=["#2f6fd6" if v < 0 else "#e0464a" for v in mk["within"][order]],
                                   text=[f"{v:+.2f}" for v in mk["within"][order]], textposition="outside", hovertemplate="%{y}: %{x:+.3f}%p<extra></extra>"))
            fig.update_yaxes(autorange="reversed")
            xr = max(mk["within"].abs().max(), 0.01) * 1.45
            fig.update_xaxes(title="전체 점유율 변화 기여 (%p)", range=[-xr, xr])
            fig.update_traces(cliponaxis=False)
            fig = style(fig, 380)
            fig.update_layout(hovermode="closest", showlegend=False, margin=dict(l=8, r=30, t=10, b=8))
            st.plotly_chart(fig, width=W)
        with c2:
            comp = mf.drop(columns="삼성자산운용").sum(axis=1)
            tb = pd.DataFrame({"유형": order,
                               "시장(조)": [round(mk["t1"][c] / 1e12, 1) for c in order],
                               "유형 안 KODEX 점유율": [f"{mk['s0'][c]:.1f}% → {mk['s1'][c]:.1f}%" for c in order],
                               "기여(%p)": [f"{mk['within'][c]:+.2f}" for c in order],
                               "KODEX 추정 순유입액(억)": [f"{mf.loc[c, '삼성자산운용'] / 1e8:+,.0f}" if c in mf.index else "0" for c in order],
                               "경쟁사 추정 순유입액(억)": [f"{comp[c] / 1e8:+,.0f}" if c in comp.index else "0" for c in order]})
            st.dataframe(tb, hide_index=True, width=W, height=388)

    st.markdown('<div class="sec">2단계 · 선택한 유형의 운용사·상품 <span class="secsub">기본값은 우선 점검 대상 · 다른 유형도 고를 수 있음</span></div>', unsafe_allow_html=True)
    with st.container(border=True, key="card31"):
        # 살펴볼 유형: 이 카드 맨 위. 고르면 이 카드의 운용사·상품 표가 바뀜.
        # 기준 주를 바꾸면 그 주의 하락 기여 1위로, ②에 다녀오면 보던 유형 그대로
        prev_w, prev_c = st.session_state.get("cat_sel", (None, None))
        c_idx = cats.index(prev_c) if prev_w == sel and prev_c in cats else 0
        cc1, cc2 = st.columns([1, 1.6])
        with cc1:
            pick_c = st.selectbox("살펴볼 유형 (기본값: 우선 점검 대상)", cats, index=c_idx, key=f"cat1_{sel:%Y%m%d}")
        with cc2:
            st.markdown(f"<div class='note' style='margin-top:30px'>{len(cats)}개 유형 중 어느 것이든 고를 수 있습니다. 고르면 바로 아래 판단과 운용사·상품 표가 그 유형으로 바뀝니다.</div>", unsafe_allow_html=True)
        st.session_state.cat_sel = (sel, pick_c)
        g_now = mkt_w[(mkt_w["week"] == sel) & (mkt_w["cat"] == pick_c)].set_index("mgr")["net_asset"].reindex(MGRS).fillna(0)
        g_old = mkt_w[(mkt_w["week"] == sel_old) & (mkt_w["cat"] == pick_c)].set_index("mgr")["net_asset"].reindex(MGRS).fillna(0)
        fl_c = mf.loc[pick_c] if pick_c in mf.index else pd.Series(0.0, index=MGRS)
        head(f"{pick_c} 운용사·상품별 4주 변화", f"순자산 점유율 {old_dd:%Y.%m.%d} → {sel_dd:%Y.%m.%d} · 추정 순유입액 {WEEKS[sel_i - 3]:%m/%d}~{sel_dd:%m/%d} 4주 합계")
        prod = (ew_all[(ew_all["week"] > sel_old) & (ew_all["week"] <= sel)].groupby("isu_cd")["flow_m"].sum().rename("flow")
                .to_frame().join(ew_all[ew_all["week"] == sel].set_index("isu_cd")["na_m"].rename("na"), how="outer").fillna(0)
                .join(dim_all.set_index("isu_cd"), how="left"))
        prod = prod[prod["cat"] == pick_c]
        kxp = prod[prod["mgr"] == "삼성자산운용"].sort_values("flow")
        cpp = prod[prod["mgr"] != "삼성자산운용"].sort_values("flow", ascending=False)
        kf = fl_c["삼성자산운용"] / 1e8
        dsh = (g_now["삼성자산운용"] / g_now.sum() - g_old["삼성자산운용"] / g_old.sum()) * 100 if g_old.sum() > 0 and g_now.sum() > 0 else 0
        k_n0, k_n1 = g_old["삼성자산운용"], g_now["삼성자산운용"]
        c_n0, c_n1 = g_old.sum() - k_n0, g_now.sum() - k_n1
        k_s0 = k_n0 / g_old.sum() * 100 if g_old.sum() > 0 else 0
        k_s1 = k_n1 / g_now.sum() * 100 if g_now.sum() > 0 else 0
        nd = 2 if f"{k_s0:.1f}" == f"{k_s1:.1f}" else 1  # 반올림해 같은 숫자가 되면 소수 둘째 자리까지 (차이 %p는 쓰지 않음: 화면 숫자끼리 뺀 값과 어긋날 수 있어서)
        msg = f"{pick_c}에서 KODEX 점유율은 최근 4주간 <b>{k_s0:.{nd}f}% → {k_s1:.{nd}f}%</b>로 "
        if dsh > -0.05:  # 상승·보합: 이 유형에서 가장 많이 들어온 KODEX 상품으로 마무리
            kin = kxp[kxp["flow"] > 0].sort_values("flow", ascending=False)
            msg += ("<b>거의 그대로였습니다</b>." if dsh < 0.05 else "<b>올랐습니다</b>.")
            msg += (f" 같은 기간 KODEX 상품 중 추정 순유입액이 가장 컸던 상품은 <b>{kin.iloc[0]['isu_nm']}({kin.iloc[0]['flow'] / 100:+,.0f}억)</b>입니다." if not kin.empty
                    else " 같은 기간 추정 순유입액이 플러스인 KODEX 상품은 없습니다.")
        else:
            msg += "<b>떨어졌습니다</b>. "
            k0_sub = None
            if kf < 0 and not kxp.empty:
                k0 = kxp.iloc[0]
                if pick_c == "파킹형":  # 파킹형은 순유출 최대 상품과 거래일 점검 대상을 구분
                    k0_sub = summ.set_index("isu_cd")["sub_category"].get(k0.name)
                    msg += f"KODEX 상품에서 4주간 {abs(kf):,.0f}억이 빠졌고, 가장 많이 빠진 상품은 <b>{k0['isu_nm']}({k0['flow'] / 100:+,.0f}억)</b>입니다."
                else:
                    msg += f"<b>KODEX 상품에서 돈이 빠짐</b>(4주 추정 순유입액 {kf:+,.0f}억) → 살펴볼 상품: 가장 많이 빠진 <b>{k0['isu_nm']} {k0['flow'] / 100:+,.0f}억</b>"
            else:
                c0 = cpp.iloc[0] if not cpp.empty and cpp["flow"].iloc[0] > 0 else None
                lead = (f" → 살펴볼 상품: 경쟁 상품 중 가장 많이 들어온 <b>{c0['isu_nm']} {c0['flow'] / 100:+,.0f}억</b>" if c0 is not None else "")
                msg += inflow_drop_msg(pick_c, kf, k_n0, k_n1, c_n0, c_n1, lead)
            if pick_c == "파킹형":
                pc = parking_sub(sel)[-1]
                if pc.min() >= 0:
                    msg += " 세부 유형(머니마켓·CD금리·KOFR) 안에서는 KODEX 점유율이 떨어진 곳이 없어, 아래 거래일 점검에서 특정 세부 유형을 고르지 않습니다."
                elif k0_sub is not None and k0_sub != pc.index[0]:
                    msg += f" 다만 점유율을 가장 크게 끌어내린 세부 유형은 <b>{pc.index[0]}형</b>이라, 거래일은 아래에서 {pc.index[0]}형 기준으로 봅니다."
                else:
                    msg += f" 점유율을 가장 크게 끌어내린 세부 유형은 <b>{pc.index[0]}형</b>이고, 아래에서 거래일까지 확인합니다."
        insight(msg)
        c1, c2, c3 = st.columns([1.15, 1.25, 1.25])
        with c1:
            st.markdown("**운용사별**")
            st.dataframe(pd.DataFrame({"운용사": [LABEL[g] for g in MGRS],
                                       "점유율": [f"{g_old[g] / g_old.sum() * 100:.1f}% → {g_now[g] / g_now.sum() * 100:.1f}%" if g_old.sum() > 0 else "-" for g in MGRS],
                                       "추정 순유입액(억)": [f"{fl_c[g] / 1e8:+,.0f}" for g in MGRS]}), hide_index=True, width=W)
        with c2:
            st.markdown("**KODEX 상품** (추정 순유입액이 작은 순, 억 원)")
            st.dataframe(pd.DataFrame({"상품": kxp["isu_nm"].head(6).values, "4주 추정 순유입액": [f"{v / 100:+,.0f}" for v in kxp["flow"].head(6)]}), hide_index=True, width=W)
        with c3:
            st.markdown("**경쟁사 상품** (추정 순유입액이 큰 순, 억 원)")
            st.dataframe(pd.DataFrame({"상품": cpp["isu_nm"].head(6).values, "4주 추정 순유입액": [f"{v / 100:+,.0f}" for v in cpp["flow"].head(6)]}), hide_index=True, width=W)
        note("상품은 4주 추정 순유입액(상장좌수 변화 × NAV, 설정·환매가 상계된 순액)으로 정렬. 주식형은 상품 간 가격 변화로도 점유율이 달라질 수 있음. 같은 고객의 이동인지, 누가 설정·환매했는지는 공개 데이터로 알 수 없음")
        if pick_c == "해외주식":
            st.button("해외주식 사례 보기 · S&P500과 나스닥100 비교 →", on_click=go_nav, args=(NAV[1], True), type="primary")

    if pick_c == "파킹형":
        sec_parking(sel, sel_dd, old_dd)
        st.markdown('<div class="sec">파킹형 근거 자료 <span class="secsub">펼쳐서 보기 · 추이 외에는 기준 주와 무관한 고정 기간 자료</span></div>', unsafe_allow_html=True)
        with st.expander(f"점유율·자금 흐름 추이 · 2022.06~{sel_dd:%Y.%m.%d} 월별 점유율 · 최근 8주 주간 추정 순유입액"):
            sec_trend(sel, sel_dd)
        with st.expander("11월 25~26일은 왜 확인 대상이었나 · 보고서 사례 (2026.10.30 → 11.30 고정)"):
            sec_case11()
        with st.expander("금리 배경 · 2022.01~2026.11 월간 · 저금리 유지기 파킹형 KODEX 점유율 −5.0%p"):
            sec_rates()
        with st.expander("개인 순매수와 상품 순유입 · 상장일~2026.11.30 누적 · KODEX 몫: 개인 순매수 64% · 상품 순유입 54%"):
            sec_retail()
        with st.expander("검색과 설명 방식 실험 · 네이버 데이터랩 2024~2026.11 · 제안 ② 실험 설계"):
            sec_search()

# ── ② 유형별 경쟁 현황 (2026.11.30 고정) ──
if page == NAV[1]:
    st.button("← 국내 ETF 주간 점검으로 돌아가기 (선택한 주 유지)", on_click=go_nav, args=(NAV[0],))
    def _overview():
        order = cat_tot.sort_values("net_asset").index.tolist()
        PARK = "파킹형(머니마켓·CD·KOFR)"
        top_na = cat_tot["net_asset"].idxmax()
        insight(f"국내 상장 ETF 순자산 {cat_tot['net_asset'].sum() / 1e12:.0f}조 중 KODEX {sam_c['net_asset'].sum() / cat_tot['net_asset'].sum() * 100:.0f}%. "
                f"해외주식은 순자산 {cat_tot.loc[OV, 'net_asset'] / 1e12:.1f}조로 {cat_tot.loc[OV, 'na_rank']}위(1위 {top_na} {cat_tot.loc[top_na, 'net_asset'] / 1e12:.1f}조), 유형 안 KODEX 점유율 {cat_tot.loc[OV, 'sam_na']:.1f}%. "
                f"2026 재인상기(2026.07.16~11.30) 추정 순유입액은 {cat_tot.loc[OV, 'flow_rehike'] / 1e12:.1f}조로 {cat_tot.loc[OV, 'fl_rank']}위. 순자산 순위와 추정 순유입액 순위는 다른 지표입니다")
        c1, c2 = st.columns([1.15, 1])
        with c1, st.container(border=True, key="card16"):
            head("유형별 순자산과 운용사 구성", f"{meta['asof']} 기준 · 조 원 · 막대 끝 숫자는 유형 안 KODEX 점유율")
            fig = go.Figure()
            for m in MGRS:
                v = mkc[mkc["mgr"] == m].set_index("cat").reindex(order)["net_asset"].fillna(0) / 1e12
                fig.add_bar(y=order, x=v, orientation="h", name=LABEL[m], marker_color=COLOR[m],
                            marker_line=dict(color="#fff", width=1), hovertemplate="%{y}: %{x:.1f}조")
            fig.add_scatter(y=order, x=cat_tot.loc[order, "net_asset"] / 1e12, mode="text", showlegend=False, hoverinfo="skip",
                            text=[f"  {s:.0f}%" for s in cat_tot.loc[order, "sam_na"]], textposition="middle right",
                            textfont=dict(size=12, color="#14213a"))
            fig.update_layout(barmode="stack", hovermode="closest", legend_traceorder="normal")
            fig.update_xaxes(range=[0, cat_tot["net_asset"].max() / 1e12 * 1.15], showgrid=True, gridcolor="#edf0f5")
            st.plotly_chart(style(fig, 470), width=W)
        with c2, st.container(border=True, key="card17"):
            head("유형별 추정 순유입액 · 2026 재인상기", "2026.07.16~11.30 · 조 원 · 숫자는 그중 KODEX 몫")
            f = cat_tot.loc[order, "flow_rehike"] / 1e12
            lab = [f"  {s:.0f}%" if v >= 1 else "" for s, v in zip(cat_tot.loc[order, "sam_fl"], f)]
            fig = go.Figure(go.Bar(y=order, x=f, orientation="h", text=lab, textposition="outside", cliponaxis=False,
                                   marker_color=["#163e6e" if c == PARK else ("#b6bfcc" if v >= 0 else "#2f6fd6") for c, v in zip(order, f)],
                                   hovertemplate="%{y}: %{x:.2f}조"))
            fig.update_layout(showlegend=False, hovermode="closest")
            fig.update_xaxes(range=[min(f.min() * 1.3, -0.5), f.max() * 1.25], showgrid=True, gridcolor="#edf0f5", zeroline=True)
            st.plotly_chart(style(fig, 470), width=W)
            note("KODEX 몫은 추정 순유입액 1조 이상 유형만 표시 (작거나 음수면 비율이 왜곡됨)")
        with st.container(border=True, key="card18"):
            head("유형별 요약", "순자산·점유율은 2026.11.30 기준, 추정 순유입액은 2026.07.16~11.30 합계")
            tb = pd.DataFrame({"유형": cat_tot.index, "종목 수": cat_tot["n"].astype(int),
                               "순자산(조)": (cat_tot["net_asset"] / 1e12).round(1), "순자산 순위": cat_tot["na_rank"],
                               "유형 안 KODEX 점유율(%)": cat_tot["sam_na"].round(1),
                               "추정 순유입액(조)": (cat_tot["flow_rehike"] / 1e12).round(2), "추정 순유입액 순위": cat_tot["fl_rank"]}).sort_values("순자산(조)", ascending=False)
            st.dataframe(tb, hide_index=True, width=W, height=(len(tb) + 1) * 35 + 3)
            note("유형은 종목명·기초지수 규칙으로 나눈 참고용 분류(sql/20_classify.sql). 파킹형만 종목 단위로 검수했고, 나머지 유형은 일부 오분류가 있을 수 있음. "
                 "단기자금은 파킹형(머니마켓·CD·KOFR)과 단기채로 나눠 표시")

    def _case():
        # ── 해외주식 사례 ──
        st.markdown('<div class="sec">해외주식 사례 <span class="secsub">미국 대표지수 ETF 비교 · 2025.12~2026.11</span></div>', unsafe_allow_html=True)
        with st.container(border=True, key="card20"):
            head("미국 대표지수 ETF 비교 · 2025.12~2026.11", "같은 지수의 KODEX·TIGER 대표 상품 · 최근 12개월 개인 장내 순매수액 (조 원)")
            rt = appx["retail"].set_index("isu_cd")
            pairs = [("S&P500", "379800", "360750"), ("나스닥100", "379810", "133690")]
            st.dataframe(pd.DataFrame({
                "지수": [p[0] for p in pairs],
                "KODEX 상품": [rt.loc[k, "isu_nm"] for _, k, _ in pairs],
                "KODEX 개인 순매수액(조)": [f"{rt.loc[k, 'ind_1y'] / 1e12:.2f}" for _, k, _ in pairs],
                "TIGER 상품": [rt.loc[t, "isu_nm"] for _, _, t in pairs],
                "TIGER 개인 순매수액(조)": [f"{rt.loc[t, 'ind_1y'] / 1e12:.2f}" for _, _, t in pairs],
                "두 상품 개인 순매수액 중 KODEX 비중": [f"{rt.loc[k, 'ind_1y'] / (rt.loc[k, 'ind_1y'] + rt.loc[t, 'ind_1y']) * 100:.0f}%" for _, k, t in pairs],
            }), hide_index=True, width=W)
            insight("S&P500에서는 TIGER, 나스닥100에서는 KODEX의 개인 순매수액이 더 컸다. 해외주식 전체에 같은 대응을 제안하기 전에 S&P500 상품 간 격차부터 조사한다")
            note("개인 순매수액은 장내 매매 기준이라 상품 순유입(설정·환매)과 다른 값. 두 상품의 총보수·상장 시점·판매사 연금 계좌 편입 여부는 이 비교에 넣지 않았고, 다음 조사 항목으로 둠")
        with st.container(border=True, key="card23"):
            head("해외주식 운용사별 순자산 점유율", "월말 기준 · 2020.01~2026.11")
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
            note(f"삼성은 {low:%Y.%m} {trs.loc[low, '삼성자산운용']:.0f}%에서 {trs.index[-1]:%Y.%m} {trs['삼성자산운용'].iloc[-1]:.0f}%, "
                 f"미래에셋은 같은 기간 {trs.loc[low, '미래에셋자산운용']:.0f}% → {trs['미래에셋자산운용'].iloc[-1]:.0f}%")

    if st.session_state.pop("case_first", False):
        _case()
        st.markdown('<div class="sec">유형별 현황</div>', unsafe_allow_html=True)
        _overview()
    else:
        _overview()
        _case()
    note("운영안(입사 후): 분기마다 이 화면을 새 기준일로 갱신해 순자산·추정 순유입액 순위와 유형 안 KODEX 점유율이 크게 바뀐 유형을 점검합니다. 현재 화면은 2026.11.30 고정 자료입니다")

# ── ③ 데이터·SQL·검증 ──
if page == NAV[2]:
    c1, c2 = st.columns(2)
    with c1, st.container(border=True, key="card12"):
        head("데이터")
        st.markdown(f"""
| 데이터 | 출처 | 규모 |
|---|---|---|
| ETF 일별 시세·NAV·상장좌수·순자산 (전 종목, 2025.06~ 누적 {len(dim_all):,}종목) | KRX OPEN API | {meta['daily_rows']:,}행 |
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
    with st.container(border=True, key="card26"):
        head("주간 갱신과 검증")
        st.markdown("""
- **주간 갱신** `python src/update_weekly.py` 한 번으로 KRX·한국은행·네이버 수집 → DB 적재 → 유형 분류 → 마트 갱신 → 이 앱의 집계 CSV 생성. 데이터 종류마다 DB의 마지막 날짜 다음 날부터 받아 중간에 실패해도 누락 없이 이어 받음
- **숫자 검증** `python src/verify_report_numbers.py`가 보고서·앱·README의 핵심 숫자를 DB에서 다시 계산해 문서에 그대로 있는지, 옛 결론 문구가 남아 있지 않은지 확인
- **전체 점검 검증** 전 종목 유형 매핑 중복 없음, 주말 전체 순자산이 DB 합계와 일치, 파킹형 순자산이 파킹형 점검 화면과 일치, 점유율 분해 등식이 모든 주차에서 성립
""")
    with st.container(border=True, key="card14"):
        head("방법과 한계")
        st.markdown(f"""
- **추정 순유입액(억 원) = 상장좌수 변화 × NAV.** 순자산 증가에서 가격 효과를 분리하고, 상장일 좌수(시드·LP 초기 설정분)는 제외. 하루 단위로 설정·환매가 상계된 순액. 날짜는 KRX 상장좌수 반영일 기준. 파킹형은 순자산이 상장좌수보다 하루 먼저 움직임(2025.06~ 상장좌수 변화일 4,266건 중 4,250건(99.6%)에서 그날 순자산 = 다음 날 상장좌수 × NAV, 오차 0.3% 이내) → 하루 단위 날짜는 전 거래일 순자산 변화와 함께 보고, 월·4주 같은 기간 경계에서는 반영일 차이로 추정 합계가 달라질 수 있음
- **점유율 변화 분해(%p).** 전체 KODEX 점유율 변화 = Σ 유형 안 효과(두 시점 평균 유형 비중 × 유형 안 KODEX 점유율 변화) + Σ 시장 구성 효과(유형 비중 변화 × 두 시점 평균 유형 안 KODEX 점유율). 중간점 분해라 반올림 전 합이 전체 변화와 정확히 같음({len(WEEKS) - 4}개 주차 모두 검산)
- **기여(%p)와 추정 순유입액(억 원)은 다른 값.** 기여는 점유율이 얼마나 움직였는지, 추정 순유입액은 돈이 얼마나 들어오고 나갔는지를 잼. 주식형처럼 가격이 크게 움직이는 유형은 상품 간 가격 차이도 점유율에 섞임
- **주(週)** 월요일 시작, 주말 = 그 주 마지막 거래일. 4주 비교 = 4주 전 주말 → 기준 주 주말, 추정 순유입액은 그 사이 4주 합. 가장 최근 주는 진행 중인 주라 그날까지의 값
- **자동 해석 규칙** 유형 안 KODEX 점유율이 떨어졌을 때 KODEX 추정 순유입액이 음수면 'KODEX 상품에서 돈이 빠짐', 0 이상이면 순자산 증감으로 나눠 '경쟁사가 더 빨리 큼'(둘 다 늘었는데 경쟁사가 더 빨리), 'KODEX·경쟁사 순자산이 모두 줄었고 KODEX 감소율이 더 큼', 'KODEX 순자산은 줄고 경쟁사는 늘었음'으로 표시
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류, 브랜드 변경(KBSTAR→RISE 등)은 운용사 매핑 테이블로 처리
- KRX API가 휴장일에도 반환하는 행(107일, 82,768행)을 찾아 제거하고 거래일 수를 교차검증
- **한계** 투자자별 데이터는 장내 매매 기준이라 설정·환매의 실제 주체(어느 법인인지)는 알 수 없음. 개인 순매수와 순유입은 서로 다른 거래를 재므로 둘의 차이로 환매 주체를 추정하지 않음. 상관분석은 인과가 아닌 경향. 검색 지수는 조회 내 상대값
""")
    with st.container(border=True, key="card15"):
        head("입사 후 측정 설계", "공개 데이터로는 고객 단위 행동·캠페인 성과를 볼 수 없어, 내부 데이터를 붙여 검증·측정할 계획")
        st.markdown("""
| 제안 | 결합할 내부 데이터 | 측정 지표 |
|---|---|---|
| ① KODEX 점유율 하락 주간 점검 | 판매사별 설정·환매 이력 (설정 주체·채널) | 알림 건의 실제 원인, 영업팀 경위 확인 비율, 환매 법인의 재설정 여부 |
| ② 검색자 대상 설명 방식 실험 | 검색광고 유입 → 두 안 중 하나에 무작위 배정 → 판매사 이동 버튼 → 매수 | 배정된 고유 방문자 중 판매사 이동 버튼을 누른 비율, 클릭당 비용, 매수 전환율 |
| 공통 | 파킹형으로 처음 들어온 고객의 이후 거래 | 다른 KODEX 상품 교차 매수율 (입문 상품 효과) |
""")
        note("위 표는 분석 결과가 아니라 제안입니다. 이 앱의 숫자는 모두 공개 데이터로 계산한 결과입니다")

st.markdown(f'<div class="foot">공개 데이터(KRX · 한국은행 ECOS · 네이버 데이터랩)를 가공한 개인 분석 프로젝트입니다 · '
            f'<a href="{GITHUB_URL}" target="_blank">GitHub</a></div>', unsafe_allow_html=True)
