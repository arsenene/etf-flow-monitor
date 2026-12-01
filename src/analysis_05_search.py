"""검색 관심(네이버 데이터랩) 분석: 고객 관심 단계의 지표.

1) 검색 점유율 vs 자금 점유율 (KODEX·TIGER·RISE 파킹형 상품명 검색, 최근 52주)
2) 상품군 인지도 격차: '파킹통장' 대비 '파킹형 ETF' 검색 (연도별)
3) 관심이 자금을 선행하는가: KODEX 상품명 검색 vs KODEX 파킹형 개인 장내 순매수 (주간, 시차 0~4주)
4) 금리 인상 시 관심 반응: 인상일 전후 2주 vs 직전 4주 평균 (일간)
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q import query  # noqa: E402

pd.set_option("display.width", 200)
S = query("SELECT query, freq, term, dt, value FROM fact_search")
S["dt"] = pd.to_datetime(S["dt"]); S["value"] = S["value"].astype(float)
W = S[S["freq"] == "W"].pivot_table(index="dt", columns=["query", "term"], values="value")
D = S[S["freq"] == "D"].pivot_table(index="dt", columns=["query", "term"], values="value")
W = W[W.index <= "2026-11-23"]  # 마지막 주(11/30~)는 불완전 → 제외

BR = {"KODEX 파킹형": "삼성자산운용", "TIGER 파킹형": "미래에셋자산운용", "RISE 파킹형": "KB자산운용"}
NINE = "('488770','0043B0','455890','459580','357870','477080','423160','449170','479520')"

# 1) 검색 점유율 vs 자금·개인 점유율 (3개 브랜드 파킹형 9종목 기준, 최근 52주)
last52 = W["brand"].iloc[-52:]
sos = last52.sum() / last52.sum().sum() * 100
fl = query(f"""
    SELECT b.manager AS mgr,
           SUM(f.net_asset) FILTER (WHERE f.bas_dd = '2026-11-30') AS na,
           SUM(f.net_flow) FILTER (WHERE f.bas_dd > DATE '2026-11-30' - 364) AS flow
    FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
    WHERE f.isu_cd IN {NINE} GROUP BY 1""").set_index("mgr").astype(float)
ind = query(f"""
    SELECT b.manager AS mgr, SUM(i.net_val) AS ind FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd)
    JOIN dim_brand b ON b.brand = e.brand
    WHERE i.investor = '개인' AND i.isu_cd IN {NINE} AND i.bas_dd > DATE '2026-11-30' - 364 GROUP BY 1""").set_index("mgr")["ind"].astype(float)
t1 = pd.DataFrame({"검색 점유율": [sos[k] for k in BR], "순자산 점유율": [fl.loc[v, "na"] / fl["na"].sum() * 100 for v in BR.values()],
                   "최근 1년 순유입 몫": [fl.loc[v, "flow"] / fl["flow"].sum() * 100 for v in BR.values()],
                   "최근 1년 개인 장내 순매수 몫": [ind[v] / ind.sum() * 100 for v in BR.values()]}, index=list(BR)).round(1)
print("1) 검색 점유율 vs 자금 점유율 (3사 파킹형 9종목, 최근 52주)")
print(t1.to_string())

# 2) 상품군 인지도 격차
c = W["category"]
yr = c.groupby(c.index.year).mean()
yr["파킹통장 ÷ 파킹형 ETF"] = yr["파킹통장"] / yr["파킹형 ETF"]
yr["CMA ÷ 파킹형 ETF"] = yr["CMA"] / yr["파킹형 ETF"]
print("\n2) 상품군 검색 (연평균 지수, 같은 조회 안에서 비교 가능)")
print(yr.round(2).to_string())

# 3) 관심 → 자금 선행 (주간)
kw = query(f"""
    SELECT DATE_TRUNC('week', i.bas_dd)::date AS wk, SUM(i.net_val) / 1e8 AS ind
    FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
    WHERE i.investor = '개인' AND b.manager = '삼성자산운용' AND e.sub_category IN ('머니마켓','CD금리','KOFR')
    GROUP BY 1""")
kw["wk"] = pd.to_datetime(kw["wk"])
x = pd.DataFrame({"search": W[("brand", "KODEX 파킹형")], "cat": W[("category", "파킹형 ETF")]}).join(kw.set_index("wk")["ind"].astype(float), how="inner")
x = x[x.index >= "2024-01-01"]
print("\n3) KODEX 상품명 검색 → KODEX 파킹형 개인 장내 순매수 (주간, 2024~)")
print("   상관계수: " + ", ".join(f"{l}주 후 {x['ind'].corr(x['search'].shift(l)):.2f}" for l in range(5)))
print("   역방향(순매수 → 검색): " + ", ".join(f"{l}주 후 {x['search'].corr(x['ind'].shift(l)):.2f}" for l in range(1, 4)))

# 4) 금리 인상 시 관심 반응 (일간)
print("\n4) 금리 인상일 전후 검색 (직전 4주 평균 = 100)")
for d in ["2026-07-16", "2026-08-27", "2026-11-26"]:
    d0 = pd.Timestamp(d)
    base = D.loc[d0 - pd.Timedelta(days=28):d0 - pd.Timedelta(days=1)]
    post = D.loc[d0:d0 + pd.Timedelta(days=13)]
    r = (post.mean() / base.mean() * 100)
    print(f"   {d} (+{len(post)}일): " + ", ".join(f"{k[1]} {r[k]:.0f}" for k in
         [("category", "파킹통장"), ("category", "파킹형 ETF"), ("category", "CMA"), ("brand", "KODEX 파킹형")]))
