"""파킹형 ETF 자금 흐름 모니터 (Streamlit)

보고서 제안 ④ '장외 자금 점유율 주간 모니터링'을 화면으로 구현한 것.
데이터: KRX·한국은행 ECOS 공개 데이터를 가공한 집계값 (app/data/*.csv)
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
REPORT_URL = ""   # 배포 후 보고서 PDF 링크
GITHUB_URL = ""   # 배포 후 저장소 링크
W = "stretch"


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
    return monthly, weekly, rates, summ, em, meta, regimes, search


monthly, weekly, rates, summ, em, meta, regimes, search = load()


def pick(df, sub):
    return df if sub == "전체" else df[df["sub_category"] == sub]


def share_table(df, idx):
    p = df.groupby([idx, "mgr"])["net_asset"].sum().unstack().reindex(columns=MGRS).fillna(0)
    return p.div(p.sum(axis=1), axis=0) * 100


def style(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white",
                      legend=dict(orientation="h", y=1.08, x=0), hovermode="x unified",
                      font=dict(family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"))
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2")
    fig.update_yaxes(gridcolor="#e7e7e7", zeroline=True, zerolinecolor="#c2c2c2")
    return fig


# ── 헤더 ──
st.title("파킹형 ETF 자금 흐름 모니터")
st.caption(f"머니마켓·CD금리·KOFR형 ETF · 기준일 {meta['asof']} · 공개 데이터(KRX·한국은행 ECOS) 가공 집계 · "
           "보고서 「금리 인상기 파킹형 ETF 자금 흐름 분석과 KODEX 점유율 확대 방안」의 인터랙티브 버전")

t1, t2, t3, t4, t5 = st.tabs(["요약", "점유율 모니터링", "자금 흐름과 금리", "누가 넣나", "데이터와 방법"])

# ── 1. 요약 ──
with t1:
    last_m = monthly["month"].max()
    sh = share_table(monthly, "month")
    total_na = monthly.loc[monthly["month"] == last_m, "net_asset"].sum() / 1e12
    flow, ind = summ["flow"].sum(), summ["ind"].sum()
    wk = share_table(weekly, "week")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("파킹형 ETF 순자산", f"{total_na:.1f}조")
    c2.metric("삼성(KODEX) 점유율", f"{sh.iloc[-1]['삼성자산운용']:.1f}%",
              f"{wk.iloc[-1]['삼성자산운용'] - wk.iloc[-5]['삼성자산운용']:+.1f}%p (4주)")
    c3.metric("장외 설정 추정 비중", f"{(1 - ind / flow) * 100:.0f}%", f"개인 장내 {ind / flow * 100:.1f}%", delta_color="off")
    c4.metric("기준금리", f"{meta['base_rate']:.2f}%", f"CD 91일 {meta['cd91']:.2f}%", delta_color="off")

    st.subheader("핵심 발견")
    st.markdown(
        "1. **재인상기 수요는 잘 가져가지만, 정체기에 밀렸다.** 2026 재인상기 순유입 6.9조의 55%를 KODEX가 확보(점유율 이상). "
        "금리 정체기(2025.07~2026.07)에는 KODEX 순유출, KB가 순유입의 70%를 가져가며 점유율 10% → 13%\n"
        "2. **자금의 대부분은 장외로 들어오는 기관·법인 자금.** KODEX는 개인 자금의 64%를 가져가지만 장외 자금에서는 52%\n"
        "3. **KB는 장외 자금으로 성장.** 최저 수준 보수로 출시한 KOFR·CD형에서 점유율 상승. 다만 보수만으로는 설명되지 않음")
    st.subheader("제안")
    st.markdown(
        "- **장외 법인 자금 대응**: 유동성 소구, 자사 저보수 대안 안내, KOFR 보수 인하는 손익분기 검토 후 신중히\n"
        "- **분기말 이후 재예치 캠페인**: 분기말 유출 → 다음 달 재유입 패턴 활용\n"
        "- **파킹통장 수요 공략 개인 콘텐츠**: 파킹형 ETF 검색의 59배인 \"파킹통장\" 수요를 비교 콘텐츠·검색광고로 공략\n"
        "- **주간 모니터링**: 이 화면의 「점유율 모니터링」 탭")

# ── 2. 점유율 모니터링 ──
with t2:
    sub = st.radio("유형", SUBS, horizontal=True, key="sub2")
    m, w = pick(monthly, sub), pick(weekly, sub)
    sh = share_table(m, "month").loc["2022-06-01":]
    fig = go.Figure()
    for g in MGRS:
        fig.add_scatter(x=sh.index, y=sh[g], name=LABEL[g], line=dict(color=COLOR[g], width=2.4),
                        hovertemplate="%{y:.1f}%")
    fig.update_yaxes(title="순자산 점유율 (%)", range=[0, 100])
    st.plotly_chart(style(fig), width=W)

    st.subheader("최근 4주 변화")
    ws = share_table(w, "week")
    last4 = ws.iloc[-5:]
    tbl = pd.DataFrame({LABEL[g]: [f"{last4[g].iloc[-1]:.1f}%", f"{last4[g].iloc[-1] - last4[g].iloc[0]:+.1f}%p"] for g in MGRS},
                       index=["현재 점유율", "4주 변화"])
    st.dataframe(tbl, width=W)
    kb = last4["KB자산운용"].iloc[-1] - last4["KB자산운용"].iloc[0]
    if kb > 0.5:
        st.warning(f"KB(RISE) 점유율이 최근 4주간 {kb:+.1f}%p 상승했습니다. 해당 유형의 장외 설정 동향을 확인하세요.")
    else:
        st.info(f"KB(RISE) 점유율 4주 변화 {kb:+.1f}%p · 경보 기준(+0.5%p) 미만")

    wf = w.groupby(["week", "mgr"])["net_flow"].sum().unstack().reindex(columns=MGRS).fillna(0).iloc[-8:] / 1e8
    fig = go.Figure()
    for g in MGRS:
        fig.add_bar(x=wf.index, y=wf[g], name=LABEL[g], marker_color=COLOR[g], hovertemplate="%{y:,.0f}억")
    fig.update_layout(barmode="group", title="최근 8주 운용사별 주간 순유입 (억 원)")
    st.plotly_chart(style(fig, 320), width=W)

# ── 3. 자금 흐름과 금리 ──
with t3:
    c1, c2 = st.columns([1, 2])
    sub = c1.radio("유형", SUBS, horizontal=True, key="sub3")
    sel = c2.multiselect("금리 지표", list(RATE_NAME), default=["base_rate", "cd91", "dep_lt6m"], format_func=RATE_NAME.get)
    f = pick(monthly, sub).groupby("month")["net_flow"].sum() / 1e12
    r = rates.pivot(index="month", columns="series", values="value")
    k = (r["k200"].pct_change() * 100).reindex(f.index)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.45, 0.3, 0.25],
                        subplot_titles=("월간 순유입 (조 원, 상장좌수 변화 × NAV)", "금리 (%)", "코스피200 월 수익률 (%)"))
    fig.add_bar(x=f.index, y=f, marker_color=["#257de0" if v >= 0 else "#ec4647" for v in f], name="순유입",
                hovertemplate="%{y:.2f}조", row=1, col=1)
    palette = ["#191919", "#257de0", "#f47230", "#00b894", "#6a4ce2", "#9c9c9c"]
    for i, s in enumerate(sel):
        fig.add_scatter(x=r.index, y=r[s], name=RATE_NAME[s], line=dict(color=palette[i % 6], width=2),
                        hovertemplate="%{y:.2f}%", row=2, col=1)
    fig.add_bar(x=k.index, y=k, marker_color="#9c9c9c", name="코스피200", hovertemplate="%{y:.1f}%", row=3, col=1)
    st.plotly_chart(style(fig, 640), width=W)

    st.subheader("금리 국면별로 누가 가져갔나 (파킹형 전체)")
    rg = regimes.pivot_table(index=["ord", "name", "s", "e"], columns="mgr", values="net_flow", aggfunc="sum").reindex(columns=MGRS).fillna(0)
    tbl = pd.DataFrame({"국면": [i[1] for i in rg.index], "기간": [f"{i[2][:7]} ~ {i[3][:7]}" for i in rg.index],
                        "순유입(조)": (rg.sum(axis=1) / 1e12).round(1).values})
    for g in MGRS:
        tbl[LABEL[g] + " 몫"] = [f"{v / t * 100:.0f}%" if t > 0 else f"{v / 1e12:+.2f}조"
                                for v, t in zip(rg[g].values, rg.sum(axis=1).values)]
    st.dataframe(tbl, width=W, hide_index=True)
    st.caption("일 단위 집계, 국면 중 순유입 대비 몫. KB의 점유율 상승은 저금리 유지기에 집중(KODEX는 같은 기간 순유출), "
               "2026 재인상기에는 KODEX가 시작 점유율(52%) 이상을 확보")

    st.subheader("무엇이 자금을 움직이나 (월간 유입률과의 상관계수, 2023.01~)")
    na_prev = pick(monthly, sub).groupby("month")["net_asset"].sum().shift(1)
    d = pd.DataFrame({"flow_pct": pick(monthly, sub).groupby("month")["net_flow"].sum() / na_prev * 100}).join(r)
    d["spread"] = d["cd91"] - d["dep_lt6m"]
    d["k200_ret"] = d["k200"].pct_change() * 100
    d = d.loc["2023-01-01":]
    rows = {"기준금리 수준": "base_rate", "CD91 − 정기예금(6개월 미만)": "spread", "코스피200 월 수익률": "k200_ret"}
    corr = pd.DataFrame({name: [d["flow_pct"].corr(d[c].shift(l)) for l in range(4)] for name, c in rows.items()},
                        index=["당월", "1개월 후", "2개월 후", "3개월 후"]).T.round(2)
    st.dataframe(corr, width=W)
    st.caption("약 46개월 표본의 상관이므로 인과가 아닌 경향으로 해석. 예금 대비 스프레드는 약 3개월 시차로 유입을 선행하고, "
               "주식이 급락한 다음 달에 유입되는 경향(대기자금 성격)")

# ── 4. 누가 넣나 ──
with t4:
    g = summ.groupby("mgr")[["flow", "ind"]].sum().reindex(MGRS)
    g["off"] = g["flow"] - g["ind"]
    share = pd.DataFrame({"개인 장내 순매수": g["ind"] / g["ind"].sum() * 100,
                          "장외 설정 추정분 (기관·법인)": g["off"] / g["off"].sum() * 100})
    fig = go.Figure()
    for name, c in [("개인 장내 순매수", "#257de0"), ("장외 설정 추정분 (기관·법인)", "#9c9c9c")]:
        fig.add_bar(x=[LABEL[m] for m in share.index], y=share[name], name=name, marker_color=c,
                    text=[f"{v:.0f}%" for v in share[name]], textposition="outside", hovertemplate="%{y:.1f}%")
    fig.update_layout(barmode="group", title="시장 전체 대비 운용사별 몫 (상장일~기준일 누적)")
    fig.update_yaxes(range=[0, 75])
    st.plotly_chart(style(fig, 360), width=W)
    st.caption("장외분 = 순유입 − 개인 장내 순매수 (추정). 투자자별 데이터는 장내 매매 기준이며, '금융투자'(LP 물량)는 제외")

    st.subheader("고객 관심: 검색 데이터 (네이버 데이터랩)")
    c1, c2 = st.columns(2)
    b = search[search["query"] == "brand"].pivot(index="dt", columns="term", values="value").iloc[-52:]
    sos = b.sum() / b.sum().sum() * 100
    order = [("KODEX 파킹형", "삼성자산운용"), ("TIGER 파킹형", "미래에셋자산운용"), ("RISE 파킹형", "KB자산운용")]
    fig = go.Figure(go.Bar(x=[LABEL[m] for _, m in order], y=[sos[t] for t, _ in order],
                           marker_color=[COLOR[m] for _, m in order], text=[f"{sos[t]:.0f}%" for t, _ in order],
                           textposition="outside", hovertemplate="%{y:.1f}%"))
    fig.update_layout(title="파킹형 상품명 검색 점유율 (최근 52주)", showlegend=False)
    fig.update_yaxes(range=[0, 105])
    c1.plotly_chart(style(fig, 320), width=W)
    cat = search[search["query"] == "category"].pivot(index="dt", columns="term", values="value")
    ratio = (cat["파킹통장"].rolling(12).mean() / cat["파킹형 ETF"].rolling(12).mean()).dropna()
    fig = go.Figure(go.Scatter(x=ratio.index, y=ratio, line=dict(color="#257de0", width=2.4), hovertemplate="%{y:.0f}배"))
    fig.update_layout(title='"파킹통장" ÷ "파킹형 ETF" 검색 (12주 평균)')
    c2.plotly_chart(style(fig, 320), width=W)
    st.caption("검색 점유율(KODEX 92%)은 최근 1년 개인 장내 순매수 몫(95%)과 거의 일치. 파킹통장 검색은 파킹형 ETF의 수십 배로, "
               "2024년 이후 격차가 줄지 않아 공략 여지가 큼. 검색이 개인 순매수를 선행하는 관계는 확인되지 않음 (주간 상관 ±0.1 이하)")

    st.subheader("종목별 요약")
    view = pd.DataFrame({
        "종목": summ["isu_nm"], "운용사": summ["mgr"].map(LABEL), "유형": summ["sub_category"],
        "순자산(억)": (summ["net_asset"] / 1e8).round(0), "누적 순유입(억)": (summ["flow"] / 1e8).round(0),
        "개인 비중(%)": (summ["ind"] / summ["flow"] * 100).round(1), "총보수(%)": summ["fee_pct"],
        "일평균 거래대금(억)": (summ["trd_val"] / 1e8).round(0)})
    st.dataframe(view, width=W, hide_index=True, height=320)
    st.caption("총보수는 28종목 중 22종목 확인(funetf·언론, 2026.12.02), 합성 ETF의 스왑 비용 미포함. 빈칸은 미확인. 일평균 거래대금은 최근 12개월 평균")

    name = st.selectbox("종목 선택", summ["isu_nm"], index=0)
    code = summ.loc[summ["isu_nm"] == name, "isu_cd"].iloc[0]
    x = em[em["isu_cd"] == code].set_index("month")
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                        subplot_titles=("월간 순유입 (억 원)", "투자자별 장내 순매수 (억 원)"))
    fig.add_bar(x=x.index, y=x["net_flow"] / 1e8, marker_color="#257de0", name="순유입", hovertemplate="%{y:,.0f}억", row=1, col=1)
    for col, nm, c in [("ind", "개인", "#257de0"), ("corp", "기타법인", "#f47230"), ("frgn", "외국인", "#9c9c9c")]:
        fig.add_scatter(x=x.index, y=x[col] / 1e8, name=nm, line=dict(color=c, width=2), hovertemplate="%{y:,.0f}억", row=2, col=1)
    st.plotly_chart(style(fig, 520), width=W)

# ── 5. 데이터와 방법 ──
with t5:
    st.markdown(f"""
