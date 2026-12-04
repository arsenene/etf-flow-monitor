"""첫 번째 분석: 파킹형 ETF(머니마켓·CD금리·KOFR) 점유율, 순유입과 금리, 개인 장내 비중.
결과: report/fig1_share.png, fig2_flow_rate.png, fig3_retail_ratio.png
"""
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT  # noqa: E402
from q import query  # noqa: E402

OUT = ROOT / "report"
OUT.mkdir(exist_ok=True)

# 운용사 색은 고정 (순위와 무관하게 같은 회사 = 같은 색)
COLOR = {"삼성자산운용": "#257de0", "미래에셋자산운용": "#f47230", "KB자산운용": "#00b894", "기타": "#9c9c9c"}
LABEL = {"삼성자산운용": "삼성(KODEX)", "미래에셋자산운용": "미래에셋(TIGER)", "KB자산운용": "KB(RISE)", "기타": "기타 운용사"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
PARKING = "('머니마켓','CD금리','KOFR')"

plt.rcParams.update({
    "font.family": "Malgun Gothic", "axes.unicode_minus": False, "font.size": 10,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "figure.dpi": 150, "savefig.bbox": "tight",
})


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", color=INK, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def fig1_share():
    df = query(f"""
        SELECT month,
               CASE WHEN manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN manager ELSE '기타' END AS mgr,
               SUM(net_asset) AS na
        FROM v_monthly WHERE sub_category IN {PARKING} AND month >= '2022-06-01'
        GROUP BY 1, 2""")
    df["na"] = df["na"].astype(float)
    p = df.pivot(index="month", columns="mgr", values="na").fillna(0)
    share = p.div(p.sum(axis=1), axis=0) * 100
    share.index = pd.to_datetime(share.index)

    fig, ax = plt.subplots(figsize=(9, 4.2))
    nudge = {"KB자산운용": 6, "기타": -6}  # 끝점이 가까운 두 라벨 분리
    for mgr in COLOR:
        s = share[mgr]
        ax.plot(s.index, s.values, color=COLOR[mgr], lw=2)
        ax.annotate(f"{LABEL[mgr]} {s.iloc[-1]:.0f}%", (s.index[-1], s.iloc[-1]), xytext=(6, nudge.get(mgr, 0)),
                    textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.set_ylim(0, 100)
    ax.set_ylabel("순자산 점유율 (%)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%y.%m"))
    title(ax, "파킹형 ETF 순자산 점유율: 삼성 50%대 유지, KB 상승·미래에셋 하락",
          "머니마켓·CD금리·KOFR형 ETF 월말 순자산 기준")
    ax.legend([LABEL[m] for m in COLOR], loc="upper left", frameon=False, ncol=4, fontsize=9)
    fig.savefig(OUT / "fig1_share.png")
    plt.close(fig)
    return share


def fig2_flow_rate():
    flow = query(f"""SELECT month, SUM(net_flow)/1e8 AS flow FROM v_monthly
                     WHERE sub_category IN {PARKING} AND month >= '2022-01-01' GROUP BY 1 ORDER BY 1""")
    rate = query("""SELECT month, series, value FROM v_rate_monthly
                    WHERE series IN ('base_rate','cd91','dep_lt6m') AND month >= '2022-01-01'""")
    flow["month"] = pd.to_datetime(flow["month"])
    flow["flow"] = flow["flow"].astype(float) / 1e4  # 조 원
    rate["month"] = pd.to_datetime(rate["month"])
    rate["value"] = rate["value"].astype(float)

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, gridspec_kw={"height_ratios": [3, 2], "hspace": 0.15})
    colors = ["#e0464a" if v >= 0 else "#2f6fd6" for v in flow["flow"]]  # 국내 관례: 유입(+) 빨강, 유출(−) 파랑
    a1.bar(flow["month"], flow["flow"], width=22, color=colors)
    a1.axhline(0, color=AXIS, lw=0.8)
    a1.set_ylabel("월간 순유입 (조 원)")
    title(a1, "금리가 오르거나 높게 유지될 때 유입, 인하기에는 정체·유출",
          "위: 머니마켓·CD금리·KOFR형 월간 순유입 (상장좌수 변화 × NAV)  /  아래: 금리 월평균")
    jun = flow.loc[flow["month"] == pd.Timestamp("2026-06-01"), "flow"]
    if not jun.empty:
        a1.annotate("26.06 반기말 -3.9조", (pd.Timestamp("2026-06-01"), jun.iloc[0]), xytext=(-95, 4),
                    textcoords="offset points", fontsize=8, color=INK2)

    names = {"base_rate": ("기준금리", "#191919"), "cd91": ("CD 91일", "#257de0"), "dep_lt6m": ("정기예금 6개월 미만(신규)", "#f47230")}
    for s, (nm, c) in names.items():
        r = rate[rate["series"] == s].sort_values("month")
        a2.plot(r["month"], r["value"], color=c, lw=2 if s != "base_rate" else 1.5,
                ls="-" if s != "base_rate" else "--", label=nm)
    a2.set_ylabel("금리 (%)")
    a2.set_ylim(0.8, 4.6)
    a2.legend(loc="lower right", frameon=False, ncol=3, fontsize=9)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%y.%m"))

    for a in (a1, a2):  # 금리 인상기 음영
        for s, e in [("2022-01-01", "2023-01-31"), ("2026-07-01", "2026-11-30")]:
            a.axvspan(pd.Timestamp(s), pd.Timestamp(e), color="#f2a600", alpha=0.08, lw=0)
    a1.text(pd.Timestamp("2022-02-01"), a1.get_ylim()[1] * 0.92, "2022 인상기", fontsize=8, color=INK2)
    a1.text(pd.Timestamp("2026-04-20"), a1.get_ylim()[1] * 0.92, "2026 인상기", fontsize=8, color=INK2)
    fig.savefig(OUT / "fig2_flow_rate.png")
    plt.close(fig)
    return flow


