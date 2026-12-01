"""보고서·앱·README의 핵심 숫자를 DB에서 다시 계산해 문서에 그대로 들어 있는지 확인한다.
옛 결론 문구가 남아 있는지도 검사한다.

  python src/verify_report_numbers.py
"""
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT  # noqa: E402
from q import query  # noqa: E402

P = "('머니마켓','CD금리','KOFR')"
MGR = "CASE WHEN b.manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN b.manager ELSE '기타' END"
END = "2026-11-30"
LIVE = f"e.last_seen = DATE '{END}'"


def text(path):
    raw = (ROOT / path).read_text(encoding="utf-8")
    return re.sub(r"<[^>]+>", "", raw)  # HTML 태그 제거


DOCS = {"보고서": text("report/report.html"), "앱": text("app/app.py"), "README": text("publish/README.md"),
        "프로젝트소개": text("docs/프로젝트소개.md")}
results = []


def check(name, value, expected_str, docs=("보고서",)):
    for d in docs:
        ok = expected_str in DOCS[d]
        results.append((name, f"{value}", expected_str, d, "O" if ok else "X"))


def one(sql):
    return float(query(sql).iloc[0, 0])


# ── 시장 규모와 점유율 ──
na = query(f"""SELECT {MGR} AS mgr, SUM(d.net_asset) AS na FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd)
               LEFT JOIN dim_brand b ON b.brand = e.brand WHERE d.bas_dd = '{END}' AND e.sub_category IN {P} GROUP BY 1""").set_index("mgr")["na"].astype(float)
check("파킹형 순자산", na.sum() / 1e12, f"{na.sum() / 1e12:.1f}조", ("보고서", "README"))
for m, lab in [("삼성자산운용", "삼성"), ("미래에셋자산운용", "미래에셋"), ("KB자산운용", "KB")]:
    s = na[m] / na.sum() * 100
    check(f"{lab} 점유율", round(s, 1), f"{round(s)}%", ("보고서",))

ms = query(f"""SELECT month, SUM(net_asset) FILTER (WHERE manager='삼성자산운용') / SUM(net_asset) * 100 AS sam,
                      SUM(net_asset) FILTER (WHERE manager='KB자산운용') / SUM(net_asset) * 100 AS kb
               FROM v_monthly WHERE sub_category IN {P} GROUP BY 1 ORDER BY 1""").astype({"sam": float, "kb": float})
peak = ms[(ms["month"].astype(str) >= "2025-01-01") & (ms["month"].astype(str) < "2026-01-01")]["sam"].max()
results.append(("2025년 삼성 점유율 정점(참고)", round(peak, 1), "본문 미사용", "-", "O" if 56 <= peak < 58 else "X"))

# ── 국면별 순유입 ──
reg = query(f"""
    WITH r(name, s, e) AS (VALUES ('고금리', DATE '2023-02-01', DATE '2024-10-10'),
                                  ('저금리', DATE '2025-07-01', DATE '2026-07-15'), ('재인상', DATE '2026-07-16', DATE '{END}'))
    SELECT r.name, {MGR} AS mgr, SUM(f.net_flow) AS flow
    FROM r JOIN v_etf_flow_daily f ON f.bas_dd BETWEEN r.s AND r.e JOIN dim_etf e ON e.isu_cd = f.isu_cd
    LEFT JOIN dim_brand b ON b.brand = e.brand WHERE e.sub_category IN {P} GROUP BY 1, 2""")
reg["flow"] = reg["flow"].astype(float)
rg = reg.pivot(index="name", columns="mgr", values="flow")
tot = rg.sum(axis=1)
check("재인상기 순유입", tot["재인상"] / 1e12, f"{tot['재인상'] / 1e12:.1f}조", ("보고서", "README", "앱"))
check("재인상기 KODEX 몫", rg.loc["재인상", "삼성자산운용"] / tot["재인상"] * 100, f"{rg.loc['재인상', '삼성자산운용'] / tot['재인상'] * 100:.0f}%", ("보고서", "README", "앱", "프로젝트소개"))
check("저금리 KODEX 순유입", rg.loc["저금리", "삼성자산운용"] / 1e12, f"{rg.loc['저금리', '삼성자산운용'] / 1e12:.2f}조".replace("-", "−"))
check("저금리 KB 순유입", rg.loc["저금리", "KB자산운용"] / 1e12, f"+{rg.loc['저금리', 'KB자산운용'] / 1e12:.2f}조")
check("저금리 KB 몫", rg.loc["저금리", "KB자산운용"] / tot["저금리"] * 100, f"{rg.loc['저금리', 'KB자산운용'] / tot['저금리'] * 100:.0f}%", ("보고서", "README", "앱"))
check("고금리 순유입", tot["고금리"] / 1e12, f"{tot['고금리'] / 1e12:.1f}조")
check("고금리 KODEX 몫", rg.loc["고금리", "삼성자산운용"] / tot["고금리"] * 100, f"{rg.loc['고금리', '삼성자산운용'] / tot['고금리'] * 100:.0f}%")