**데이터**
- KRX OPEN API ETF 일별매매정보 (전 종목, 2020.01~{meta['asof'][:7]}, {meta['daily_rows']:,}행) — 이 화면에는 가공된 집계값만 포함
- KRX 정보데이터시스템 투자자별 거래실적 (파킹형 상장 28종목 전체)
- 한국은행 ECOS 기준금리·CD·KOFR·MMF·CMA·예금은행 수신금리
- 네이버 데이터랩 검색어트렌드 (브랜드·상품군, 조회 내 상대 지수)

**방법**
- **순유입 = 상장좌수 변화 × NAV.** 순자산 증가에서 가격 효과를 분리하고, 상장일 좌수(시드·LP 초기 설정분)는 제외
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류, 브랜드 변경(KBSTAR→RISE 등)은 운용사 매핑 테이블로 처리
- KRX API가 휴장일에도 반환하는 행(107일, 82,768행)을 찾아 제거하고 거래일 수를 교차검증

**SQL 최적화** (126만 행, 운용사별 월간 순유입 쿼리, 결과값 일치 검증)

| 버전 | 방법 | 실행시간 |
|---|---|---|
| V0 | 순유입 뷰를 그대로 조회 | 6,076ms |
| V1 | 대상 종목·기간을 먼저 줄인 뒤 LAG 계산 | 84ms |
| V2 | V1 + 복합 인덱스 | 22ms |
| V3 | 일별 순유입 사전 계산 마트 | 6.6ms |

**한계** 투자자별 데이터는 장내 매매 기준이라 장외 설정 자금의 주체는 추정. 상관분석은 인과가 아닌 경향.
""")
    links = [f"[분석 보고서 PDF]({REPORT_URL})" if REPORT_URL else "", f"[GitHub 저장소]({GITHUB_URL})" if GITHUB_URL else ""]
    if any(links):
        st.markdown(" · ".join(l for l in links if l))
