"""국내 ETF 주간 점검 (Streamlit)

국내 상장 ETF 시장에서 이번 주 KODEX는 어디부터 점검해야 하는가? 매주 최근 4주 변화 기준.
국내 ETF 주간 점검 · 유형별 경쟁 현황 · 데이터·SQL·검증. 데이터 기준일 2026-11-30, src/update_weekly.py 로 갱신.
데이터: KRX·한국은행 ECOS·네이버 데이터랩 공개 데이터를 가공한 집계값 (app/data/*.csv)
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="국내 ETF 주간 점검", page_icon="📊", layout="wide")


# 데이터 파일이 바뀌면 읽기 캐시를 비움. 배포 서버는 새 코드를 받아도 프로세스를 유지할 수 있어,
# 함수 코드가 그대로인 읽기 함수가 옛 CSV를 계속 쓰는 일을 막는다 (파일 이름·크기·수정 시각으로 판단)
@st.cache_resource
def _data_sig_box():
    return {"sig": None}


_sig = tuple((f.name, f.stat().st_size, f.stat().st_mtime_ns) for f in sorted(DATA.iterdir()) if f.is_file())
_box = _data_sig_box()
if _box["sig"] != _sig:
    st.cache_data.clear()
    _box["sig"] = _sig

# 운용사 색은 고정 (순위·필터와 무관하게 같은 회사 = 같은 색)
MGRS = ["삼성자산운용", "미래에셋자산운용", "KB자산운용", "기타"]
LABEL = {"삼성자산운용": "삼성(KODEX)", "미래에셋자산운용": "미래에셋(TIGER)", "KB자산운용": "KB(RISE)", "기타": "기타 운용사"}
COLOR = {"삼성자산운용": "#257de0", "미래에셋자산운용": "#f47230", "KB자산운용": "#00b894", "기타": "#9c9c9c"}
# ② 개별 운용사 색 (같은 회사는 모든 차트에서 같은 색, 회색은 '그 외' 전용). 6색 팔레트 색각 이상 구분 검사 통과. 타임폴리오는 추이 차트 대비용
COLOR2 = {**COLOR, "신한자산운용": "#7b61c9", "한국투자신탁운용": "#e3a600", "타임폴리오자산운용": "#c2408f", "그 외": "#9c9c9c"}
MGR_ORDER = ["삼성자산운용", "미래에셋자산운용", "KB자산운용", "신한자산운용", "한국투자신탁운용", "타임폴리오자산운용"]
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
.usual { font-size: 13.5px; color: #47546a; margin: -4px 0 12px 2px; line-height: 1.6; }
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
/* 날짜 선택·◀▶ 높이를 32px로 낮춰 제목 줄과 본문 사이 간격을 ② 요약 카드와 비슷하게 (Streamlit 1.67 선택 상자는 react-aria 구조) */
.st-key-card32 [data-testid="stSelectbox"] [role="group"] { min-height: 32px !important; height: 32px !important; }
.st-key-card32 [data-testid="stSelectbox"] input { font-size: 13px !important; }
/* 카드 제목 오른쪽 선택 상자(유형·종목): 날짜 선택과 같은 32px·13px */
[class*="st-key-cat1_"] [role="group"], .st-key-cat2_sel [role="group"], .st-key-isu_sel [role="group"] { min-height: 32px !important; height: 32px !important; }
[class*="st-key-cat1_"] input, .st-key-cat2_sel input, .st-key-isu_sel input { font-size: 13px !important; }
.st-key-card32 button { min-height: 32px !important; height: 32px !important; padding-top: 0 !important; padding-bottom: 0 !important; }
.st-key-card32 .rb { margin-top: -6px; }
.st-key-card32 .rb { font-size: 15.5px; color: #14213a; line-height: 1.75; }
.st-key-card34 { background: #f1f5fb !important; border: 1px solid #d3ddec !important; padding: 14px 20px 22px !important; }  /* ② 1년 요약 카드: ① 결론 카드와 같은 형태, 색은 남색 계열 */
.st-key-card34 .rh { font-size: 20px; font-weight: 800; color: #14213a; margin: 0 0 4px; letter-spacing: -0.3px; }
.st-key-card34 .rh .hl { color: #1d4f91; }
.top3 { font-size: 14px; color: #14213a; margin: 2px 0 6px; line-height: 1.7; }
.st-key-card34 .rb { font-size: 15px; color: #14213a; line-height: 1.75; }
@media (max-width: 640px) { .st-key-card34 .rh { font-size: 17px; } .st-key-card34 .rb { font-size: 14.5px; } }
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
/* 목차로 화면을 바꾸는 동안에는 이전 화면의 흐린 잔상을 숨김(같은 화면에서 주·유형을 바꿀 때는 기본 동작 유지). .pgmark는 스크립트 맨 끝에서 그린 화면 번호 */
body:has([data-testid="stSidebar"] [role="radiogroup"] > :nth-child(1) input:checked):has(.pgmark:not([data-pg="1"])) [data-testid="stMain"] [data-stale="true"] { display: none !important; }
body:has([data-testid="stSidebar"] [role="radiogroup"] > :nth-child(2) input:checked):has(.pgmark:not([data-pg="2"])) [data-testid="stMain"] [data-stale="true"] { display: none !important; }
body:has([data-testid="stSidebar"] [role="radiogroup"] > :nth-child(3) input:checked):has(.pgmark:not([data-pg="3"])) [data-testid="stMain"] [data-stale="true"] { display: none !important; }
:is(.st-key-card12, .st-key-card13, .st-key-card15) table :is(th, td) {
  font-size: 14px; line-height: 1.5; padding: 5px 9px;
}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_wm():
    """① 2단계: 주간 유형 × 개별 운용사('기타'로 묶지 않음) 순자산·추정 순유입액 (원)"""
    return pd.read_csv(DATA / "market_weekly_mgr.csv", parse_dates=["week"])


@st.cache_data
def load_dsm():
    """① 거래일 점검: 파킹형 세부 유형 × 운용사(4개 묶음) 일별 추정 순유입 합계 (원)"""
    return pd.read_csv(DATA / "daily_sub_mgr.csv", parse_dates=["bas_dd"])


@st.cache_data
def load_fu():
    """① 파킹형 평소 대비: 고른 주 4주 추정 순유입의 기간 시작 순자산 대비 비율과, 과거 같은 길이 구간 중 순위 (KODEX_PARK = KODEX 파킹형 합계)"""
    return pd.read_csv(DATA / "flow_unusual.csv", dtype={"isu_cd": str}, parse_dates=["week", "dd"])


FU_MIN_HIST = 60  # 비교 구간이 이보다 적으면(분석 초기 주) 순위를 보이지 않음


def usual(sel, isu_cd):
    """고른 주의 평소 대비 값 한 행(dict) 또는 None"""
    fu = load_fu()
    r = fu[(fu["week"] == sel) & (fu["isu_cd"] == isu_cd)]
    return None if r.empty else r.iloc[0].to_dict()


def usual_rank(u, short=False):
    """'366개 중 6번째로 큰 유출 비율'(short: '366개 중 6번째 유출'). 비교 구간이 부족하면 빈 문자열"""
    if u is None or u["n_hist"] < FU_MIN_HIST:
        return ""
    out = u["flow"] < 0
    rk = int(u["out_rank"] if out else u["in_rank"])
    kind = "유출" if out else "유입"
    if short:
        return f"{int(u['n_hist'])}개 중 {rk}번째 {kind}"
    return f"{int(u['n_hist'])}개 중 {'가장' if rk == 1 else f'{rk}번째로'} 큰 {kind} 비율"


@st.cache_data
def load_mm():
    """② 최근 1년: 월말(그 달 마지막 거래일) 유형 × 개별 운용사 순자산 (2025.11 ~ 2026.11)"""
    return pd.read_csv(DATA / "market_monthly_mgr.csv", parse_dates=["dd"])


MGR_SHORT = {"삼성자산운용": "삼성(KODEX)", "미래에셋자산운용": "미래에셋(TIGER)", "KB자산운용": "KB(RISE)", "한국투자신탁운용": "한국투자(ACE)",
             "신한자산운용": "신한(SOL)", "한화자산운용": "한화(PLUS)", "키움투자자산운용": "키움(KIWOOM)", "NH-Amundi자산운용": "NH-Amundi(HANARO)",
             "타임폴리오자산운용": "타임폴리오(TIME)", "삼성액티브자산운용": "삼성액티브(KoAct)", "하나자산운용": "하나(1Q)", "우리자산운용": "우리(WON)"}


def short_mgr(m):
    return MGR_SHORT.get(m, m.replace("자산운용", ""))


def compete_1y(mm):
    """유형별 KODEX와 최대 경쟁사(2026.11 말 기준, 삼성 외 개별 운용사)의 월말 점유율. 같은 경쟁사를 과거까지 추적"""
    sh = mm.pivot_table(index=["cat", "dd"], columns="manager", values="net_asset", aggfunc="sum").fillna(0)
    sh = sh.div(sh.sum(axis=1), axis=0) * 100
    d0, d1 = mm["dd"].min(), mm["dd"].max()
    out = {}
    for c in mm["cat"].unique():
        t = sh.loc[c]
        comp = t.loc[d1].drop("삼성자산운용").idxmax()
        k, r = t["삼성자산운용"], t[comp]
        gap0, gap1 = k.loc[d0] - r.loc[d0], k.loc[d1] - r.loc[d1]
        ahead = (k > r).sum()
        if ahead == len(k) or ahead == 0:
            who = "KODEX 우위" if ahead else "경쟁사 우위"
            trend = "비슷" if abs(abs(gap1) - abs(gap0)) < 0.1 else ("확대" if abs(gap1) > abs(gap0) else "축소")
            judge = f"{who} {trend}" if trend != "비슷" else f"{who} 유지"
        elif (gap0 > 0) != (gap1 > 0):  # 시작과 끝의 선두가 다름
            judge = "경쟁사가 역전" if gap0 > 0 else "KODEX가 역전"
        else:
            judge = "기간 중 역전"
        lead_end = (k > r) == (gap1 > 0)  # 끝 시점 선두가 앞선 달
        since = lead_end[::-1].cumprod()[::-1]  # 끝까지 이어진 구간
        rank = int((t.loc[d1] > t.loc[d1, "삼성자산운용"]).sum()) + 1  # 개별 운용사 전체 중 KODEX 순자산 순위
        out[c] = dict(comp=comp, k=k, r=r, d0=d0, d1=d1, ahead=int(ahead), n=len(k), judge=judge, rank=rank,
                      since=pd.Timestamp(since[since.astype(bool)].index.min()),
                      na=mm[(mm["cat"] == c) & (mm["dd"] == d1)]["net_asset"].sum())
    return out


@st.cache_data
def load():
    weekly = pd.read_csv(DATA / "weekly.csv", parse_dates=["week"])
    summ = pd.read_csv(DATA / "etf_summary.csv", dtype={"isu_cd": str}, parse_dates=["listed"])
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    market = pd.read_csv(DATA / "market_category.csv")
    appx = {"theme": pd.read_csv(DATA / "appx_theme.csv"),
            "gap": pd.read_csv(DATA / "appx_theme_gap.csv", parse_dates=["dd"])}
    ew = pd.read_csv(DATA / "etf_weekly.csv", dtype={"isu_cd": str}, parse_dates=["week"])
    big = pd.read_csv(DATA / "etf_bigdays.csv", dtype={"isu_cd": str}, parse_dates=["bas_dd"])
    mkt = pd.read_csv(DATA / "market_weekly.csv", parse_dates=["week", "dd"])
    ewa = pd.read_csv(DATA / "etf_weekly_all.csv", dtype={"isu_cd": str}, parse_dates=["week"])
    dima = pd.read_csv(DATA / "etf_dim_all.csv", dtype={"isu_cd": str})
    return weekly, summ, meta, market, appx, ew, big, mkt, ewa, dima


weekly, summ, meta, market, appx, ew, bigdays, mkt_w, ew_all, dim_all = load()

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


def sign_color(df, cols):
    """표의 +/− 열 글자색: 국내 관례대로 + 빨강, − 파랑 (차트 막대 색과 같은 뜻)"""
    def c(v):
        t = str(v).strip()
        return "color: #c62828" if t.startswith("+") and t.strip("+0.,") else "color: #1f5fc4" if t.startswith("-") and t.strip("-0.,") else ""
    return df.style.map(c, subset=cols).format(precision=1)  # 스타일을 입히면 숫자 서식이 풀리므로 소수 첫째 자리로


def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


# ── 공통 지표 ──
wk_all = share_table(weekly, "week")
ALERT_DROP = -1.0
k4_s = wk_all["삼성자산운용"].diff(4).dropna()
alert_on = k4_s <= ALERT_DROP
alert_eps = alert_on & ~alert_on.shift(1, fill_value=False)


def alert_backtest(th):
    """알림 기준 사후 검증: 4주간 th%p 이상 하락한 주(알림) 뒤 4주 동안 파킹형 KODEX 점유율이 더 떨어졌나 (전체 기간 자료로 사후 계산)"""
    s_ = wk_all["삼성자산운용"]
    c4, f4 = s_.diff(4), s_.shift(-4) - s_
    on = (c4 <= -th) & c4.notna()
    off = (c4 > -th) & c4.notna()
    a, b = f4[on].dropna(), f4[off].dropna()
    return dict(n_on=int(on.sum()), n_ep=int((on & ~on.shift(1, fill_value=False)).sum()), n_f=len(a), down=int((a < 0).sum()), avg=a.mean(),
                n_off=len(b), down_off=int((b < 0).sum()), avg_off=b.mean())


BT = alert_backtest(abs(ALERT_DROP))


NAV = ["국내 ETF 주간 점검", "유형별 경쟁 현황", "데이터·SQL·검증"]
if "nav" not in st.session_state:
    st.session_state.nav = NAV[0]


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


def parking_sub(sel):
    """파킹형 세부 유형(머니마켓·CD금리·KOFR)별 KODEX 점유율 4주 변화 기여. 2단계 판단 한 줄과 거래일 점검이 같은 계산을 씀"""
    tw = weekly.groupby(["week", "sub_category"])["net_asset"].sum().unstack()
    kw = weekly[weekly["mgr"] == "삼성자산운용"].groupby(["week", "sub_category"])["net_asset"].sum().unstack().reindex(columns=tw.columns).fillna(0)
    w_old = tw.index[tw.index.get_loc(sel) - 4]
    wt = (tw.loc[sel] / tw.loc[sel].sum() + tw.loc[w_old] / tw.loc[w_old].sum()) / 2
    s_now, s_old = kw.loc[sel] / tw.loc[sel] * 100, kw.loc[w_old] / tw.loc[w_old] * 100
    return tw, kw, w_old, s_old, s_now, (wt * (s_now - s_old)).sort_values()


def sec_parking(sel, sel_dd):
    st.markdown(f'<div class="sec">파킹형 거래일 점검 <span class="secsub">{sel_dd:%Y.%m.%d} 기준 주 · 세부 유형 → 상품 → 추정 순유입·순유출이 큰 날</span></div>', unsafe_allow_html=True)

    # ── 점검 알림이 켜지면 이번 주 무엇을 확인할까: 유형별 하락 기여 → KODEX 상품의 큰 환매일 → 경쟁사 큰 설정일 (제안 ①) ──
    with st.container(border=True, key="card24"):
        tw, kw, w_old, s_old, s_now, contrib = parking_sub(sel)
        w_now = sel
        top = contrib.index[0]
        d0, d1 = pd.Timestamp(tw.index[tw.index.get_loc(sel) - 3]), sel_dd  # 비교 시작 주 다음 주 월요일 ~ 마지막 주 일요일
        info = summ[["isu_cd", "isu_nm", "mgr", "sub_category"]]
        wk_ = ew[(ew["week"] >= d0) & (ew["week"] <= w_now)].merge(info, on="isu_cd")
        wk_ = wk_[wk_["sub_category"] == top].groupby(["isu_cd", "isu_nm", "mgr"], as_index=False)[["net_flow", "ind"]].sum()
        bd = bigdays[(bigdays["bas_dd"] >= d0) & (bigdays["bas_dd"] <= d1)].merge(info, on="isu_cd")
        bd = bd[bd["sub_category"] == top]
        kx, kbd = wk_[wk_["mgr"] == "삼성자산운용"], bd[bd["mgr"] == "삼성자산운용"]
        alert_now = bool(alert_on.get(sel, False))  # 알림이 켜진 주에만 영업팀 확인 요청, 기준 미달 주는 참고용
        ask = "이번 주 확인할 상품·거래일" if alert_now else "참고할 상품·거래일"
        ao_, ae_ = alert_on.loc[:sel], alert_eps.loc[:sel]  # 기준 주까지의 이력만 (과거 주를 고르면 그 시점에 알 수 있던 건수)
        n_w, n_on, n_ep = len(ao_), int(ao_.sum()), int(ae_.sum())
        head(ask, f"{d0:%m/%d}~{sel_dd:%m/%d} · 최근 4주",
             tip=[("점검 알림", f"파킹형 전체 KODEX 점유율이 4주간 {abs(ALERT_DROP):.0f}%p 이상 떨어지면 켜집니다(이 프로젝트에서 정한 운영 기준). "
                              f"기준일까지 비교 가능한 {n_w}주 중 {n_on}주에 켜졌고, 연속된 주를 묶으면 {n_ep}건입니다. 기준이 알맞은지에 대한 사후 검증은 ‘데이터·SQL·검증’ 화면에 있습니다."),
                  ("파킹형 전체 영향(%p)", "세부 유형 안 KODEX 점유율 변화 × 그 세부 유형의 시장 비중(4주 전·현재 평균). 파킹형 전체 KODEX 점유율 변화 중 "
                                        "그 세부 유형 안에서 생긴 몫입니다(세부 유형 간 비중 변화 효과는 따로).")])
        if alert_now:
            st.error(f"**점검 알림{' (새로 발생)' if alert_eps.get(sel, False) else ' (지난주부터 계속)'}** 파킹형 전체 KODEX 점유율 4주간 {k4_s.loc[sel]:+.1f}%p")
        else:
            st.caption(f"알림 기준 미달 · 파킹형 전체 KODEX 점유율 4주간 {k4_s.loc[sel]:+.1f}%p")
        k_flow = kx["net_flow"].sum() / 1e8
        cbd = bd[(bd["mgr"] != "삼성자산운용") & (bd["net_flow"] > 0)]
        kN0, kN1 = kw.loc[w_old, top], kw.loc[w_now, top]
        cN0, cN1 = tw.loc[w_old, top] - kN0, tw.loc[w_now, top] - kN1
        # 2단계의 '가장 많이 빠진 상품'(파킹형 전체 4주 합계)과 여기서 보는 세부 유형이 다르면 두 질문을 구분해 이어 줌
        allk = ew[(ew["week"] >= d0) & (ew["week"] <= w_now)].merge(info, on="isu_cd")
        allk = allk[allk["mgr"] == "삼성자산운용"].groupby(["isu_nm", "sub_category"], as_index=False)["net_flow"].sum()
        mo = allk.loc[allk["net_flow"].idxmin()] if not allk.empty else None
        pre = ""
        pk_d = (kw.loc[w_now].sum() / tw.loc[w_now].sum() - kw.loc[w_old].sum() / tw.loc[w_old].sum()) * 100
        if pk_d <= -0.05 and mo is not None and allk["net_flow"].sum() < 0 and mo["net_flow"] < 0 and mo["sub_category"] != top:  # 2단계가 '가장 많이 빠진 상품'을 말한 주만
            a_ = mo["sub_category"]
            if s_now[a_] >= s_old[a_]:
                why_a = "KODEX 점유율이 떨어지지 않았고"
            elif tw.loc[w_now, a_] < tw.loc[w_old, a_]:
                why_a = "시장 전체가 줄었고"
            else:
                why_a = "KODEX 점유율 하락 폭이 상대적으로 작았고"
            c_in = wk_.loc[wk_["mgr"] != "삼성자산운용", "net_flow"].sum() / 1e8
            why_b = (f"같은 기간 경쟁사 상품에 {c_in:+,.0f}억이 들어왔습니다" if c_in > 0 else "KODEX 점유율이 더 크게 떨어졌습니다")
            pre = (f"4주 순유출액이 가장 큰 상품은 {abs(mo['net_flow']) / 1e8:,.0f}억이 빠진 {mo['isu_nm']}였지만, 파킹형 점유율을 가장 크게 끌어내린 세부 유형은 <b>{top}형</b>이었습니다. "
                   f"{a_}형은 {why_a}, {top}형은 {why_b}. ")
        if contrib.min() >= 0:
            insight("세부 유형 안에서 KODEX 점유율이 떨어진 곳은 없습니다. " +
                    ("이번 주에는 세부 유형 간 시장 비중 변화를 확인합니다." if alert_now else "이번 주에 별도로 살펴볼 상품이나 거래일은 없습니다."))
        elif k_flow < 0:
            outflows = kbd[kbd["net_flow"] < 0]
            if outflows.empty:
                insight(pre + f"{top}형 KODEX 상품에서 4주간 {abs(k_flow):,.0f}억 원이 순유출된 것으로 추정됩니다. 하루 추정 순유출이 300억 원 이상인 상품은 없습니다.")
            else:
                big = outflows.loc[outflows["net_flow"].idxmin()]
                case11 = big["isu_cd"] == "488770" and big["bas_dd"] == pd.Timestamp("2026-11-26")  # 순자산이 하루 먼저(11/25) 줄어든 사례
                md_ = f"{big['bas_dd'].month}/{big['bas_dd'].day}"
                lead_ = (f"<b>{'이번 주 확인할' if alert_now else '참고할'} 구간은 {big['isu_nm']}의 "
                         + ("11월 25~26일" if case11 else f"{md_} 전후") + "입니다.</b> ")
                fact_ = (f"{md_} 상장좌수 기준 추정 순유출은 {abs(big['net_flow']) / 1e8:,.0f}억 원"
                         + ((f"으로, 전 거래일 순자산의 {abs(big['pct_na']):.1f}%였습니다. 2025년 6월 이후 {int(big['n_hist'])}거래일 중 "  # 그날까지의 자료로만 매긴 순위
                             + ("가장 큰 유출 비율입니다. " if int(big['out_rank']) == 1 else f"{int(big['out_rank'])}번째로 큰 유출 비율입니다. "))
                            if pd.notna(big["pct_na"]) else "이었습니다. "))
                why_ = pre or f"파킹형 점유율을 가장 크게 끌어내린 세부 유형은 <b>{top}형</b>입니다. "
                ask_ = ("판매사에 이 날짜 전후의 자금 변동 경위를 확인합니다." if alert_now and not case11 else "")
                insight(lead_ + fact_ + "<br>" + why_ + ask_)
        else:
            lead = ""
            if not cbd.empty:
                rival = cbd.loc[cbd["net_flow"].idxmax()]
                lead = f" · 경쟁 상품 참고일은 {rival['isu_nm']} {rival['bas_dd']:%m/%d}(추정 순유입 {rival['net_flow'] / 1e8:,.0f}억 원, 상장좌수 기준)"
            insight(pre + inflow_drop_msg(f"{top}형", k_flow, kN0, kN1, cN0, cN1) + lead)
        dec = pd.DataFrame({"세부 유형": contrib.index, "세부 유형 안 KODEX 점유율": [f"{s_old[c]:.1f}% → {s_now[c]:.1f}%" for c in contrib.index],
                            "파킹형 전체 영향(%p)": [f"{v:+.2f}" for v in contrib.values]})
        st.dataframe(sign_color(dec, ["파킹형 전체 영향(%p)"]), hide_index=True, width=W)
        if contrib.min() < 0:
            with st.expander(f"{top}형 상품·거래일 근거 보기"):
                # 4주 일별 누적 추정 순유입: 크게 들어왔다 나간 KODEX와 경쟁사 흐름을 한눈에 (표의 4주 합계 = 선의 끝값)
                dsm = load_dsm()
                dsm = dsm[(dsm["sub_category"] == top) & (dsm["bas_dd"] >= d0) & (dsm["bas_dd"] <= d1)]
                cum = dsm.pivot_table(index="bas_dd", columns="mgr", values="net_flow", aggfunc="sum").reindex(columns=MGRS).fillna(0).cumsum() / 1e8
                if not cum.empty:
                    fig = go.Figure()
                    for g_ in MGRS:
                        fig.add_scatter(x=cum.index, y=cum[g_], mode="lines", name=LABEL[g_], line=dict(color=COLOR[g_], width=3 if g_ == "삼성자산운용" else 2),
                                        hovertemplate="%{y:+,.0f}억")
                    if k_flow < 0 and not kbd[kbd["net_flow"] < 0].empty:
                        b_ = kbd.loc[kbd["net_flow"].idxmin()]
                        fig.add_vline(x=b_["bas_dd"], line=dict(color="#9aa5b5", width=1, dash="dot"))
                        fig.add_annotation(x=b_["bas_dd"], y=0, yref="paper", text=f"{b_['bas_dd']:%m/%d} {b_['isu_nm'].replace('KODEX ', '')} {b_['net_flow'] / 1e8:,.0f}억",
                                           showarrow=False, xanchor="right", yanchor="bottom", font=dict(size=12, color="#47546a"), bgcolor="rgba(255,255,255,0.85)")
                    fig.update_yaxes(title_text="누적 추정 순유입(억 원)", tickformat=",")
                    fig.update_xaxes(tickformat="%m/%d")
                    st.markdown(f"**{top}형 4주 누적 추정 순유입** (거래일별, 억 원)")
                    st.plotly_chart(style(fig, 300), width=W, key=f"cum_{sel:%Y%m%d}")
                st.caption("날짜는 상장좌수 반영일입니다. 하루 추정 순유입·순유출이 300억 원 이상인 날만 표시하고, KODEX 상품의 괄호는 전 거래일 순자산 대비 비율입니다. "
                           "‘시작 순자산 대비’는 4주 추정 순유입액 ÷ 기간 시작 전날 순자산, 괄호는 2025년 6월 이후 같은 거래일 수 구간 중 순위입니다(4주 합계 1억 원 미만은 -).")
                st.markdown(f"**{top}형 KODEX 상품과 경쟁사** (억 원, 경쟁사는 운용사별 합계)")

                def _days(d, show_brand, show_pct=False):  # 300억 이상인 날 중 순유출 최대일·순유입 최대일
                    lo, hi = d[d["net_flow"] < 0], d[d["net_flow"] > 0]
                    f = lambda x, sign: (f"{x['bas_dd']:%m/%d} " + (f"{x['isu_nm'].split()[0]} " if show_brand else "")
                                         + f"{sign}{abs(x['net_flow']) / 1e8:,.0f}" + (f" ({abs(x['pct_na']):.1f}%)" if show_pct and pd.notna(x["pct_na"]) else ""))
                    return (f(lo.loc[lo["net_flow"].idxmin()], "-") if not lo.empty else "-",
                            f(hi.loc[hi["net_flow"].idxmax()], "+") if not hi.empty else "-")
                rows = []
                for _, r in kx.iterrows():
                    out_, in_ = _days(kbd[kbd["isu_cd"] == r["isu_cd"]], False, True)
                    u_ = usual(sel, r["isu_cd"])
                    rk_ = usual_rank(u_, short=True)
                    rows.append({"운용사·상품": r["isu_nm"], "4주 추정 순유입액": f"{r['net_flow'] / 1e8:+,.0f}",
                                 "시작 순자산 대비 (과거 순위)": "-" if u_ is None else f"{u_['pct']:+.1f}%" + (f" ({rk_})" if rk_ else ""),
                                 "순유출 최대일": out_, "순유입 최대일": in_})
                for g_ in [m for m in MGRS if m != "삼성자산운용"]:
                    g = wk_[wk_["mgr"] == g_]
                    if g.empty:
                        continue
                    out_, in_ = _days(bd[bd["mgr"] == g_], g_ == "기타")
                    rows.append({"운용사·상품": LABEL[g_], "4주 추정 순유입액": f"{g['net_flow'].sum() / 1e8:+,.0f}", "시작 순자산 대비 (과거 순위)": "-",
                                 "순유출 최대일": out_, "순유입 최대일": in_})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width=W)


def sec_case11():
    """11월 고정 사례: 국내 ETF 전체(0단계) → 파킹형 → 머니마켓 → 11/25 순자산·11/26 상장좌수 감소."""
    st.markdown("11월 한 달간 머니마켓형 시장은 3,041억 커졌고 개인은 KODEX 머니마켓액티브를 1,456억 순매수했습니다. "
                "같은 달 이 상품에서는 2,934억이 빠졌습니다(상장좌수 기준 추정).")
    st.markdown("**함께 확인할 이틀** · 순자산은 11/25에 5,187억 줄었고, 11/26에는 상장좌수가 489만 좌 줄었습니다"
                "(26일 NAV로 환산 5,201억). 이틀의 장내 총거래대금(625억·672억)과 개인 순매수(+74억·+297억)는 별도 거래 지표입니다. "
                "환매를 신청한 날짜와 고객은 이 자료로 확인할 수 없습니다.")
    history = bigdays[(bigdays["isu_cd"] == "488770") & bigdays["bas_dd"].between("2025-06-01", "2026-11-26")]
    outflows = history[history["net_flow"] < 0]
    if not outflows.empty:
        largest = outflows.loc[outflows["net_flow"].idxmin()]
        st.caption(f"규모 비교 · 2025년 6월부터 2026년 11월 26일까지 이 상품의 하루 추정 순유출 최댓값은 "
                   f"{abs(largest['net_flow']) / 1e8:,.0f}억 원({largest['bas_dd']:%Y.%m.%d}, 상장좌수 기준)입니다.")


# ── 메뉴별 머리말 (② ③) ──
PAGE_HEAD = {
    NAV[1]: ("유형별 KODEX 경쟁 위치",
             "11개 ETF 유형별 KODEX 순자산 순위와 최대 경쟁사와의 점유율 격차를 전년과 비교합니다."),
    NAV[2]: ("데이터 산출 과정과 검증",
             "한 종목의 하루 기록에서 월간 자금 흐름을 계산하고, 매주 점검할 숫자를 갱신·검증하는 과정입니다."),
}

TITLE_H = 60  # 카드 제목(1줄)+설명(1줄)+간격 높이(px). 노트북 화면에서 표와 그래프 아래끝을 맞춘 값

# ── ②에서 쓰는 유형별 고정 집계 (2026.11.30) ──
mkc = market.copy()
cat_tot = mkc.groupby("cat")[["n", "net_asset", "flow_rehike"]].sum()
sam_c = mkc[mkc["mgr"] == "삼성자산운용"].set_index("cat").reindex(cat_tot.index).fillna(0)
cat_tot["sam_na"] = sam_c["net_asset"] / cat_tot["net_asset"] * 100
cat_tot["sam_fl"] = sam_c["flow_rehike"] / cat_tot["flow_rehike"] * 100
cat_tot["na_rank"] = cat_tot["net_asset"].rank(ascending=False, method="min").astype(int)
cat_tot["fl_rank"] = cat_tot["flow_rehike"].rank(ascending=False, method="min").astype(int)
OV = "해외주식"

# ── 헤더: 세 메뉴 같은 형식 (메뉴 이름 → 제목 → 한 줄 설명) ──
PAGE_HEAD[NAV[0]] = ("KODEX 점유율 주간 점검",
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
    # 첫 화면의 답: "이번 주 우선 점검 대상은 ○○입니다"를 가장 크게, 근거 두 문장은 그 아래
    move = "올랐습니다" if dS > 0.005 else "내렸습니다" if dS < -0.005 else "거의 변하지 않았습니다"
    live = f"({sel_dd.month}월 {sel_dd.day}일 현재, 진행 중인 주 포함) " if sel == WEEKS[-1] else ""
    s1 = f"최근 4주간 {live}국내 ETF 전체에서 KODEX 점유율은 <b>{mk['S0']:.2f}% → {mk['S1']:.2f}%</b>로 {move}."
    if wv < 0:
        headline = f"<span class='bang'>!</span>이번 주 우선 점검 대상은 <span class='hl'>{worst}</span>입니다."
        s2 = (f"같은 기간 {worst}에서는 <b>{mk['s0'][worst]:.1f}% → {mk['s1'][worst]:.1f}%</b>로 떨어져, "
              f"{len(cats)}개 유형 중 전체 점유율을 가장 크게 끌어내렸습니다.")
    else:
        headline = "이번 주 우선 점검 대상은 없습니다."
        s2 = "유형별로 보면 KODEX 점유율이 떨어진 시장이 없어, 이번 주 확인 요청은 없습니다."
    ttl.markdown(f"<div class='rh'>{headline}</div>", unsafe_allow_html=True)
    box.markdown(f"""<div class="rh mob">{headline}</div><div class="rb"><ul style="margin:0; padding-left:20px"><li>{s1}</li><li>{s2}</li></ul></div>""", unsafe_allow_html=True)

    st.markdown('<div class="sec">1단계 · 국내 상장 ETF 전체에서 어디가 밀렸나 <span class="secsub">KRX 상장 전 종목(통화선물 3종 제외) · 주말(그 주 마지막 거래일) 순자산 기준</span></div>', unsafe_allow_html=True)


    with st.container(border=True, key="card30"):
        c1, c2 = st.columns([0.85, 1.6])  # 제목은 왼쪽 그래프 위, 오른쪽 표는 카드 맨 위부터
        with c1:
            head("유형별 점유율 기여와 4주 추정 순유입액", f"{old_dd:%Y.%m.%d} → {sel_dd:%Y.%m.%d} · 기여 %p · 추정 순유입액 억 원",
                 tip=[("계산", "· 기여(%p) = 두 시점 평균 유형 비중 × 유형 안 KODEX 점유율 변화<br>· 추정 순유입액 = 상장좌수 변화 × NAV"),
                      ("검산", f"유형 안 효과 합 {wsum:+.3f}%p + 시장 구성 효과 {msum:+.3f}%p = 전체 변화 {dS:+.3f}%p"),
                      ("읽는 법", "기여는 유형 안에서 KODEX 점유율이 바뀐 몫만 따로 본 값입니다. 주식형처럼 가격이 크게 움직이는 유형은 "
                                  "상품 간 가격 차이도 점유율에 섞이므로 추정 순유입액을 함께 봅니다."),
                      ("분류", "단기자금형은 파킹형(머니마켓·CD금리·KOFR)과 단기채로 나눴습니다.")])
            fig = go.Figure(go.Bar(x=mk["within"][order], y=list(order), orientation="h",
                                   marker_color=["#2f6fd6" if v < 0 else "#e0464a" for v in mk["within"][order]],
                                   text=[f"{v:+.2f}" for v in mk["within"][order]], textposition="outside", hovertemplate="%{y}: %{x:+.3f}%p<extra></extra>"))
            fig.update_yaxes(autorange="reversed")
            xr = max(mk["within"].abs().max(), 0.01) * 1.45
            fig.update_xaxes(title="전체 점유율 변화 기여 (%p)", range=[-xr, xr])
            fig.update_traces(cliponaxis=False)
            fig = style(fig, (len(order) + 1) * 35 + 3 - TITLE_H)  # 제목 높이 + 그래프 = 오른쪽 표(머리글 + 유형 수만큼 35px 행) 높이
            fig.update_layout(hovermode="closest", showlegend=False, margin=dict(l=8, r=30, t=10, b=8))
            st.plotly_chart(fig, width=W)
        with c2:
            comp = mf.drop(columns="삼성자산운용").sum(axis=1)
            tb = pd.DataFrame({"유형": order,
                               "시장(조)": [round(mk["t1"][c] / 1e12, 1) for c in order],
                               "유형 안 KODEX 점유율": [f"{mk['s0'][c]:.1f}% → {mk['s1'][c]:.1f}%" for c in order],
                               "기여(%p)": [f"{mk['within'][c]:+.2f}" for c in order],
                               "KODEX 추정 순유입": [f"{mf.loc[c, '삼성자산운용'] / 1e8:+,.0f}" if c in mf.index else "0" for c in order],
                               "경쟁사 추정 순유입": [f"{comp[c] / 1e8:+,.0f}" if c in comp.index else "0" for c in order]})
            # 열 폭 고정(합 588px): 1366px 화면에서도 마지막 열이 잘리지 않게. 단위(억 원)는 왼쪽 부제에 표기
            cw1 = {"유형": 108, "시장(조)": 54, "유형 안 KODEX 점유율": 134, "기여(%p)": 62, "KODEX 추정 순유입": 116, "경쟁사 추정 순유입": 114}
            st.dataframe(sign_color(tb, ["기여(%p)"]), hide_index=True, width=W, height=(len(order) + 1) * 35 + 3,  # 11개 유형이 스크롤 없이 모두 보이게
                         column_config={k: st.column_config.Column(width=v) for k, v in cw1.items()})

    st.markdown('<div class="sec">2단계 · 선택한 유형의 운용사·상품 <span class="secsub">기본값은 우선 점검 대상 · 다른 유형도 고를 수 있음</span></div>', unsafe_allow_html=True)
    with st.container(border=True, key="card31"):
        # 살펴볼 유형: 이 카드 맨 위. 고르면 이 카드의 운용사·상품 표가 바뀜.
        # 기준 주를 바꾸면 그 주의 하락 기여 1위로, ②에 다녀오면 보던 유형 그대로
        prev_w, prev_c = st.session_state.get("cat_sel", (None, None))
        c_idx = cats.index(prev_c) if prev_w == sel and prev_c in cats else 0
        t1, t2 = st.columns([4, 1])  # 제목은 왼쪽, 유형 선택은 같은 줄 오른쪽(① 날짜 선택과 같은 배치)
        with t2:
            pick_c = st.selectbox("살펴볼 유형 (기본값: 우선 점검 대상)", cats, index=c_idx, key=f"cat1_{sel:%Y%m%d}", label_visibility="collapsed")
        st.session_state.cat_sel = (sel, pick_c)
        g_now = mkt_w[(mkt_w["week"] == sel) & (mkt_w["cat"] == pick_c)].set_index("mgr")["net_asset"].reindex(MGRS).fillna(0)
        g_old = mkt_w[(mkt_w["week"] == sel_old) & (mkt_w["cat"] == pick_c)].set_index("mgr")["net_asset"].reindex(MGRS).fillna(0)
        fl_c = mf.loc[pick_c] if pick_c in mf.index else pd.Series(0.0, index=MGRS)
        with t1:
            head(f"{pick_c} 운용사·상품별 4주 변화", f"점유율은 {old_dd.month}/{old_dd.day}{'와' if old_dd.day % 10 in (2, 4, 5, 9) else '과'} {sel_dd.month}/{sel_dd.day} 비교 · "
                 f"순유입액은 {WEEKS[sel_i - 3].month}/{WEEKS[sel_i - 3].day}~{sel_dd.month}/{sel_dd.day} 합계",
                 tip=[("유형 선택", f"오른쪽 선택 상자에서 {len(cats)}개 유형 중 어느 것이든 고를 수 있습니다(기본값: 이번 주 우선 점검 대상). 고르면 아래 판단과 운용사·상품 표가 그 유형으로 바뀝니다."),
                      ("주요 경쟁사", "고른 주 마지막 날 순자산 상위 2곳(삼성 제외). 매주 다시 정하고, 그 외는 나머지 운용사 합계")]
                 + ([("평소와 비교 (파킹형)", "4주 추정 순유입액 ÷ 기간 시작 전날 순자산. 2025년 6월부터 고른 주까지(그 시점에 알 수 있던 자료만) 같은 거래일 수의 구간을 "
                                         "하루씩 밀며 모두 계산해 순위를 매깁니다. 마지막 주가 하루만 반영된 주도 같은 길이끼리 비교합니다. 이웃한 구간은 기간이 겹쳐 서로 독립된 사례가 아니며, "
                                         f"비교 구간이 {FU_MIN_HIST}개 미만인 초기 주는 순위를 표시하지 않습니다.")] if pick_c == "파킹형" else []))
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
        if dsh > -0.05:  # 상승·보합: KODEX 전체 순유입액을 함께 쓰고, 상품은 아래 표 정렬 방향과 같은 쪽부터
            kin = kxp[kxp["flow"] > 0].sort_values("flow", ascending=False)
            kout = kxp[kxp["flow"] < 0]
            msg += ("<b>거의 그대로였습니다</b>." if dsh < 0.05 else "<b>올랐습니다</b>.")
            amt = "1억 미만" if abs(kf) < 0.5 else f"{abs(kf):,.0f}억"
            nm = lambda r: f"<b>{r['isu_nm']}({r['flow'] / 100:+,.0f}억)</b>"
            if kxp.empty:
                msg += " 이 유형에는 KODEX 상품이 없습니다."
            elif kf < 0:  # 점유율은 올랐어도 KODEX 전체로는 순유출: 표 첫 줄(가장 많이 빠진 상품)과 맞춤
                msg += f" 다만 같은 기간 KODEX 상품 전체로는 <b>{amt}이 순유출</b>된 것으로 추정됩니다."
                if not kout.empty:
                    msg += f" 가장 많이 빠진 상품은 {nm(kout.iloc[0])}" + (f", 가장 많이 들어온 상품은 {nm(kin.iloc[0])}입니다." if not kin.empty else "입니다.")
            else:
                msg += f" 같은 기간 KODEX 상품 전체에 <b>{amt}이 순유입</b>된 것으로 추정되고, "
                msg += f"가장 많이 들어온 상품은 {nm(kin.iloc[0])}입니다." if not kin.empty else "추정 순유입액이 플러스인 상품은 없습니다."
        else:
            msg += "<b>떨어졌습니다</b>. "
            if kf < 0 and not kxp.empty:
                k0 = kxp.iloc[0]
                if pick_c == "파킹형":  # 파킹형은 순유출 최대 상품과 거래일 점검 대상을 구분
                    msg += f"KODEX 상품에서 4주간 {abs(kf):,.0f}억이 빠졌고, 가장 많이 빠진 상품은 <b>{k0['isu_nm']}({k0['flow'] / 100:+,.0f}억)</b>입니다."
                else:
                    msg += f"<b>KODEX 상품에서 돈이 빠짐</b>(4주 추정 순유입액 {kf:+,.0f}억) → 살펴볼 상품: 가장 많이 빠진 <b>{k0['isu_nm']} {k0['flow'] / 100:+,.0f}억</b>"
            else:
                c0 = cpp.iloc[0] if not cpp.empty and cpp["flow"].iloc[0] > 0 else None
                lead = (f" → 살펴볼 상품: 경쟁 상품 중 가장 많이 들어온 <b>{c0['isu_nm']} {c0['flow'] / 100:+,.0f}억</b>" if c0 is not None else "")
                msg += inflow_drop_msg(pick_c, kf, k_n0, k_n1, c_n0, c_n1, lead)
        insight(msg)
        if pick_c == "파킹형":  # 금액 옆에 '그 상품에 이 정도가 흔한가'를 한 줄로: 기간 시작 순자산 대비 비율과 과거 같은 길이 구간 중 순위
            u_t = usual(sel, "KODEX_PARK")
            if u_t is not None:
                pick = (kxp.iloc[0] if kf < 0 else kxp.iloc[-1]) if not kxp.empty else None  # kxp는 순유입 오름차순: 문장과 같은 방향의 최대 상품
                u_p = usual(sel, pick.name) if pick is not None else None
                rk_t = usual_rank(u_t)
                line = (f"<b>평소와 비교</b> · KODEX 파킹형 전체 4주 추정 {'순유출' if u_t['flow'] < 0 else '순유입'}은 기간 시작 순자산의 <b>{abs(u_t['pct']):.1f}%</b>"
                        + (f"(2025.06 이후 같은 {int(u_t['n_days'])}거래일 구간 {rk_t})" if rk_t else f"(같은 {int(u_t['n_days'])}거래일 기준, 비교 구간 부족으로 순위 생략)"))
                if u_p is not None and (u_p["flow"] < 0) == (u_t["flow"] < 0):
                    rk_p = usual_rank(u_p)
                    line += f" · {pick['isu_nm']}는 <b>{abs(u_p['pct']):.1f}%</b>" + (f"({rk_p})" if rk_p else "")
                st.markdown(f'<div class="usual">{line}</div>', unsafe_allow_html=True)
        # 상품 표 열 폭 고정(합 298px): 상품명이 길어도 금액 열이 밀려나지 않게(1366px 화면 기준)
        PROD_CW = {"상품": st.column_config.Column(width=198), "4주 추정 순유입": st.column_config.Column(width=100)}
        c1, c2, c3 = st.columns([1.15, 1.25, 1.25])
        with c1:
            # KODEX + 선택한 주 말 순자산 상위 경쟁사 2곳 + 그 외 합계 (순위는 매주 그 주 기준으로 다시 정함)
            wm = load_wm(); wm = wm[wm["cat"] == pick_c]
            m_now = wm[wm["week"] == sel].groupby("manager")["net_asset"].sum()
            m_old = wm[wm["week"] == sel_old].groupby("manager")["net_asset"].sum()
            m_fl = wm[(wm["week"] > sel_old) & (wm["week"] <= sel)].groupby("manager")["net_flow"].sum()
            rivals = m_now.drop("삼성자산운용", errors="ignore").sort_values(ascending=False).index[:2].tolist()
            def _grp(ser, ms):
                return [ser.get(m, 0.0) for m in ms] + [ser.drop(ms, errors="ignore").sum()]
            ms = ["삼성자산운용"] + rivals
            v_now, v_old, v_fl = _grp(m_now, ms), _grp(m_old, ms), _grp(m_fl, ms)
            st.markdown("**KODEX와 주요 경쟁사** (억 원)")
            st.dataframe(pd.DataFrame({"운용사": [short_mgr(m) for m in ms] + ["그 외"],
                                       "점유율": [f"{o / sum(v_old) * 100:.{nd}f}% → {n / sum(v_now) * 100:.{nd}f}%" if sum(v_old) > 0 else "-" for o, n in zip(v_old, v_now)],
                                       "추정 순유입": [f"{f / 1e8:+,.0f}" for f in v_fl]}), hide_index=True, width=W,
                         column_config={"운용사": st.column_config.Column(width=100), "점유율": st.column_config.Column(width=104),
                                        "추정 순유입": st.column_config.Column(width=78)})
        with c2:
            st.markdown(f"**KODEX 상품 {len(kxp)}개** ({'순유출이 큰 순' if kf < 0 else '순유입이 큰 순'}, 억 원)")
            products = kxp.sort_values("flow", ascending=kf < 0)
            flows = pd.DataFrame({"상품": products["isu_nm"], "4주 추정 순유입": products["flow"] / 100})
            st.dataframe(flows.style.format({"4주 추정 순유입": "{:+,.0f}"}),
                         height=36 + 35 * min(6, max(1, len(flows))), hide_index=True, width=W, column_config=PROD_CW,
                         key=f"kodex_products_{sel:%Y%m%d}_{pick_c}")
        with c3:
            st.markdown(f"**경쟁사 상품** (순유입 상위 {min(6, len(cpp))}개, 억 원)")
            st.dataframe(pd.DataFrame({"상품": cpp["isu_nm"].head(6).values, "4주 추정 순유입": [f"{v / 100:+,.0f}" for v in cpp["flow"].head(6)]}),
                         hide_index=True, width=W, column_config=PROD_CW)
        note("상품은 4주 추정 순유입액(상장좌수 변화 × NAV, 설정·환매가 상계된 순액)으로 정렬. 주식형은 상품 간 가격 변화로도 점유율이 달라질 수 있음. 같은 고객의 이동인지, 누가 설정·환매했는지는 공개 데이터로 알 수 없음")

    if pick_c == "파킹형":
        sec_parking(sel, sel_dd)
        if sel_dd >= pd.Timestamp("2026-11-30"):
            with st.expander("11/26 추정 순유출을 왜 11/25와 함께 보나? · 2026년 11월 사례"):
                sec_case11()

# ── ② 유형별 경쟁 현황 (2026.11.30 고정) ──
if page == NAV[1]:
    cp1 = compete_1y(load_mm())
    _mm = load_mm(); MM_END = _mm["dd"].max(); _mm_end = _mm[_mm["dd"] == MM_END]
    PARK = "파킹형(머니마켓·CD·KOFR)"

    def top3_tot(lab):
        return _mm_end.loc[_mm_end["cat"] == ("파킹형" if lab == PARK else lab), "net_asset"].sum()

    def top3(lab):
        """2026.11 말 유형 안 순자산 상위 3개 운용사 + 그 외 합계 [(운용사, 순자산)] (4개는 막대가 잘게 쪼개져 읽기 어려워 3개)"""
        t = _mm_end[_mm_end["cat"] == ("파킹형" if lab == PARK else lab)].groupby("manager")["net_asset"].sum().sort_values(ascending=False)
        return [(m, t[m]) for m in t.index[:3]] + [("그 외", t.iloc[3:].sum())]
    CATS2 = sorted(cp1, key=lambda c: -cp1[c]["na"])  # 시장 규모 순

    def _overview():
        order = cat_tot.sort_values("net_asset").index.tolist()
        PARK = "파킹형(머니마켓·CD·KOFR)"
        # 요약: 전체 판세(KODEX 1위 유형 수) → 주목할 시장 두 곳(1위가 아닌 유형 중 가장 큰 시장, 1년 사이 순위가 뒤바뀐 시장)
        n1 = sum(cp1[c]["rank"] == 1 for c in CATS2)
        big = max((c for c in CATS2 if cp1[c]["rank"] > 1), key=lambda c: cp1[c]["na"])
        flips = [c for c in CATS2 if cp1[c]["judge"].endswith("가 역전")]
        b1 = cp1[big]; b1c = short_mgr(b1["comp"])
        g_true = [abs(b1["k"].iloc[i] - b1["r"].iloc[i]) for i in (0, -1)]
        g_disp = [abs(round(b1["k"].iloc[i], 1) - round(b1["r"].iloc[i], 1)) for i in (0, -1)]
        verb = {"확대": "벌어졌습니다", "축소": "좁혀졌습니다", "유지": "거의 그대로입니다"}.get(b1["judge"].split()[-1], "변했습니다")
        # %p는 실제 격차의 반올림값이 화면 숫자끼리 뺀 값과 같을 때만 씀 (다르면 숫자 없이)
        gtxt = (f"1년간 {g_true[0]:.1f}%p → {g_true[1]:.1f}%p로 {verb}" if all(f"{t:.1f}" == f"{d:.1f}" for t, d in zip(g_true, g_disp)) else f"1년 전보다 {verb}")
        items = [f"<li><b>{big}</b>은 KODEX가 1위가 아닌 유형 중 가장 큰 시장입니다({b1['na'] / 1e12:.1f}조). KODEX와 {b1c}의 격차는 {gtxt}.</li>"]
        for c in flips:
            f1 = cp1[c]; fc = short_mgr(f1["comp"])
            old_lead, now_lead = ("KODEX", fc) if f1["k"].iloc[0] > f1["r"].iloc[0] else (fc, "KODEX")
            items.append(f"<li><b>{c}</b>는 1년 전 {old_lead} 쪽이 앞섰지만, {f1['since']:%Y.%m} 말부터 {now_lead} 쪽이 선두를 유지하고 있습니다.</li>")
        with st.container(border=True, key="card34"):
            st.markdown(f"<p class='rh'>{MM_END:%Y.%m} 말 KODEX는 <span class='hl'>11개 유형 중 {n1}개에서 순자산 1위</span>입니다</p>"
                        f"<div class='rb'><ul style='margin:0; padding-left:20px'>{''.join(items)}</ul></div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1.7])
        with c1, st.container(border=True, key="card16"):
            head("유형별 순자산과 상위 3개 운용사", f"{meta['asof']} 기준 · 조 원 · 유형마다 순자산 상위 3개사 + 그 외 · 막대 끝 숫자는 유형 전체 순자산")
            fig = go.Figure(); shown = set()
            for lab in order:  # 유형마다 실제 순위대로 쌓음 (회사 색은 고정)
                for m, v in top3(lab):
                    nm = "그 외" if m == "그 외" else short_mgr(m)
                    fig.add_bar(y=["파킹형" if lab == PARK else lab], x=[v / 1e12], orientation="h", name=nm, marker_color=COLOR2.get(m, "#5b6b80"),
                                showlegend=False,
                                marker_line=dict(color="#fff", width=1), customdata=[[v / top3_tot(lab) * 100]],
                                hovertemplate=f"<b>{nm}</b> " + "%{x:.1f}조 · %{customdata[0]:.1f}%<extra></extra>")
                    shown.add(m)
            fig.add_scatter(y=["파킹형" if l == PARK else l for l in order], x=cat_tot.loc[order, "net_asset"] / 1e12, mode="text", showlegend=False, hoverinfo="skip",
                            text=[f"  {v / 1e12:.1f}조" for v in cat_tot.loc[order, "net_asset"]], textposition="middle right",
                            textfont=dict(size=12, color="#14213a"))
            fig.update_layout(barmode="stack", hovermode="closest", legend_traceorder="normal")
            fig.update_xaxes(range=[0, cat_tot["net_asset"].max() / 1e12 * 1.32], showgrid=True, gridcolor="#edf0f5")
            fig = style(fig, 395)
            fig.update_layout(margin=dict(t=8, b=8), hovermode="closest")  # 공통 스타일의 'x unified'를 덮어써 마우스 올린 조각 하나만 표시
            st.plotly_chart(fig, width=W)
            # 범례: 좁은 칸에서 plotly 범례가 한 줄에 하나씩 쌓여 HTML 한 줄로 표시 (회사 색은 모든 유형 공통)
            st.markdown("<div class='top3'>" + " · ".join(f"<span style='white-space:nowrap'><span style='color:{COLOR2[m]}'>■</span> {'그 외' if m == '그 외' else short_mgr(m)}</span>"
                                                         for m in [x for x in MGR_ORDER if x in shown] + ["그 외"]) + "</div>", unsafe_allow_html=True)
        with c2, st.container(border=True, key="card18"):
            d0, d1 = cp1[CATS2[0]]["d0"], cp1[CATS2[0]]["d1"]
            head("11개 유형 경쟁 현황 · 최근 1년", f"월말 순자산 점유율 {d0:%Y.%m.%d} → {d1:%Y.%m.%d} · 최대 경쟁사는 {d1:%Y.%m} 말 기준 삼성 외 개별 운용사",
                 tip=[("순위", "2026.11 말 KODEX(삼성자산운용)의 유형 안 순자산 순위. '기타'로 묶지 않은 개별 운용사 전체 기준. 파란 칸 = KODEX 1위"),
                      ("최대 경쟁사", "'기타'로 묶지 않은 개별 운용사 중 2026.11 말 순자산이 가장 큰 곳(삼성자산운용 제외)이고, 1년 전에도 같은 회사를 봅니다."),
                      ("1년간 격차", "13개 월말 모두 한쪽이 앞섰으면 '우위 확대·축소·유지'. 1년 전과 지금 앞선 쪽이 다르면 '경쟁사가 역전'(또는 'KODEX가 역전'), 중간에만 뒤집혔다 돌아왔으면 '기간 중 역전'")])
            tb = pd.DataFrame({"유형": CATS2,
                               "시장(조)": [round(cp1[c]["na"] / 1e12, 1) for c in CATS2],
                               "순위": [f"{cp1[c]['rank']}위" for c in CATS2],
                               "KODEX(%)": [f"{cp1[c]['k'].iloc[0]:.1f} → {cp1[c]['k'].iloc[-1]:.1f}" for c in CATS2],
                               "최대 경쟁사": [short_mgr(cp1[c]["comp"]) for c in CATS2],
                               "경쟁사(%)": [f"{cp1[c]['r'].iloc[0]:.1f} → {cp1[c]['r'].iloc[-1]:.1f}" for c in CATS2],
                               "1년간 격차": [cp1[c]["judge"] for c in CATS2]})
            cw = {"유형": 106, "시장(조)": 58, "순위": 44, "KODEX(%)": 84, "최대 경쟁사": 110, "경쟁사(%)": 84, "1년간 격차": 114}  # 열 폭 고정(합 600px, 1366px 화면 표 칸 안쪽 602px)
            sty = tb.style.format(precision=1).map(lambda v: "background-color: #e6f0fc; color: #1d4f91; font-weight: 700" if v == "1위" else "", subset=["순위"])  # KODEX 1위 칸만 연한 파란 배경
            st.dataframe(sty, hide_index=True, width=W, height=(len(tb) + 1) * 35 + 3,
                         column_config={k: st.column_config.Column(width=v) for k, v in cw.items()})
            note("유형은 종목명·기초지수 규칙으로 나눈 참고용 분류(sql/20_classify.sql). 파킹형만 종목 단위로 검수. 단기자금은 파킹형(머니마켓·CD·KOFR)과 단기채로 나눠 표시. "
                 "2026.12.10 분류 보완(제출 보고서 이후): AI·전력 인프라 주식 ETF가 리츠·인프라로, 미국고배당 주식 ETF가 채권으로 잡히던 규칙 등을 고쳐 54종목 재분류 "
                 "(해외주식 108.5조 → 110.1조, 리츠·인프라 4.9조 → 2.3조, 파킹형은 변화 없음). 통화선물 3종(약 0.1조)은 비교에서 제외")

    def _trend():
        st.markdown('<div class="sec">유형별 1년 추이 <span class="secsub">상위 3개사와 그 외의 월말 점유율 · 유형을 고르면 차트가 바뀜</span></div>', unsafe_allow_html=True)
        with st.container(border=True, key="card33"):
            ta, tb_ = st.columns([4, 1])  # 제목은 왼쪽, 유형 선택은 같은 줄 오른쪽
            with tb_:
                c = st.selectbox("살펴볼 유형", CATS2, index=CATS2.index(st.session_state.get("cat2", OV)) if st.session_state.get("cat2", OV) in CATS2 else 0, key="cat2_sel", label_visibility="collapsed")
            st.session_state.cat2 = c
            x = cp1[c]; comp = short_mgr(x["comp"])
            # 2026.11 말 상위 3개사(순위 기준 고정) + 그 외의 월말 점유율. KODEX·최대 경쟁사는 항상 상위 3개사 안에 있음
            t3 = top3(PARK if c == "파킹형" else c); m3 = [m for m, _ in t3 if m != "그 외"]
            shm = _mm[_mm["cat"] == c].pivot_table(index="dd", columns="manager", values="net_asset", aggfunc="sum").fillna(0)
            shm = shm.div(shm.sum(axis=1), axis=0) * 100
            lines = {m: shm[m] for m in m3}; lines["그 외"] = 100 - shm[m3].sum(axis=1)
            with ta:
                head(f"{c} 상위 3개사 월말 점유율", f"{x['d0']:%Y.%m.%d} → {x['d1']:%Y.%m.%d} · 회사는 {MM_END:%Y.%m} 말 순위 기준, 1년 전까지 같은 회사로 추적",
                     tip=[("유형 선택", "오른쪽 선택 상자에서 11개 유형 중 하나를 고르면 차트와 해설이 그 유형으로 바뀝니다.")])
            st.markdown(f"<div class='top3'><b>{MM_END:%Y.%m.%d} 점유율</b> · " + " · ".join(
                f"<span style='white-space:nowrap'><span style='color:{COLOR2.get(m, '#5b6b80')}'>■</span> {'그 외' if m == '그 외' else short_mgr(m)} {ser.iloc[-1]:.1f}%</span>"
                for m, ser in lines.items()) + "</div>", unsafe_allow_html=True)
            fig = go.Figure(); labs_l, labs_r = [], []
            for m, ser in lines.items():
                main = m in ("삼성자산운용", x["comp"])  # KODEX·최대 경쟁사는 굵게, 3위·그 외는 얇게
                nm = "그 외" if m == "그 외" else short_mgr(m)
                fig.add_scatter(x=ser.index, y=ser.values, name=nm, mode="lines+markers" if main else "lines", showlegend=False,
                                line=dict(color=COLOR2.get(m, "#5b6b80"), width=2.6 if main else 1.6, dash="dot" if m == "그 외" else "solid"),
                                marker=dict(size=7), hovertemplate="%{y:.1f}%<extra>" + nm + "</extra>")
                if main:
                    labs_l.append((ser.index[0], ser.iloc[0], 12, "#14213a"))
                labs_r.append((ser.index[-1], ser.iloc[-1], 12 if main else 11, "#14213a" if main else "#5b6b80"))
            allv = pd.concat(lines.values())
            y_lo, y_hi = max(0, allv.min() - 6), min(100, allv.max() + 6)
            gap = (y_hi - y_lo) * 0.06  # 끝 숫자끼리 겹치지 않게 최소 간격(차트 높이의 6%)만큼 위아래로 벌림
            for labs, xa, xs in ((labs_l, "right", -6), (labs_r, "left", 6)):
                labs.sort(key=lambda t: t[1]); placed = []
                for xi, yi, sz, col in labs:
                    yp = max(yi, placed[-1] + gap) if placed else yi
                    placed.append(yp)
                    fig.add_annotation(x=xi, y=yp, text=f"{yi:.1f}%", showarrow=False, xanchor=xa, xshift=xs, font=dict(size=sz, color=col))
            fig.update_yaxes(title="점유율 (%)", range=[y_lo, y_hi])
            fig.update_xaxes(tickformat="%y.%m", range=[f"{pd.Timestamp(x['d0']) - pd.Timedelta(days=25):%Y-%m-%d}", f"{pd.Timestamp(x['d1']) + pd.Timedelta(days=28):%Y-%m-%d}"])
            fig = style(fig, 360)
            fig.update_layout(hovermode="x unified", margin=dict(t=10))  # 범례는 위 한 줄이 대신하므로 위 여백을 줄임
            st.plotly_chart(fig, width=W)
            third = [m for m in m3 if m not in ("삼성자산운용", x["comp"])]
            k0, k1, r0, r1 = x["k"].iloc[0], x["k"].iloc[-1], x["r"].iloc[0], x["r"].iloc[-1]
            if x["ahead"] in (0, x["n"]):
                lead = "KODEX" if x["ahead"] else comp
                chg = {"확대": "1년 전보다 벌어졌습니다", "축소": "1년 전보다 좁혀졌습니다", "유지": "1년 전과 거의 같습니다"}[x["judge"].split()[-1]]
                tail = f"{x['n']}개 월말 모두 {lead} 쪽이 앞섰고, 두 회사의 격차는 {chg}."
            else:
                now_lead = "KODEX" if x["k"].iloc[-1] > x["r"].iloc[-1] else comp
                if x["judge"].endswith("가 역전"):
                    # 선두가 같은 월말끼리 묶은 구간: 첫 구간(1년 전 선두) → 중간 구간들 → 마지막 구간(지금 선두)
                    lead = (x["k"] > x["r"]).map({True: "KODEX", False: comp})
                    runs = [(g.index[0], g.index[-1], g.iloc[0]) for _, g in lead.groupby((lead != lead.shift()).cumsum())]
                    def _span(a, b):
                        return f"{a:%Y.%m} 말" if a == b else (f"{a:%Y.%m}~{b:%m} 말" if a.year == b.year else f"{a:%Y.%m}~{b:%Y.%m} 말")
                    mid = ", ".join(f"{_span(a, b)}에는 {w}" for a, b, w in runs[1:-1])
                    tail = (f"1년 전에는 {runs[0][2]} 쪽이 앞섰지만 " + (f"{mid} 쪽이 앞섰고, " if mid else "")
                            + f"{runs[-1][0]:%Y.%m} 말부터 {runs[-1][2]} 쪽이 앞서고 있습니다({x['n']}개 월말 중 KODEX가 앞선 달 {x['ahead']}개).")
                else:
                    tail = f"1년 전과 지금 모두 {now_lead} 쪽이 앞서지만, 중간에 앞선 쪽이 바뀐 달이 있었습니다({x['n']}개 월말 중 KODEX가 앞선 달 {x['ahead']}개)."
            t3s = (f" {m3.index(third[0]) + 1}위 {short_mgr(third[0])} 점유율은 {lines[third[0]].iloc[0]:.1f}% → {lines[third[0]].iloc[-1]:.1f}%입니다." if third else "")
            insight(f"<b>{c}</b>에서 KODEX 점유율은 {k0:.1f}% → {k1:.1f}%, 최대 경쟁사 {comp} 점유율은 {r0:.1f}% → {r1:.1f}%입니다. {tail}{t3s}")
        if c == OV:
            _case()

    def _case():
        # ── 해외주식 사례: 테마별 KODEX·TIGER 순자산 점유율 격차 (격차 = TIGER − KODEX, %p) ──
        g = appx["gap"]; d0, d1 = g["dd"].min(), g["dd"].max()
        t0, t1 = (g[g["dd"] == d].set_index("theme") for d in (d0, d1))
        t0 = t0.reindex(t1.index).fillna(0)
        gap0, gap1 = (t0["tiger"] - t0["kodex"]) / t0["total"] * 100, (t1["tiger"] - t1["kodex"]) / t1["total"] * 100
        w0, w1 = t0["total"] / t0["total"].sum(), t1["total"] / t1["total"].sum()
        # ①과 같은 중간점 분해: 전체 격차 변화 = Σ 경쟁 효과(테마 안 격차 변화 × 평균 테마 비중) + Σ 비중 효과(테마 비중 변화 × 평균 테마 안 격차)
        within, mix = (gap1 - gap0) * (w0 + w1) / 2, (w1 - w0) * (gap0 + gap1) / 2
        G0 = (t0["tiger"].sum() - t0["kodex"].sum()) / t0["total"].sum() * 100
        G1 = (t1["tiger"].sum() - t1["kodex"].sum()) / t1["total"].sum() * 100
        # 화면에 쓰는 격차는 반올림한 점유율끼리 뺀 값(표의 KODEX·TIGER 칸, 위 추이 차트 숫자와 맞춤). 영향(분해)은 반올림 전 값
        def _dg(t, k):
            return round(round(t, 1) - round(k, 1), 1)
        D0 = _dg(t0["tiger"].sum() / t0["total"].sum() * 100, t0["kodex"].sum() / t0["total"].sum() * 100)
        D1 = _dg(t1["tiger"].sum() / t1["total"].sum() * 100, t1["kodex"].sum() / t1["total"].sum() * 100)
        dgap0 = pd.Series({t: _dg(t0.loc[t, "tiger"] / t0.loc[t, "total"] * 100, t0.loc[t, "kodex"] / t0.loc[t, "total"] * 100) for t in t1.index})
        dgap1 = pd.Series({t: _dg(t1.loc[t, "tiger"] / t1.loc[t, "total"] * 100, t1.loc[t, "kodex"] / t1.loc[t, "total"] * 100) for t in t1.index})
        order = t1["total"].sort_values(ascending=False).index
        top = order[0]
        narrow = within[within < 0].sort_values().index[:2]
        fl = appx["theme"].set_index(["theme", "mgr"])["flow_12m"]
        st.markdown(f'<div class="sec">해외주식 사례 <span class="secsub">테마별 KODEX·TIGER 순자산 점유율 격차 · {d0:%Y.%m.%d} → {d1:%Y.%m.%d}</span></div>', unsafe_allow_html=True)
        with st.container(border=True, key="card20"):
            head("테마별 KODEX와 TIGER의 격차", f"테마 안 순자산 점유율 {d0:%Y.%m.%d} → {d1:%Y.%m.%d} · 격차 = 앞선 회사 점유율 − 뒤진 회사 점유율(%p) · 시장은 {d1:%Y.%m.%d} 순자산(조 원)",
                 tip=[("전체 격차에 준 영향", f"해외주식 전체에서 TIGER 점유율 − KODEX 점유율({D0:.1f}%p → {D1:.1f}%p)이 그 테마 안 두 회사 격차 변화 때문에 얼마나 움직였는지(경쟁 효과). 테마 안 격차 변화(TIGER − KODEX) × 두 시점 평균 테마 비중. +는 전체 격차를 벌려 TIGER에 유리, −는 좁혀 KODEX에 유리. 큰 테마일수록 같은 격차 변화도 영향이 큼"),
                      ("비중 효과", "테마 비중 변화 × 두 시점 평균 테마 안 격차. TIGER가 크게 앞선 테마가 커지면 +, 작아지면 −. 경쟁 효과와 합하면 전체 격차 변화와 정확히 같음(①의 유형 안·시장 구성 효과와 같은 방식)"),
                      ("반올림", "격차는 화면에 보이는 점유율(소수 첫째 자리)끼리 뺀 값. 영향과 아래 합계는 반올림 전 값으로 계산해 격차 숫자끼리 뺀 값과 조금 다를 수 있음"),
                      ("테마 분류", "종목명 규칙. S&P500·나스닥100은 지수 추종 상품만(환헤지·선물·액티브·ESG 포함), 배당·동일가중·섹터·스타일·버퍼 등 전략 상품은 각 테마나 기타 해외로 분류. 모든 상품은 한 테마에만 들어감")])
            insight(f"해외주식 전체에서 TIGER와 KODEX의 격차는 <b>{D0:.1f}%p → {D1:.1f}%p</b>로 좁혀졌지만, "
                    f"가장 큰 {top} 지수 상품에서는 <b>{dgap0[top]:.1f}%p → {dgap1[top]:.1f}%p</b>로 벌어졌습니다. "
                    f"테마 안 격차 축소로 전체 격차를 가장 많이 줄인 테마는 " + "과 ".join(f"{t}({within[t]:+.2f}%p)" for t in narrow) + "입니다.")
            ks0, ks1 = t0["kodex"] / t0["total"] * 100, t1["kodex"] / t1["total"] * 100
            ts0, ts1 = t0["tiger"] / t0["total"] * 100, t1["tiger"] / t1["total"] * 100

            def _gap(t):
                """앞선 회사와 격차를 글로: 'TIGER 우위 19.7 → 23.9 확대', 앞선 쪽이 바뀌면 'TIGER 6.1 → KODEX 2.7 역전'"""
                a, b = dgap0[t], dgap1[t]  # TIGER − KODEX (화면 점유율 기준)
                if (a > 0) != (b > 0):
                    return f"{'TIGER' if a > 0 else 'KODEX'} {abs(a):.1f} → {'TIGER' if b > 0 else 'KODEX'} {abs(b):.1f} 역전"
                lead = "TIGER" if b > 0 else "KODEX"
                return f"{lead} 우위 {abs(a):.1f} → {abs(b):.1f} {'확대' if abs(b) > abs(a) else '축소'}"
            tb = pd.DataFrame({"테마": [f"{t} 지수" if t in ("S&P500", "나스닥100") else t for t in order],
                               "시장(조)": [f"{t1.loc[t, 'total'] / 1e12:.1f}" for t in order],
                               "KODEX(%)": [f"{ks0[t]:.1f} → {ks1[t]:.1f}" for t in order],
                               "TIGER(%)": [f"{ts0[t]:.1f} → {ts1[t]:.1f}" for t in order],
                               "앞선 회사와 격차(%p)": [_gap(t) for t in order],
                               "해외주식 전체 격차에 준 영향(%p)": [f"{within[t]:+.2f} ({'TIGER에 유리' if within[t] > 0 else 'KODEX에 유리'})" for t in order]})
            cw = {"테마": 118, "시장(조)": 62, "KODEX(%)": 100, "TIGER(%)": 100, "앞선 회사와 격차(%p)": 200, "해외주식 전체 격차에 준 영향(%p)": 230}
            st.dataframe(tb, hide_index=True, width=W, height=(len(tb) + 1) * 35 + 3,
                         column_config={k: st.column_config.Column(width=v) for k, v in cw.items()})
            st.markdown(f"<div class='usual'>해외주식 전체 격차 변화 <b>{G1 - G0:+.2f}%p</b> = 테마별 영향 합 {within.sum():+.2f}%p + 테마 비중 효과 {mix.sum():+.2f}%p(테마 크기가 바뀌어 생긴 몫)</div>", unsafe_allow_html=True)
            note(f"같은 기간({d0 + pd.Timedelta(days=3):%Y.%m}~{d1:%Y.%m}) {top} 지수 상품의 추정 순유입은 TIGER {fl[(top, '미래에셋자산운용')] / 1e12:.1f}조 원, "
                 f"KODEX {fl[(top, '삼성자산운용')] / 1e12:.1f}조 원입니다. 순유입은 설정·환매 합계라 한 회사 고객이 다른 회사로 옮겨 갔다는 뜻은 아닙니다. "
                 "점유율이 어느 운용사로 이동했는지, 격차의 원인(보수·상장 시점·연금 계좌 편입 등)은 이 표로 판단하지 않고 다음 조사 항목으로 둡니다")


    _overview()
    _trend()
    note("운영안(입사 후): 분기마다 이 화면을 새 기준일로 갱신해, 유형별 KODEX 순위와 최대 경쟁사와의 최근 1년 점유율 변화를 점검하고 더 조사할 시장을 고릅니다. 현재 화면은 2026.11.30 기준입니다")

# ── ③ 데이터·SQL·검증 ──
if page == NAV[2]:
    with st.container(border=True, key="card13"):
        head("파킹형 ETF에 매달 얼마가 들어왔을까?", "2026년 운용사별 월간 추정 순유입액을 집계하는 SQL")
        st.markdown(f"원천 데이터의 **한 행은 ETF 한 종목의 하루 기록**입니다. 예를 들어 11월 26일 KODEX 머니마켓액티브의 "
                    f"상장좌수와 좌당 순자산가치가 한 행에 담깁니다. 국내 상장 ETF의 이런 기록이 {meta['daily_rows']:,}건입니다.")
        st.markdown("**전체 종목을 계산한 뒤 파킹형을 골랐을 때는 6.08초, 파킹형을 먼저 고르고 계산했을 때는 0.084초**가 걸렸습니다.")
        st.markdown("""