# ── 개인 vs 장외 (상장 28종목) ──
iv = query(f"""
    WITH f AS (SELECT isu_cd, SUM(net_flow) AS flow FROM v_etf_flow_daily GROUP BY 1),
         i AS (SELECT isu_cd, SUM(net_val) FILTER (WHERE investor = '개인') AS ind FROM fact_etf_investor GROUP BY 1)
    SELECT {MGR} AS mgr, COUNT(*) AS n, SUM(f.flow) AS flow, SUM(i.ind) AS ind
    FROM dim_etf e JOIN f USING (isu_cd) JOIN i USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {P} AND {LIVE} GROUP BY 1""").set_index("mgr").astype(float)
check("투자자 데이터 종목 수", int(iv["n"].sum()), f"{int(iv['n'].sum())}종목", ("보고서", "README"))
check("누적 순유입(28종목)", iv["flow"].sum() / 1e12, f"{iv['flow'].sum() / 1e12:.1f}조")
r_ind = iv["ind"].sum() / iv["flow"].sum() * 100
check("개인 장내 비중", r_ind, f"{r_ind:.1f}%")
check("장외 비중", 100 - r_ind, f"{100 - r_ind:.0f}%", ("보고서", "README"))
off = iv["flow"] - iv["ind"]
check("KODEX 개인 몫", iv.loc["삼성자산운용", "ind"] / iv["ind"].sum() * 100, f"{iv.loc['삼성자산운용', 'ind'] / iv['ind'].sum() * 100:.0f}%", ("보고서", "README", "앱"))
check("KODEX 장외 몫", off["삼성자산운용"] / off.sum() * 100, f"{off['삼성자산운용'] / off.sum() * 100:.0f}%", ("보고서", "README", "앱"))
check("KB 개인 비중", iv.loc["KB자산운용", "ind"] / iv.loc["KB자산운용", "flow"] * 100, f"{iv.loc['KB자산운용', 'ind'] / iv.loc['KB자산운용', 'flow'] * 100:.1f}%")

# ── 월별 흐름, 분기말 ──
mf = query(f"""SELECT month, SUM(net_flow) AS f FROM v_monthly WHERE sub_category IN {P} GROUP BY 1""").set_index("month")["f"].astype(float)
for m, lab in [("2026-09-01", "9월"), ("2026-10-01", "10월")]:
    v = mf[pd.Timestamp(m).date()] / 1e12
    check(f"{lab} 순유입", v, f"{lab} +{v:.1f}조")
jun = mf[pd.Timestamp("2026-06-01").date()] / 1e12
check("6월 순유출", jun, f"{jun:.1f}조".replace("-", "−"))

# ── 유동성·보수·라인업 ──
liq = query(f"""SELECT e.isu_nm, AVG(d.trd_val) / 1e8 AS v FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd)
               WHERE d.bas_dd >= '2025-12-01' AND d.isu_cd IN ('459580','477080','479520') GROUP BY 1""").set_index("isu_nm")["v"].astype(float)
check("KODEX CD 일평균 거래대금", liq["KODEX CD금리액티브(합성)"], f"{liq['KODEX CD금리액티브(합성)']:,.0f}억")
lo, hi = sorted([liq["RISE CD금리액티브(합성)"], liq["RISE KOFR금리액티브(합성)"]])
check("RISE CD·KOFR 거래대금", f"{lo:.1f}~{hi:.1f}", f"{round(lo)}~{round(hi)}억")
nav = one(f"SELECT net_asset FROM fact_etf_daily WHERE isu_cd = '423160' AND bas_dd = '{END}'")
need = nav * (0.05 / 0.03) - nav
check("KOFR 보수 인하 손익분기", f"+{need / 1e12:.2f}조 ({(0.05 / 0.03 - 1) * 100:.0f}%)", f"{(0.05 / 0.03 - 1) * 100:.0f}%(+{need / 1e12:.1f}조)")

# ── 수익률 비교 ──
rt = query(f"""SELECT series, AVG(value) AS v FROM fact_rate WHERE (series IN ('cd91','cma') AND bas_dd > DATE '{END}' - 91)
               OR (series = 'dep_lt6m' AND bas_dd >= DATE '{END}' - 120) GROUP BY 1""").set_index("series")["v"].astype(float)
check("KODEX CD 기대수익률", rt["cd91"] - 0.02, f"{rt['cd91'] - 0.02:.2f}%")
check("CMA 금리", rt["cma"], f"{rt['cma']:.2f}%")
results.append(("6개월 예금", round(rt["dep_lt6m"], 3), "3.24% 또는 3.25%", "보고서", "O" if ("3.24%" in DOCS["보고서"] or "3.25%" in DOCS["보고서"]) else "X"))

# ── 1년 CD형 보수 인하 사례 (TIGER 2024.05 인하) ──
cd = query("""SELECT f.isu_cd, SUM(f.net_flow) FILTER (WHERE f.bas_dd BETWEEN '2024-02-01' AND '2024-04-30') AS pre,
                     SUM(f.net_flow) FILTER (WHERE f.bas_dd BETWEEN '2024-05-01' AND '2024-07-31') AS post
              FROM v_etf_flow_daily f WHERE f.isu_cd IN ('475630','481050') GROUP BY 1""").set_index("isu_cd").astype(float)
