"""파킹형 ETF 자금 흐름 모니터 (Streamlit)

보고서 제안 '기관·법인 자금 점유율 주간 모니터링'을 화면으로 구현한 것.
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
    regimes = pd.read_csv(DATA / "regimes.csv", dtype={"s": str, "e": str})
    search = pd.read_csv(DATA / "search_weekly.csv", parse_dates=["dt"])
    market = pd.read_csv(DATA / "market_category.csv")
    appx = {"theme": pd.read_csv(DATA / "appx_theme.csv"),
            "retail": pd.read_csv(DATA / "appx_retail.csv", dtype={"isu_cd": str}),
            "cycle": pd.read_csv(DATA / "appx_cycle.csv", parse_dates=["month"]),
            "mind": pd.read_csv(DATA / "appx_monthly_ind.csv", parse_dates=["month"]),
            "trend": pd.read_csv(DATA / "appx_share_trend.csv", parse_dates=["month"])}
    return monthly, weekly, rates, summ, em, meta, regimes, search, market, appx


monthly, weekly, rates, summ, em, meta, regimes, search, market, appx = load()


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
             "운용사별 순자산 점유율 추이와 최근 4주 변화를 매주 확인하는 화면입니다. 보고서 제안 ④ '주간 모니터링'을 구현했고, KB 점유율이 4주간 +0.5%p 넘게 오르면 경보를 띄웁니다.",
             [f"KODEX {sam_now:.1f}% · 4주 {sam_4w:+.1f}%p", f"KB 4주 {kb_4w:+.1f}%p", "유형별(머니마켓·CD금리·KOFR) 필터"]),
    NAV[2]: ("파킹형 자금은 언제 들어오고, 언제 빠지나?",
             "월간 순유입을 기준금리·CD금리·주식시장과 겹쳐 보고, 금리 국면별로 어느 운용사가 자금을 가져갔는지 비교합니다.",
             ["재인상기 순유입 6.9조 중 KODEX 55%", "정체기 순유입의 70%는 KB", "주식 급락 다음 달 유입"]),
    NAV[3]: ("누구의 돈이고, 고객은 무엇을 찾나?",
             "개인 장내 순매수와 개인 외 자금(기관·법인)을 나눠 운용사별 몫을 보고, 네이버 검색으로 고객 관심을 확인합니다. 종목별 상세도 이 화면에서 봅니다.",
             ["KODEX 몫: 개인 64% vs 개인 외 52%", "상품명 검색 92% KODEX", '"파킹통장" 검색 59배']),
    NAV[4]: ("이 숫자들은 어떻게 만들었나?",
             "데이터 출처와 규모, 순유입 계산 방법, SQL 최적화 과정, 분석의 한계를 정리했습니다.",
             [f"ETF 일별 {meta['daily_rows'] / 1e4:.0f}만 행", "순유입 = 상장좌수 변화 × NAV", "쿼리 6,076ms → 6.6ms"]),
    NAV[5]: ("파킹형 밖의 시장, 삼성은 어디서 약한가?",
             "전체 ETF를 유형별로 비교하고, 돈이 가장 많이 들어오지만 삼성이 약한 해외주식을 테마·투자자·시기별로 나눠 가설과 마케팅 포인트를 세우고, 커버드콜·퇴직연금 채권혼합·금 현물에서도 포인트를 찾았습니다.",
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
  <p>금리 재인상기, 파킹형 ETF로 돌아오는 자금을 누가 가져가고 있는가 · 머니마켓 · CD금리 · KOFR형 ETF</p>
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
      <div class="kpi"><div class="l">파킹형 ETF 순자산</div><div class="v">{total_na:.1f}조</div><span class="d flat">머니마켓·CD금리·KOFR</span></div>
      <div class="kpi"><div class="l">삼성(KODEX) 점유율</div><div class="v">{sam_now:.1f}%</div><span class="d {tone}">{sam_4w:+.1f}%p · 최근 4주</span></div>
      <div class="kpi"><div class="l">개인 외(기관·법인) 자금 비중</div><div class="v">{(1 - ind_all / flow_all) * 100:.0f}%</div><span class="d flat">개인 장내 순매수 {ind_all / flow_all * 100:.1f}%</span></div>
      <div class="kpi"><div class="l">기준금리</div><div class="v">{meta['base_rate']:.2f}%</div><span class="d flat">CD 91일 {meta['cd91']:.2f}% · KOFR {meta['kofr']:.2f}%</span></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">핵심 발견</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid3">
      <div class="fcard"><span class="no">1</span><h4>재인상기 수요는 잘 가져가지만, 정체기에 밀렸다</h4>
        <div class="big">55%</div><p>2026 재인상기 순유입 6.9조 중 KODEX 몫 (시작 점유율 52%). 반면 금리 정체기(2025.07~2026.07)에는 KODEX 순유출, KB가 순유입의 70%를 가져가며 점유율 10% → 13%</p></div>
      <div class="fcard"><span class="no">2</span><h4>자금의 87%는 개인이 아닌 기관·법인 자금</h4>
        <div class="big">64% vs 52%</div><p>KODEX는 개인 장내 순매수의 64%를 가져가지만, 개인 외 자금(주로 장외 설정)에서는 52%. 개인 시장에서 특히 강함</p></div>
      <div class="fcard"><span class="no">3</span><h4>고객 관심도 KODEX, 그러나 상품군 인지도는 낮다</h4>
        <div class="big">92% · 59배</div><p>파킹형 상품명 검색의 92%가 KODEX(개인 매수 몫 95%와 일치). 반면 "파킹통장" 검색은 "파킹형 ETF"의 59배로 격차가 정체</p></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">마케팅 제안</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid2">
      <div class="fcard"><h4>① 기관·법인 자금 대응</h4><p>정체기 대비 법인 관계 강화, 유동성 소구(KODEX CD금리 일평균 거래대금 4,563억), 자사 저보수 대안(KODEX CD금리 0.02%) 안내. KOFR 보수 인하는 손익분기(순자산 +67% 필요) 때문에 신중</p><span class="tag">KPI · 개인 외 자금 점유율</span></div>
      <div class="fcard"><h4>② 분기말 이후 재예치 캠페인</h4><p>분기말 월말 3일 일평균 −195억 유출 → 다음 달 재유입 패턴. 분기 첫 주 판매사·법인 채널로 재예치 안내</p><span class="tag">KPI · 분기말 유출 대비 회수율</span></div>
      <div class="fcard"><h4>③ "파킹통장" 수요 공략 개인 콘텐츠</h4><p>"파킹통장 대신 파킹형 ETF: 6개월 예금 수준 금리(3.25%)를 매일 입출금으로" 비교 콘텐츠·검색광고. 스프레드 확대기·주식 급락 직후 집행</p><span class="tag">KPI · 파킹통장 대비 파킹형 ETF 검색 비율</span></div>
      <div class="fcard"><h4>④ 주간 모니터링</h4><p>유형별 점유율을 매주 추적하고, KB 점유율이 4주간 +0.5%p 넘게 오르면 경보. 위 메뉴 「② 점유율 모니터링」에 구현</p><span class="tag">이 앱</span></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec">더 자세히 보기</div>', unsafe_allow_html=True)
    GUIDE = [(NAV[1], "운용사별 점유율 추이와 최근 4주 변화, KB 점유율 경보"),
             (NAV[2], "금리·주식시장과 자금 흐름, 금리 국면별로 누가 가져갔나"),
             (NAV[3], "개인 vs 기관·법인 자금, 네이버 검색으로 본 고객 관심, 종목별 상세"),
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
        if kb > 0.5:
            st.error(f"**경보** KB(RISE) 점유율 4주간 {kb:+.1f}%p 상승. 기관·법인 자금 동향 확인 필요")
        else:
            st.success(f"KB(RISE) 4주 변화 {kb:+.1f}%p · 경보 기준(+0.5%p) 미만")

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
        insight("금리가 오르거나 높게 유지될 때 유입되고, 인하·정체기에는 정체·유출. 주식이 급락한 다음 달에 유입되는 대기자금 성격")
        f = pick(monthly, sub).groupby("month")["net_flow"].sum() / 1e12
        r = rates.pivot(index="month", columns="series", values="value")
        k = (r["k200"].pct_change() * 100).reindex(f.index)
        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.45, 0.3, 0.25],
                            subplot_titles=("월간 순유입 (조 원)", "금리 (%)", "코스피200 월 수익률 (%)"))
        fig.add_bar(x=f.index, y=f, marker_color=["#257de0" if v >= 0 else "#ec4647" for v in f], name="순유입", showlegend=False,
                    hovertemplate="%{y:.2f}조", row=1, col=1)
        palette = ["#14213a", "#257de0", "#f47230", "#00b894", "#6a4ce2", "#9c9c9c"]
        for i, s in enumerate(sel):
            fig.add_scatter(x=r.index, y=r[s], name=RATE_NAME[s], line=dict(color=palette[i % 6], width=2),
                            hovertemplate="%{y:.2f}%", row=2, col=1)
        fig.add_bar(x=k.index, y=k, marker_color="#b6bfcc", name="코스피200", hovertemplate="%{y:.1f}%", row=3, col=1)
        st.plotly_chart(style(fig, 640), width=W)

    c1, c2 = st.columns(2)
    with c1, st.container(border=True, key="card5"):
        head("금리 국면별로 누가 가져갔나", "파킹형 전체 · 국면 중 순유입 대비 몫")
        rg = regimes.pivot_table(index=["ord", "name", "s", "e"], columns="mgr", values="net_flow", aggfunc="sum").reindex(columns=MGRS).fillna(0)
        tbl = pd.DataFrame({"국면": [i[1] for i in rg.index], "순유입(조)": (rg.sum(axis=1) / 1e12).round(1).values})
        for g in MGRS:
            tbl[LABEL[g]] = [f"{v / t * 100:.0f}%" if t > 0 else f"{v / 1e12:+.2f}조" for v, t in zip(rg[g].values, rg.sum(axis=1).values)]
        st.dataframe(tbl, width=W, hide_index=True)
        note("KB의 점유율 상승은 저금리 유지기에 집중(KODEX는 같은 기간 순유출), 2026 재인상기에는 KODEX가 시작 점유율(52%) 이상을 확보")
    with c2, st.container(border=True, key="card6"):
        head("무엇이 자금을 움직이나", "월간 유입률과의 상관계수 · 2023.01~")
        na_prev = pick(monthly, sub).groupby("month")["net_asset"].sum().shift(1)
        d = pd.DataFrame({"flow_pct": pick(monthly, sub).groupby("month")["net_flow"].sum() / na_prev * 100}).join(r)
        d["spread"] = d["cd91"] - d["dep_lt6m"]
        d["k200_ret"] = d["k200"].pct_change() * 100
        d = d.loc["2023-01-01":]
        rows = {"기준금리 수준": "base_rate", "CD91 − 정기예금(6개월 미만)": "spread", "코스피200 월 수익률": "k200_ret"}
        corr = pd.DataFrame({name: [d["flow_pct"].corr(d[c].shift(l)) for l in range(4)] for name, c in rows.items()},
                            index=["당월", "1개월 후", "2개월 후", "3개월 후"]).T.round(2)
        st.dataframe(corr, width=W)
        note("약 46개월 표본의 상관이므로 인과가 아닌 경향. 예금 대비 스프레드는 약 3개월 시차로 유입을 선행")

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
        note("개인 외 자금 = 순유입 − 개인 장내 순매수 (개인은 장내에서만 사므로 나머지는 기관·법인 몫, 대부분 장외 설정). 기관(금융투자 제외)·기타법인·외국인이 장내에서 산 몫까지 빼도 비중 84%, KODEX 몫 52%로 결론 동일 (기관 세부 데이터는 순유입 62%를 차지하는 5종목 기준)")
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
        insight(f'2026년 평균 기준 파킹통장 검색이 파킹형 ETF의 약 {y26["파킹통장"] / y26["파킹형 ETF"]:.0f}배. 2024년 이후 격차가 줄지 않아 "파킹통장 대안" 콘텐츠로 공략할 여지가 큼')
        fig = go.Figure(go.Scatter(x=ratio.index, y=ratio, line=dict(color="#257de0", width=2.6), fill="tozeroy",
                                   fillcolor="rgba(37,125,224,.08)", hovertemplate="%{y:.0f}배"))
        st.plotly_chart(style(fig, 280), width=W)
        note("검색이 개인 순매수를 선행하는 관계는 확인되지 않음(주간 상관 ±0.1 이하) → 인지도 지표로만 사용")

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
| V1 | 대상 종목·기간을 먼저 줄인 뒤 LAG 계산 | 84ms |
| V2 | V1 + 복합 인덱스 | 22ms |
| V3 | 일별 순유입 사전 계산 마트 | **6.6ms** |
""")
    with st.container(border=True, key="card14"):
        head("방법과 한계")
        st.markdown("""
- **순유입 = 상장좌수 변화 × NAV.** 순자산 증가에서 가격 효과를 분리하고, 상장일 좌수(시드·LP 초기 설정분)는 제외
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류, 브랜드 변경(KBSTAR→RISE 등)은 운용사 매핑 테이블로 처리
- KRX API가 휴장일에도 반환하는 행(107일, 82,768행)을 찾아 제거하고 거래일 수를 교차검증
- **한계** 투자자별 데이터는 장내 매매 기준이라 개인 외 자금의 세부 주체(기관·법인·장외 설정 여부)는 추정. 장내 매수분을 빼는 검증은 기관 세부 데이터가 있는 5종목(순유입의 62%) 기준. 상관분석은 인과가 아닌 경향. 검색 지수는 조회 내 상대값
""")
    with st.container(border=True, key="card15"):
        head("입사 후 측정 설계", "공개 데이터로는 고객 단위 행동·캠페인 성과를 볼 수 없어, 내부 데이터를 붙여 검증·측정할 계획")
        st.markdown("""
| 제안 | 결합할 내부 데이터 | 측정 지표 |
|---|---|---|
| ① 기관·법인 자금 대응 | 판매사·법인 설정 내역 (설정 주체·채널) | 유형별 법인 설정액 점유율, 금리 정체기 이탈률 |
| ② 분기말 재예치 캠페인 | 법인 고객별 환매·재설정 이력 | 분기말 환매 법인의 다음 달 재예치율 |
| ③ 개인 콘텐츠 | 검색광고·콘텐츠 유입 → KODEX 상품 페이지 방문 → 증권사 이동 클릭 → 매수 | 단계별 전환율, "파킹통장" 대비 "파킹형 ETF" 검색 비율 |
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

    c1, c2 = st.columns(2)
    with c1, st.container(border=True, key="card21"):
        head("파킹형과 해외주식의 자금 순환", "월간 순유입률(전월말 순자산 대비 %) · 2023.01~ · 3개월 이동평균으로 표시")
        cy = appx["cycle"].pivot(index="month", columns="g", values="rate")
        cy = cy[cy.index >= "2023-01-01"]
        fig = go.Figure()
        for g, colr in (("파킹형", COLOR["삼성자산운용"]), ("해외주식", "#f47230")):
            fig.add_scatter(x=cy.index, y=cy[g].rolling(3).mean(), name=g, mode="lines", line=dict(color=colr, width=2.2), hovertemplate="%{y:.1f}%")
        fig.update_yaxes(title="월간 순유입률 (%)")
        st.plotly_chart(style(fig, 320), width=W)
        note(f"두 유입률의 상관 {cy.dropna()['파킹형'].corr(cy.dropna()['해외주식']):.2f} ({len(cy.dropna())}개월): 해외주식이 덜 들어오는 달에 파킹형으로 더 들어오는 경향 (상관은 월간 원값 기준)")
    with c2, st.container(border=True, key="card22"):
        head("12월에 몰리는 해외주식 개인 매수", "해외주식 87종목 · 12월 개인 순매수 ÷ 그해 개인 순매수 합 · 점선 = 12개월 균등 8.3%")
        mi = appx["mind"].copy()
        mi["yr"], mi["mon"] = mi["month"].dt.year, mi["month"].dt.month
        yr_sum = mi[mi["yr"].between(2021, 2025)].groupby("yr")["ind"].sum()
        dec = mi[(mi["mon"] == 12) & mi["yr"].between(2021, 2025)].set_index("yr")["ind"]
        ds = (dec / yr_sum * 100).drop(2023, errors="ignore")
        fig = go.Figure(go.Bar(x=[str(y) for y in ds.index], y=ds, marker_color="#163e6e", text=[f"{v:.0f}%" for v in ds], textposition="outside",
                               hovertemplate="%{y:.1f}%"))
        fig.add_hline(y=100 / 12, line_dash="dot", line_color="#9aa5b8")
        fig.update_layout(showlegend=False, hovermode="closest")
        fig.update_xaxes(type="category")
        fig.update_yaxes(range=[0, max(ds.max() * 1.3, 12)], title="12월 비중 (%)")
        st.plotly_chart(style(fig, 320), width=W)
        note("2023년은 연간 개인 순매수 합이 0에 가까워 비율이 왜곡되어 제외. 연금저축·IRP 세액공제 마감(12월)과 겹침, 계좌 유형은 공개 데이터로 구분 불가")

    st.markdown('<div class="sec">가설과 마케팅 포인트</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid2">
      <div class="fcard"><span class="no">A</span><h4>S&P500의 개인 시장은 "먼저 자리 잡은 1위"로 쏠린다</h4>
        <p><b>근거</b> KODEX 미국S&P500은 TIGER보다 8개월 늦게 상장, 최근 1년 개인 순매수 몫 35%. 월별로도 17개월 내내 29~44%로 고정. 반면 같은 후발인 나스닥100은 59%로 TIGER를 앞섬<br>
        <b>가설</b> 격차는 일시적 유출이 아니라 개인 고객의 습관(검색·연금 계좌 기본 상품)에서 생긴 구조적 차이<br>
        <b>마케팅 포인트</b> 나스닥100에서 통한 방식을 내부 데이터로 찾아 S&P500에 이식. "S&P500 = TIGER" 연상을 깨는 비교 콘텐츠</p>
        <span class="tag">검증 · 판매사별 연금 계좌 기본 상품 등록 현황, 상품명 검색 점유율</span></div>
      <div class="fcard"><span class="no">B</span><h4>출시 순서보다 "해외투자 = 미래에셋" 브랜드 연상</h4>
        <p><b>근거</b> 같은 지수를 여러 운용사가 낸 13개 지수 중 9개(69%)는 먼저 상장한 곳이 지금도 1위. 그러나 미국배당다우존스는 TIGER가 세 번째(첫 상장 20개월 뒤)로 들어가 62%, KODEX는 34개월 뒤 들어가 10%. 같은 커버드콜도 국내 기초는 삼성 54%, 해외 기초는 미래에셋 48%(E 참고). 삼성 해외주식 순자산의 70%가 S&P500·나스닥100 두 종목, 3위는 1.1조, 69종목 중 70%가 1천억 미만<br>
        <b>가설</b> 해외주식 개인 시장에서는 브랜드 연상이 출시 순서를 뒤집을 만큼 강함. 파킹형에서 KODEX가 CD금리형에 3년 늦게 들어가고도 1위가 된 것과 대칭<br>
        <b>마케팅 포인트</b> 개인 순매수에서 이미 TIGER를 앞선 나스닥100(59%)을 KODEX 해외주식의 대표 상품으로 내세워 브랜드 연상을 쌓고, 신규 테마는 출시 초기에 마케팅을 집중. 1천억 미만 롱테일보다 소수 전략 상품에 자원 집중</p>
        <span class="tag">검증 · "TIGER 미국" vs "KODEX 미국" 검색 점유율, 판매사 연금 계좌 기본 상품</span></div>
      <div class="fcard"><span class="no">C</span><h4>파킹형 고객은 해외주식의 대기 자금이다</h4>
        <p><b>근거</b> 파킹형과 해외주식의 월간 유입률은 반대로 움직임(상관 −0.39, 47개월). 해외주식 유입은 전월 미국 주식 수익률을 따라감(상관 +0.29). KODEX는 파킹형 개인 자금의 64%를 확보<br>
        <b>가설</b> 같은 개인 자금이 시장 분위기에 따라 파킹형 ↔ 해외주식을 오감<br>
        <b>마케팅 포인트</b> 파킹형에서 강한 KODEX 개인 고객을 KODEX 해외주식으로 잇는 "대기 자금 → 분할 매수" 콘텐츠·알림. 파킹형 1위가 해외주식 점유율의 디딤돌</p>
        <span class="tag">검증 · 파킹형 보유 고객의 KODEX 해외주식 교차 매수율</span></div>
      <div class="fcard"><span class="no">D</span><h4>12월은 해외주식 개인 매수의 성수기</h4>
        <p><b>근거</b> 2021·2024·2025년 12월 개인 순매수가 연간의 17~19%(12개월 균등이면 8.3%). 하락장이던 2022년은 예외<br>
        <b>가설</b> 연금저축·IRP 세액공제 마감 전 연금 계좌 납입이 몰림<br>
        <b>마케팅 포인트</b> 11월 말~12월 연금 계좌용 KODEX 미국S&P500·나스닥100 적립 캠페인, 연초(1월) 한도 재개 시점에 재알림</p>
        <span class="tag">검증 · 연금 계좌 월별 신규 적립 고객 수</span></div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown('<div class="sec">다른 유형에서 찾은 포인트</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="grid3">
      <div class="fcard"><span class="no">E</span><h4>커버드콜: 국내는 KODEX, 해외는 TIGER</h4>
        <p><b>근거</b> 삼성 커버드콜 점유율 23% → 44%(2024말 → 현재). 국내 기초 커버드콜(13.2조)은 삼성 54%·미래에셋 25%, 해외 기초(13.4조)는 삼성 34%·미래에셋 48%. KODEX 200타겟위클리커버드콜은 RISE보다 9개월 늦게 상장했지만 5.1조 대 0.7조<br>
        <b>가설</b> 같은 상품 유형도 기초자산의 영역(국내·해외)에 따라 브랜드 우위가 갈림. KODEX는 국내 대표 지수 위에서는 후발이어도 이김<br>
        <b>마케팅 포인트</b> 해외 상품도 KODEX의 국내 강점(대표 지수·유동성)과 묶어 출시·소구</p>
        <span class="tag">검증 · 상품별 개인·법인 매수 구성, 판매 채널</span></div>
      <div class="fcard"><span class="no">F</span><h4>퇴직연금 채권혼합형: 6주 늦으면 2.6배 차이</h4>
        <p><b>근거</b> 혼합·자산배분 순자산 2.4조 → 18.9조(7.9배), 2026년 1~2분기에만 9.9조 유입. 같은 테마(삼성전자·SK하이닉스 채권혼합50)를 RISE가 2월 26일, KODEX가 4월 7일 상장 → 3.5조 대 1.3조<br>
        <b>가설</b> 주식 비중 50% 이하로 퇴직연금 안전자산에 담을 수 있는 상품에 연금 자금이 몰리고, 새 테마는 먼저 나온 상품이 연금 계좌의 기본 선택지가 됨<br>
        <b>마케팅 포인트</b> 연금 채널용 신규 테마는 출시 속도 최우선, DC·IRP 안전자산 자리를 겨냥한 연금 캠페인</p>
        <span class="tag">검증 · 퇴직연금 계좌 상품별 편입 순서·잔고</span></div>
      <div class="fcard"><span class="no">G</span><h4>금 현물: KODEX 라인업 공백</h4>
        <p><b>근거</b> 원자재 순자산 2년 새 4.8배, 삼성 점유율 31% → 16%. 성장은 KRX 금현물 상품이 주도(ACE 3.3조·TIGER 1.0조)했고 KODEX는 금현물 상품 없이 골드선물(H) 0.3조<br>
        <b>가설</b> 점유율 하락은 마케팅이 아니라 상품 공백 때문<br>
        <b>의사결정 포인트</b> 금현물 상품 출시 검토. 출시 시 연금 계좌의 금 투자 수요를 겨냥</p>
        <span class="tag">검증 · 금현물 ETF 투자자 구성·계좌 유형</span></div>
    </div>
    """, unsafe_allow_html=True)
    note("A~G는 공개 데이터로 확인한 근거에서 세운 가설이며, 인과를 검증한 결과가 아닙니다. 해외주식 투자자 데이터는 순자산 0.1조 이상 87종목(fact_etf_investor_appx), 본 분석 테이블과 분리. "
         "커버드콜 국내·해외 구분은 종목명 기준(미국·나스닥·S&P·국채 등이 붙으면 해외)")

st.markdown(f'<div class="foot">공개 데이터(KRX · 한국은행 ECOS · 네이버 데이터랩)를 가공한 개인 분석 프로젝트입니다 · '
            f'<a href="{GITHUB_URL}" target="_blank">GitHub</a></div>', unsafe_allow_html=True)