| 월간 집계 방법 | 조회 시간 |
|---|---:|
| 전체 ETF의 좌수가 전 거래일보다 얼마나 변했는지 계산한 뒤 파킹형만 골랐습니다. | 6,076ms |
| 파킹형 상품과 필요한 날짜부터 골랐습니다. 첫 거래일의 변화를 계산할 수 있게 직전 기간도 포함했습니다. | **84ms** |
| 종목과 날짜를 기준으로 좌수와 가격을 바로 찾을 수 있도록 인덱스를 추가했습니다. | 22ms |
| 반복해서 쓰는 일별 추정 순유입액을 미리 저장하고 조회할 때는 월별로 더했습니다. | 6.6ms |
""")
        note("같은 자료로 네 방법의 월별 집계 결과를 대조했습니다. 시간은 각 방법을 5회 측정한 중앙값이며, 마지막 조회 시간에는 일별 집계표를 만드는 시간이 빠져 있습니다.")
    with st.container(border=True, key="card26"):
        head("한 번에 실행하는 주간 데이터 갱신")
        st.markdown("담당자가 `python src/update_weekly.py`를 실행하면, 코드가 시세와 투자자별 자료의 마지막 적재일을 각각 확인합니다. "
                    "새 구간을 수집·적재하고, 신규 ETF 유형 분류와 일별 순유입 집계표 갱신을 거쳐 **앱이 읽는 파일**을 만듭니다.")
        note("시세 수집 단계에서는 한국은행 금리도 갱신합니다. 공개 앱에는 생성한 파일을 저장소에 반영한 뒤 적용됩니다.")
    with st.container(border=True, key="card12"):
        head("검증 사례 · 왜 11월 25일과 26일을 함께 볼까?")
        st.markdown("KODEX 머니마켓액티브의 **순자산은 11월 25일에 5,187억 원** 줄었습니다. **상장좌수 감소는 26일** 기록에 잡혔습니다. "
                    "줄어든 좌수를 26일 가격으로 환산하면 약 5,201억 원입니다. "
                    "그래서 ‘국내 ETF 주간 점검’ 화면에는 26일을 ‘상장좌수 반영일’로 표시하고, 경위를 확인할 때 두 거래일을 함께 봅니다.")
        with st.expander("원천 데이터와 검증 방법"):
            st.markdown("""