def fig3_retail_ratio():
    """운용사별 상품 순유입과 개인 장내 순매수를 금액 그대로 나란히 비교 (파킹형 상장 28종목 전체).
    두 값의 차이로 환매·설정 주체를 추정하지 않는다: 개인 순매수는 거래소 매매, 순유입은 설정·환매를 잰다."""
    df = query(f"""
        WITH f AS (SELECT isu_cd, SUM(net_flow) AS flow FROM v_etf_flow_daily GROUP BY 1),
             i AS (SELECT isu_cd, SUM(net_val) FILTER (WHERE investor = '개인') AS ind FROM fact_etf_investor GROUP BY 1)
        SELECT CASE WHEN b.manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN b.manager ELSE '기타' END AS mgr,
               SUM(f.flow) AS flow, SUM(i.ind) AS ind
        FROM dim_etf e JOIN f USING (isu_cd) JOIN i USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
        WHERE e.sub_category IN {PARKING} AND e.last_seen = (SELECT MAX(bas_dd) FROM fact_etf_daily)
        GROUP BY 1""").set_index("mgr").astype(float).loc[list(COLOR)]
    amt = pd.DataFrame({"상품 순유입": df["flow"] / 1e12, "개인 장내 순매수": df["ind"] / 1e12})
    fig, ax = plt.subplots(figsize=(9, 3.2))
    x = range(len(amt)); w = 0.36
    cols = {"상품 순유입": "#1d2d50", "개인 장내 순매수": "#257de0"}
    for k, (name, c) in enumerate(cols.items()):
        xs = [i + (k - 0.5) * w for i in x]
        ax.bar(xs, amt[name], width=w - 0.02, color=c, label=name)
        for xi, v in zip(xs, amt[name]):
            ax.text(xi, v + 0.35, f"{v:.1f}조", ha="center", fontsize=9, color=INK)
    for i, m in enumerate(amt.index):
        r = df.loc[m, "ind"] / df.loc[m, "flow"] * 100
        ax.text(i, amt.loc[m, "상품 순유입"] + 2.6, f"개인 순매수 ÷ 순유입 {r:.0f}%", ha="center", fontsize=9, color=INK2)
    ax.set_xticks(list(x), [LABEL[m] for m in amt.index])
    ax.set_ylim(0, 28); ax.set_ylabel("상장 이후 누적 (조 원)")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    kb = df.loc["KB자산운용"]
    title(ax, f"KB(RISE)는 순유입 {kb['flow'] / 1e12:.1f}조 중 개인 장내 순매수가 {kb['ind'] / 1e12:.1f}조뿐",
          "파킹형 상장 28종목 전체, 상장일~2026.11.30 누적. 순유입 = 상장좌수 변화 × NAV, 개인 순매수 = 거래소 매수 - 매도")
    fig.savefig(OUT / "fig3_retail_ratio.png")
    plt.close(fig)
    return df


if __name__ == "__main__":
    share = fig1_share()
    flow = fig2_flow_rate()
    retail = fig3_retail_ratio()
    print("점유율(최근):", share.iloc[-1].round(1).to_dict())
    print("저장:", [p.name for p in sorted(OUT.glob("fig*.png"))])