check("TIGER CD1년 인하 전 3개월", cd.loc["475630", "pre"] / 1e12, f"{cd.loc['475630', 'pre'] / 1e12:.2f}조")
check("TIGER CD1년 인하 후 3개월", cd.loc["475630", "post"] / 1e12, f"{cd.loc['475630', 'post'] / 1e12:.2f}조")
check("KODEX CD1년플러스 같은 기간", cd.loc["481050", "post"] / 1e12, f"{cd.loc['481050', 'post'] / 1e12:.2f}조")
nfee = int(one("SELECT COUNT(*) FROM dim_etf WHERE total_fee_bp IS NOT NULL AND sub_category IN ('머니마켓','CD금리','KOFR')"))
check("총보수 확인 종목 수", nfee, f"{nfee}종목", ("보고서", "앱"))

# ── 검색 관심 (네이버 데이터랩) ──
sw = query("SELECT query, term, dt, value FROM fact_search WHERE freq = 'W' AND dt <= '2026-11-23'")
sw["value"] = sw["value"].astype(float); sw["dt"] = pd.to_datetime(sw["dt"])
b = sw[sw["query"] == "brand"].pivot(index="dt", columns="term", values="value").iloc[-52:]
check("KODEX 상품명 검색 점유율", b["KODEX 파킹형"].sum() / b.sum().sum() * 100, f"{b['KODEX 파킹형'].sum() / b.sum().sum() * 100:.0f}%", ("보고서", "앱"))
NINE = "('488770','0043B0','455890','459580','357870','477080','423160','449170','479520')"
ind9 = query(f"""SELECT b.manager AS m, SUM(i.net_val) AS v FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
                 WHERE i.investor = '개인' AND i.isu_cd IN {NINE} AND i.bas_dd > DATE '{END}' - 364 GROUP BY 1""").set_index("m")["v"].astype(float)
check("최근 1년 KODEX 개인 순매수 몫(9종목)", ind9["삼성자산운용"] / ind9.sum() * 100, f"{ind9['삼성자산운용'] / ind9.sum() * 100:.0f}%", ("보고서", "앱"))
na9 = query(f"""SELECT b.manager AS m, SUM(d.net_asset) AS v FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
                WHERE d.bas_dd = '{END}' AND d.isu_cd IN {NINE} GROUP BY 1""").set_index("m")["v"].astype(float)
check("9종목 중 KODEX 순자산 점유율", na9["삼성자산운용"] / na9.sum() * 100, f"순자산 점유율 {na9['삼성자산운용'] / na9.sum() * 100:.0f}%")
c = sw[sw["query"] == "category"].pivot(index="dt", columns="term", values="value")
yr = c.groupby(c.index.year).mean()
for y in [2023, 2024, 2026]:
    v = yr.loc[y, "파킹통장"] / yr.loc[y, "파킹형 ETF"]
    check(f"파킹통장÷파킹형ETF {y}", round(v, 1), f"{round(v)}배", ("보고서",) if y != 2026 else ("보고서", "앱"))

# ── 데이터 규모 ──
rows = one("SELECT COUNT(*) FROM fact_etf_daily")
check("일별 데이터 행 수", int(rows), f"{round(rows / 1e4)}만 행", ("보고서", "README"))
check("투자자 데이터 행 수", int(one("SELECT COUNT(*) FROM fact_etf_investor")), f"{one('SELECT COUNT(*) FROM fact_etf_investor') / 1e4:.1f}만 행", ("보고서", "README"))

# ── SQL 최적화 (저장된 측정 결과) ──
sm = (ROOT / "report" / "sql_opt" / "summary.md").read_text(encoding="utf-8")
for v in re.findall(r"\| ([\d,]+\.\d) \|", sm):
    vv = float(v.replace(",", ""))
    check("SQL 실행시간", v, f"{vv:,.0f}ms" if vv >= 20 else f"{vv}ms", ("보고서", "앱"))

# ── 옛 결론 문구가 남아 있는지 ──
STALE = ["KB 1%", "13~27%", "보수에 민감.", "법인 자금 방어에 가장 취약", "1위는 지키지만 격차는 정체",
         "최저 보수 경쟁사로 이동", "보수가 낮은 경쟁 상품으로 옮겨가며 점유율이 정체", "−0.38조", "-0.38조"]
for d, t in DOCS.items():
    for s in STALE:
        if s in t:
            results.append(("옛 문구 잔존", "", s, d, "X"))

df = pd.DataFrame(results, columns=["항목", "재계산 값", "문서에서 찾은 표현", "문서", "일치"])
pd.set_option("display.width", 220)
pd.set_option("display.max_rows", 200)
print(df.to_string(index=False))
bad = df[df["일치"] == "X"]
print(f"\n검사 {len(df)}건, 불일치 {len(bad)}건")