| 자료 | 출처 | 분석에서 확인한 것 |
|---|---|---|
| ETF 일별 시세·좌수·순자산 | KRX OPEN API | 시장 점유율과 상품별 추정 순유입액 |
| 파킹형 28종목 투자자별 순매수 | KRX 정보데이터시스템 | 거래소에서 개인이 순매수했는지 |
| 기준금리·CD·KOFR 등 | 한국은행 ECOS | 금리 국면별 자금 흐름 |
| 상품명·상품군 검색 추이 | 네이버 데이터랩 | 고객 대상 설명 실험에 쓸 검색어 |
""")
            st.markdown("검증 스크립트는 DB에서 핵심 수치를 다시 계산해 제출물과 대조합니다. 주차별로는 전체 순자산이 원천 합계와 맞는지, "
                        "유형별 효과와 시장 구성 효과를 더하면 실제 점유율 변화와 일치하는지 확인합니다.")
    with st.container(border=True, key="card27"):
        head("파킹형 점검 알림 기준 검증", f"알림 뒤 4주간 파킹형 KODEX 점유율 변화 · {wk_all.index[0]:%Y.%m.%d}~{wk_all.index[-1]:%Y.%m.%d} 주간 자료",
             tip=[("계산", "매주 4주 전 대비 파킹형 KODEX 점유율이 기준 이상 떨어졌으면 알림. 그 주부터 4주 뒤까지의 점유율 변화를 봅니다. 마지막 4주는 이후 자료가 없어 제외합니다."),
                  ("주의", "전체 기간 자료로 사후 계산한 값이고 연속 구간이 몇 건뿐이라 표본이 작습니다.")])
        bt_rows = []
        for th in (0.5, 1.0, 1.5, 2.0):
            r = alert_backtest(th)
            bt_rows.append({"기준(4주 하락)": f"{th:.1f}%p" + (" (현재)" if th == abs(ALERT_DROP) else ""), "알림 주": r["n_on"], "연속 구간": r["n_ep"],
                            "이후 4주 더 하락": f"{r['down']}/{r['n_f']}" if r["n_f"] else "-",
                            "이후 4주 평균 변화(%p)": f"{r['avg']:+.2f}" if r["n_f"] else "-",
                            "알림 없던 주: 더 하락": f"{r['down_off']}/{r['n_off']}", "알림 없던 주 평균(%p)": f"{r['avg_off']:+.2f}"})
        st.dataframe(pd.DataFrame(bt_rows), hide_index=True, width=W)
        note(f"현재 기준(1%p)으로 알림이 켜진 뒤 4주간 점유율이 더 떨어진 경우는 {BT['n_f']}번 중 {BT['down']}번(평균 {BT['avg']:+.2f}%p)이고, "
             f"알림이 없던 주는 {BT['n_off']}번 중 {BT['down_off']}번(평균 {BT['avg_off']:+.2f}%p)이었습니다. 큰 하락 뒤에는 일부 되돌아오는 경우가 많아, "
             "알림은 추가 하락 예측이 아니라 '이번 주 하락이 어디서 났는지 확인할 때'를 알려주는 용도로 씁니다. 어느 기준에서도 알림 뒤 추가 하락 비율이 알림 없던 주보다 낮아 예측력으로 기준을 고를 수는 없고, 1%p는 연속 구간 기준 "
             f"{BT['n_ep']}건(약 {len(wk_all) // max(BT['n_ep'], 1)}주에 한 번)으로 매주 확인 업무가 감당할 수 있는 빈도라 유지했습니다.")

    with st.expander("계산 기준과 해석할 때 주의할 점"):
        st.markdown(f"""
- **추정 순유입액(억 원) = 상장좌수 변화 × NAV.** 순자산 증가에서 가격 효과를 분리하고, 상장일 좌수(시드·LP 초기 설정분)는 제외. 하루 단위로 설정·환매가 상계된 순액. 날짜는 KRX 상장좌수 반영일 기준. 파킹형은 순자산이 상장좌수보다 하루 먼저 움직임(2025.06~ 상장좌수 변화일 4,266건 중 4,250건(99.6%)에서 그날 순자산 = 다음 날 상장좌수 × NAV, 오차 0.3% 이내) → 하루 단위 날짜는 전 거래일 순자산 변화와 함께 보고, 월·4주 같은 기간 경계에서는 반영일 차이로 추정 합계가 달라질 수 있음
- **점유율 변화 분해(%p).** 전체 KODEX 점유율 변화 = Σ 유형 안 효과(두 시점 평균 유형 비중 × 유형 안 KODEX 점유율 변화) + Σ 시장 구성 효과(유형 비중 변화 × 두 시점 평균 유형 안 KODEX 점유율). 중간점 분해라 반올림 전 합이 전체 변화와 정확히 같음({len(WEEKS) - 4}개 주차 모두 검산)
- **기여(%p)와 추정 순유입액(억 원)은 다른 값.** 기여는 점유율이 얼마나 움직였는지, 추정 순유입액은 돈이 얼마나 들어오고 나갔는지를 잼. 주식형처럼 가격이 크게 움직이는 유형은 상품 간 가격 차이도 점유율에 섞임
- **주(週)** 월요일 시작, 주말 = 그 주 마지막 거래일. 4주 비교 = 4주 전 주말 → 기준 주 주말, 추정 순유입액은 그 사이 4주 합. 가장 최근 주는 진행 중인 주라 그날까지의 값
- **자동 해석 규칙** 유형 안 KODEX 점유율이 떨어졌을 때 KODEX 추정 순유입액이 음수면 'KODEX 상품에서 돈이 빠짐', 0 이상이면 순자산 증감으로 나눠 '경쟁사가 더 빨리 큼'(둘 다 늘었는데 경쟁사가 더 빨리), 'KODEX·경쟁사 순자산이 모두 줄었고 KODEX 감소율이 더 큼', 'KODEX 순자산은 줄고 경쟁사는 늘었음'으로 표시
- 전체 ETF를 종목명·기초지수 규칙으로 11개 유형으로 분류(단기자금은 파킹형·단기채로 나눠 표시, 통화선물 3종 약 0.1조는 유형 비교에서 제외), 브랜드 변경(KBSTAR→RISE 등)은 운용사 매핑 테이블로 처리
- **분류 보완(2026.12.10, 제출 보고서 이후)** 짧은 키워드가 다른 단어 안에 걸리던 규칙('인프라'→AI·전력 인프라 주식, '국고'→미국고배당, '채'→금채굴)과 어떤 규칙에도 안 걸려 국내주식으로 떨어지던 종목(유로스탁스50·금·은 액티브 등)을 고쳐 54종목 재분류. 리츠·인프라 4.9조 → 2.3조, 해외주식 108.5조 → 110.1조. 파킹형(세부유형 규칙)은 영향 없음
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
""")
        st.markdown("**‘파킹통장 비교’를 검색해 들어온 방문자에게 무엇부터 설명할까?** 같은 상품 정보를 한 그룹에는 ‘돈을 다시 쓸 시점’부터, "
                    "다른 그룹에는 ‘ETF 상품 소개’부터 보여줍니다. 방문자를 두 그룹에 무작위로 배정하고, 판매사 이동 버튼을 누른 방문자 비율을 비교합니다. "
                    "검색 근거와 상세 설계는 제출 보고서 3쪽에 있습니다.")
        note("위 표는 분석 결과가 아니라 제안입니다. 이 앱의 숫자는 모두 공개 데이터로 계산한 결과입니다")

st.markdown(f'<div class="foot">공개 데이터(KRX · 한국은행 ECOS · 네이버 데이터랩)를 가공한 개인 분석 프로젝트입니다 · '
            f'<a href="{GITHUB_URL}" target="_blank">GitHub</a></div>', unsafe_allow_html=True)
# 마지막으로 그린 화면 번호. 맨 끝에 두어야 다음 실행이 끝날 때까지 이전 값이 남아 위 CSS가 화면 전환 중임을 알 수 있음
st.markdown(f'<span class="pgmark" data-pg="{NAV.index(page) + 1}"></span>', unsafe_allow_html=True)
