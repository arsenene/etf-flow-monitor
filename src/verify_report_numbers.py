"""보고서·앱·README의 핵심 숫자를 DB에서 다시 계산해 문서에 그대로 들어 있는지 확인한다.
옛 결론 문구가 남아 있는지도 검사한다.

  python src/verify_report_numbers.py

공개 저장소(GitHub)에는 보고서·작업 문서가 없으므로, 없는 문서는 '건너뜀'으로 표시하고 앱·README만 대조한다.
DB(PostgreSQL, setup_db.py로 구축)가 필요하다. 불일치가 하나라도 있으면 종료 코드 1로 끝난다.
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
NOC = "e.category <> '통화'"  # 유형 비교에서 빼는 통화선물 3종 (export_app_data.NO_CAT과 같아야 함, 아래에서 확인)


def text(*paths):
    for path in paths:  # 작업 폴더와 공개 저장소의 경로가 달라 후보를 차례로 찾는다
        if (ROOT / path).exists():
            return re.sub(r"</?[A-Za-z][A-Za-z0-9]*\b[^<>]*>", "", (ROOT / path).read_text(encoding="utf-8"))  # HTML 태그 제거
    return None


DOCS = {"보고서": text("report/report.html"), "앱": text("app/app.py"), "README": text("publish/README.md", "README.md"),
        "프로젝트소개": text("docs/프로젝트소개.md")}
results = []


def check(name, value, expected_str, docs=("보고서",)):
    """문서 안에 기대 표현이 그대로 있는지 확인. 표현에 숫자 앞뒤 맥락을 함께 넣어 우연 일치를 줄인다."""
    for d in docs:
        if DOCS[d] is None:
            results.append((name, f"{value}", expected_str, d, "건너뜀"))
            continue
        results.append((name, f"{value}", expected_str, d, "O" if expected_str in DOCS[d] else "X"))


def ref(name, value, *_):
    """본문에 쓰지 않는 참고값: 재계산만 해서 기록하고 일치 판정은 하지 않는다."""
    results.append((name + " (참고, 본문 미사용)", value, "-", "-", "참고"))


def one(sql):
    return float(query(sql).iloc[0, 0])


# ── 시장 규모와 점유율 ──
na = query(f"""SELECT {MGR} AS mgr, SUM(d.net_asset) AS na FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd)
               LEFT JOIN dim_brand b ON b.brand = e.brand WHERE d.bas_dd = '{END}' AND e.sub_category IN {P} GROUP BY 1""").set_index("mgr")["na"].astype(float)
check("파킹형 순자산", na.sum() / 1e12, f"{na.sum() / 1e12:.1f}조", ("보고서", "README"))
for m, lab in [("삼성자산운용", "삼성"), ("미래에셋자산운용", "미래에셋"), ("KB자산운용", "KB")]:
    s = na[m] / na.sum() * 100
    check(f"{lab} 점유율", round(s, 1), f"{s:.1f}%", ("보고서",))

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
check("재인상기 순유입", tot["재인상"] / 1e12, f"{tot['재인상'] / 1e12:.1f}조", ("보고서", "README"))
check("재인상기 KODEX 몫", rg.loc["재인상", "삼성자산운용"] / tot["재인상"] * 100, f"{rg.loc['재인상', '삼성자산운용'] / tot['재인상'] * 100:.0f}%", ("보고서",))
check("저금리 KODEX 순유입", rg.loc["저금리", "삼성자산운용"] / 1e12, f"{rg.loc['저금리', '삼성자산운용'] / 1e12:.2f}조".replace("-", "−"))
check("저금리 KB 몫", rg.loc["저금리", "KB자산운용"] / tot["저금리"] * 100, f"{rg.loc['저금리', 'KB자산운용'] / tot['저금리'] * 100:.0f}%", ("보고서",))
check("고금리 순유입", tot["고금리"] / 1e12, f"{tot['고금리'] / 1e12:.1f}조")
results.append(("고금리 KODEX 몫(참고, 본문 미사용)", round(rg.loc["고금리", "삼성자산운용"] / tot["고금리"] * 100, 1), "-", "-", "O"))

# ── 국면별 순자산 점유율 (헤드라인: 국면 직전 → 국면 끝) ──
sh_ = query(f"""SELECT d.bas_dd, {MGR} AS mgr, SUM(d.net_asset)::float8 AS na
                FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
                WHERE e.sub_category IN {P} AND d.bas_dd >= '2023-01-01' GROUP BY 1, 2""")
sw = sh_.pivot(index="bas_dd", columns="mgr", values="na").fillna(0)
sw = sw.div(sw.sum(axis=1), axis=0) * 100
sw.index = pd.to_datetime(sw.index)
def at(before=None, upto=None):
    return sw[sw.index < before].iloc[-1] if before else sw[sw.index <= upto].iloc[-1]
lo0, lo1 = at(before="2025-07-01"), at(upto="2026-07-15")
re1 = at(upto=END)
check("정체기 삼성 점유율", (round(lo0["삼성자산운용"], 1), round(lo1["삼성자산운용"], 1)),
      f"{lo0['삼성자산운용']:.1f}% → {lo1['삼성자산운용']:.1f}%", ("보고서",))
check("정체기 삼성 점유율 하락폭", round(lo0["삼성자산운용"] - lo1["삼성자산운용"], 1),
      f"−{lo0['삼성자산운용'] - lo1['삼성자산운용']:.1f}%p", ("보고서",))
check("정체기 KB 점유율", (round(lo0["KB자산운용"], 1), round(lo1["KB자산운용"], 1)), f"KB {lo0['KB자산운용']:.1f}% → {lo1['KB자산운용']:.1f}%", ("보고서",))
pk_ = sw.loc["2026-07-16":, "삼성자산운용"]
check("재인상기 삼성 최고·현재", (round(pk_.max(), 1), str(pk_.idxmax().date()), round(re1["삼성자산운용"], 1)),
      f"10월 {pk_.max():.1f}%까지 회복했지만 11월 {re1['삼성자산운용']:.1f}%로", ("보고서",))
results.append(("재인상기 최고점 월", str(pk_.idxmax().date()), "10월", "-", "O" if pk_.idxmax().month == 10 else "X"))
# 순유입 몫이 대형 설정에 민감하다는 근거: 재인상기 상위 5건(종목·일)
top5 = one(f"""SELECT SUM(nf) / 1e12 FROM (SELECT f.net_flow AS nf FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN {P} AND f.bas_dd BETWEEN '2026-07-16' AND '{END}' AND f.net_flow IS NOT NULL ORDER BY ABS(f.net_flow) DESC LIMIT 5) x""")
check("재인상기 상위 5건 순유입", round(top5, 2), f"상위 5건이 {top5:.1f}조", ("보고서",))
# 분기말 회수율 (월말 3거래일 유출 대비 다음 달 10거래일 유입)
dq = query(f"""SELECT f.bas_dd, SUM(f.net_flow)::float8 AS nf FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-12-01' GROUP BY 1 ORDER BY 1""")
dq["m"] = pd.to_datetime(dq["bas_dd"]).dt.to_period("M")
rec = {}
for q_ in ("2025-12", "2026-06"):
    pq = pd.Period(q_)
    out_ = dq[dq.m == pq].tail(3)["nf"].sum()
    rec[q_] = (out_ / 1e12, dq[dq.m == pq + 1].head(10)["nf"].sum() / -out_ * 100)
ref("분기말 회수율(2025.12·2026.06)", {k: (round(a, 2), round(b)) for k, (a, b) in rec.items()},
      f"각 −{abs(rec['2025-12'][0]):.1f}조 유출 뒤 다음 달 10거래일 회수율 {rec['2025-12'][1]:.0f}%·{rec['2026-06'][1]:.0f}%", ("보고서",))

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
check("개인 장내 순매수액 ÷ 누적 순유입", r_ind, f"누적 순유입 {iv['flow'].sum() / 1e12:.1f}조의 {r_ind:.1f}% 규모")
k_fs = iv.loc["삼성자산운용", "flow"] / iv["flow"].sum() * 100
check("KODEX 상품 순유입 몫(보고서)", k_fs, f"상품 순유입에서는 {k_fs:.0f}%", ("보고서",))
rr = iv["ind"] / iv["flow"] * 100
check("KB 순유입 대비 개인 순매수", rr["KB자산운용"], f"순유입 대비 개인 순매수가 {rr['KB자산운용']:.0f}%", ("보고서",))
check("KB 순유입 대비 개인 순매수(3쪽 표)", rr["KB자산운용"], f"순유입 대비 개인 순매수가 {rr['KB자산운용']:.0f}%인 채로", ("보고서",))
check("KB가 4곳 중 가장 낮음", rr.idxmin(), "가장 낮아", ("보고서",))
check("중소형사 순유입 대비 개인 순매수", rr["기타"], f"중소형사도 {rr['기타']:.0f}%", ("보고서",))
# 금액 기준(거래가·NAV) 차이 점검: 개인 순매수를 그날 종가로 좌수 환산, 최종 NAV로 금액화해 다시 비교
sb = query(f"""
    WITH s AS (SELECT isu_cd, SUM(d_shrs) AS dsh FROM v_etf_flow_daily GROUP BY 1),
         r AS (SELECT i.isu_cd, SUM(i.net_val / NULLIF(d.close_prc, 0)) AS rsh FROM fact_etf_investor i
               JOIN fact_etf_daily d USING (isu_cd, bas_dd) WHERE i.investor = '개인' GROUP BY 1),
         l AS (SELECT DISTINCT ON (isu_cd) isu_cd, nav FROM fact_etf_daily ORDER BY isu_cd, bas_dd DESC)
    SELECT SUM(r.rsh * l.nav) / SUM(s.dsh * l.nav) * 100 AS pct
    FROM dim_etf e JOIN s USING (isu_cd) JOIN r USING (isu_cd) JOIN l USING (isu_cd)
    WHERE e.sub_category IN {P} AND {LIVE}""")
sb_p = float(sb.iloc[0, 0])
check("좌수 환산 개인 비중", sb_p, f"{r_ind:.1f}% → {sb_p:.1f}%로 결론 동일", ("보고서",))
results.append(("KB 개인 비중(참고, 본문 미사용)", round(iv.loc["KB자산운용", "ind"] / iv.loc["KB자산운용", "flow"] * 100, 1), "-", "-", "O"))


# 저금리 유지기(점유율을 잃은 기간)의 개인 vs 개인 외: 발견 2
lr = query(f"""
    WITH f AS (SELECT isu_cd, SUM(net_flow) AS flow FROM v_etf_flow_daily WHERE bas_dd BETWEEN '2025-07-01' AND '2026-07-15' GROUP BY 1),
         i AS (SELECT isu_cd, SUM(net_val) FILTER (WHERE investor = '개인') AS ind FROM fact_etf_investor
               WHERE bas_dd BETWEEN '2025-07-01' AND '2026-07-15' GROUP BY 1)
    SELECT {MGR} AS mgr, SUM(f.flow) AS flow, SUM(COALESCE(i.ind, 0)) AS ind
    FROM dim_etf e JOIN f USING (isu_cd) LEFT JOIN i USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {P} GROUP BY 1""").set_index("mgr").astype(float)
lr_k = lr.loc["삼성자산운용", "ind"] / lr["ind"].sum() * 100
REPORT_README = ("보고서", "README")
check("저금리 KODEX 개인 순매수 몫", round(lr_k, 1), f"개인 순매수의 {lr_k:.0f}%가 KODEX", REPORT_README)
check("저금리 개인 순매수 합계·KODEX", (round(lr["ind"].sum() / 1e12, 2), round(lr.loc["삼성자산운용", "ind"] / 1e12, 2)),
      f"{lr['ind'].sum() / 1e12:.2f}조 중 {lr.loc['삼성자산운용', 'ind'] / 1e12:.2f}조", ("보고서", "README"))
check("저금리 KODEX 전체 순유출", round(lr["flow"]["삼성자산운용"] / 1e12, 2), f"전체로는 {abs(lr['flow']['삼성자산운용']) / 1e12:.2f}조 순유출", ("README",))
check("저금리 KODEX 전체 추정 순유출(보고서)", round(lr["flow"]["삼성자산운용"] / 1e12, 2), f"전체로는 {abs(lr['flow']['삼성자산운용']) / 1e12:.2f}조 추정 순유출", ("보고서",))
check("저금리 KODEX 전체 순유출(소개)", round(lr["flow"]["삼성자산운용"] / 1e12, 2), f"{abs(lr['flow']['삼성자산운용']) / 1e12:.2f}조", ("프로젝트소개",))
check("저금리 KB 개인 순매수", round(lr.loc["KB자산운용", "ind"] / 1e12, 2),
      f"개인이 {abs(lr.loc['KB자산운용', 'ind']) / 1e12:.2f}조" if lr.loc["KB자산운용", "ind"] < 0 else "(KB 개인 순매수)", ("보고서", "README", "프로젝트소개"))
check("저금리 KB 상품 전체 순유입", round(lr["flow"]["KB자산운용"] / 1e12, 2), f"상품 전체로는 {lr['flow']['KB자산운용'] / 1e12:.2f}조가 들어", REPORT_README + ("프로젝트소개",))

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
ref("RISE CD·KOFR 거래대금(억)", f"{lo:.1f}~{hi:.1f}")  # 4쪽 지면 문제로 본문에서 뺌
nav = one(f"SELECT net_asset FROM fact_etf_daily WHERE isu_cd = '423160' AND bas_dd = '{END}'")
need = nav * (0.05 / 0.03) - nav
check("KOFR 보수 인하 손익분기", f"+{need / 1e12:.2f}조 ({(0.05 / 0.03 - 1) * 100:.0f}%)", f"+{(0.05 / 0.03 - 1) * 100:.0f}%·{need / 1e12:.1f}조")

# ── 수익률 비교 ──
rt = query(f"""SELECT series, AVG(value) AS v FROM fact_rate WHERE (series IN ('cd91','cma') AND bas_dd > DATE '{END}' - 91)
               OR (series = 'dep_lt6m' AND bas_dd >= DATE '{END}' - 120) GROUP BY 1""").set_index("series")["v"].astype(float)
# 제안 ②는 "예금과 같은 선에서 비교하지 않는다"는 원칙이라 본문에서 금리 비교를 뺐다(참고로만 재계산)
ref("KODEX CD 기대수익률", round(rt["cd91"] - 0.02, 2))
ref("CMA 금리", round(rt["cma"], 2))
ref("6개월 예금", round(rt["dep_lt6m"], 3))

# ── 1년 CD형 보수 인하 사례 (TIGER 2024.05 인하) ──
cd = query("""SELECT f.isu_cd, SUM(f.net_flow) FILTER (WHERE f.bas_dd BETWEEN '2024-02-01' AND '2024-04-30') AS pre,
                     SUM(f.net_flow) FILTER (WHERE f.bas_dd BETWEEN '2024-05-01' AND '2024-07-31') AS post
              FROM v_etf_flow_daily f WHERE f.isu_cd IN ('475630','481050') GROUP BY 1""").set_index("isu_cd").astype(float)
check("TIGER CD1년 인하 전 3개월", cd.loc["475630", "pre"] / 1e12, f"{cd.loc['475630', 'pre'] / 1e12:.2f}조")
check("TIGER CD1년 인하 후 3개월", cd.loc["475630", "post"] / 1e12, f"{cd.loc['475630', 'post'] / 1e12:.2f}조")
check("KODEX CD1년플러스 같은 기간", cd.loc["481050", "post"] / 1e12, f"{cd.loc['481050', 'post'] / 1e12:.2f}조")
nfee = int(one("SELECT COUNT(*) FROM dim_etf WHERE total_fee_bp IS NOT NULL AND sub_category IN ('머니마켓','CD금리','KOFR')"))
check("총보수 확인 종목 수", nfee, f"{nfee}종목", ("보고서",))

# ── 검색 관심 (네이버 데이터랩) ──
sw = query("SELECT query, term, dt, value FROM fact_search WHERE freq = 'W' AND dt <= '2026-11-23'")
sw["value"] = sw["value"].astype(float); sw["dt"] = pd.to_datetime(sw["dt"])
b = sw[sw["query"] == "brand"].pivot(index="dt", columns="term", values="value").iloc[-52:]
check("KODEX 상품명 검색 점유율", b["KODEX 파킹형"].sum() / b.sum().sum() * 100, f"{b['KODEX 파킹형'].sum() / b.sum().sum() * 100:.0f}%", ("보고서",))
NINE = "('488770','0043B0','455890','459580','357870','477080','423160','449170','479520')"
ind9 = query(f"""SELECT b.manager AS m, SUM(i.net_val) AS v FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
                 WHERE i.investor = '개인' AND i.isu_cd IN {NINE} AND i.bas_dd > DATE '{END}' - 364 GROUP BY 1""").set_index("m")["v"].astype(float)
check("최근 1년 KODEX 개인 순매수 몫(9종목)", ind9["삼성자산운용"] / ind9.sum() * 100, f"{ind9['삼성자산운용'] / ind9.sum() * 100:.0f}%", ("보고서",))
na9 = query(f"""SELECT b.manager AS m, SUM(d.net_asset) AS v FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
                WHERE d.bas_dd = '{END}' AND d.isu_cd IN {NINE} GROUP BY 1""").set_index("m")["v"].astype(float)
check("9종목 중 KODEX 순자산 점유율", na9["삼성자산운용"] / na9.sum() * 100, f"순자산 점유율 {na9['삼성자산운용'] / na9.sum() * 100:.0f}%")
c = sw[sw["query"] == "category"].pivot(index="dt", columns="term", values="value")
yr = c.groupby(c.index.year).mean()
for y in [2023, 2024, 2025, 2026]:
    v = yr.loc[y, "파킹통장"] / yr.loc[y, "파킹형 ETF"]
    check(f"파킹통장÷파킹형ETF {y}", round(v, 1), f"{y}년 {round(v)}배" if y >= 2024 else f"{round(v)}배", (("README",) if y == 2025 else ("보고서", "README")) if y >= 2024 else ("보고서",))  # 보고서 1쪽은 2024·2026만 남김
v_ = [yr.loc[y, "파킹통장"] / yr.loc[y, "파킹형 ETF"] for y in (2024, 2025, 2026)]
check("2024년 이후 매년 50배 이상", round(min(v_), 1), "2024년 이후 매년 50배 이상" if min(v_) >= 50 else "(50배 미만인 해 있음)", ("보고서", "README"))

# ── 데이터 규모 ──
rows = one("SELECT COUNT(*) FROM fact_etf_daily")
check("일별 데이터 행 수", int(rows), f"{round(rows / 1e4)}만 행", ("보고서", "README"))
check("투자자 데이터 행 수", int(one("SELECT COUNT(*) FROM fact_etf_investor")), f"{one('SELECT COUNT(*) FROM fact_etf_investor') / 1e4:.1f}만 행", ("보고서", "README"))

# ── SQL 최적화 (저장된 측정 결과) ──
sm = (ROOT / "report" / "sql_opt" / "summary.md").read_text(encoding="utf-8")
for v in re.findall(r"\| ([\d,]+\.\d) \|", sm):
    vv = float(v.replace(",", ""))
    check("SQL 실행시간", v, f"{vv:,.0f}ms" if vv >= 20 else f"{vv}ms", ("보고서", "앱"))

bj = one("""SELECT SUM(f.net_flow) / 1e12 FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
            WHERE f.bas_dd BETWEEN '2026-06-01' AND '2026-06-30' AND e.category = '채권'""")
check("2026.06 채권형 순유입", round(bj, 2), f"채권형({bj:.1f}조)".replace("-", "−"))

# ── 앱 ② 유형별 경쟁 현황 (2026.11.30 고정): 순자산 순위와 추정 순유입액 순위를 구분 ──
mk = query(f"""
    WITH c AS (SELECT e.isu_cd, b.manager,
                      CASE WHEN e.sub_category IN {P} THEN '파킹형' WHEN e.category = '단기자금' THEN '단기채' ELSE e.category END AS cat
               FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand WHERE {NOC}),
         na AS (SELECT c.cat, SUM(d.net_asset)::float8 AS na, SUM(d.net_asset) FILTER (WHERE c.manager = '삼성자산운용')::float8 AS k
                FROM fact_etf_daily d JOIN c USING (isu_cd) WHERE d.bas_dd = '{END}' GROUP BY 1),
         fl AS (SELECT c.cat, SUM(f.net_flow)::float8 AS flow FROM v_etf_flow_daily f JOIN c USING (isu_cd)
                WHERE f.bas_dd BETWEEN '2026-07-16' AND '{END}' GROUP BY 1)
    SELECT na.cat, na.na, na.k, fl.flow FROM na JOIN fl USING (cat)""").set_index("cat").astype(float)
na_rk, fl_rk = mk["na"].rank(ascending=False).astype(int), mk["flow"].rank(ascending=False).astype(int)
ov_s = mk.loc["해외주식", "k"] / mk.loc["해외주식", "na"] * 100
results.append(("② 해외주식 순자산 순위(1위는 국내주식)", f"{na_rk['해외주식']}위, 1위 {mk['na'].idxmax()}", "2위", "-", "O" if na_rk["해외주식"] == 2 and mk["na"].idxmax() == "국내주식" else "X"))
results.append(("② 해외주식 재인상기 추정 순유입액 순위", f"{fl_rk['해외주식']}위", "1위", "-", "O" if fl_rk["해외주식"] == 1 else "X"))
appc = pd.read_csv(ROOT / "app" / "data" / "market_category.csv").groupby("cat")[["net_asset", "flow_rehike"]].sum()
results.append(("② 앱 집계 = DB (해외주식 순자산·추정 순유입액)", f"{appc.loc['해외주식', 'net_asset'] / 1e12:.2f} / {appc.loc['해외주식', 'flow_rehike'] / 1e12:.2f}조",
                f"{mk.loc['해외주식', 'na'] / 1e12:.2f} / {mk.loc['해외주식', 'flow'] / 1e12:.2f}조", "-",
                "O" if abs(appc.loc["해외주식", "net_asset"] - mk.loc["해외주식", "na"]) < 1e4 and abs(appc.loc["해외주식", "flow_rehike"] - mk.loc["해외주식", "flow"]) < 1e4 else "X"))
ref("② 해외주식 순자산·KODEX 점유율·추정 순유입액", (round(mk.loc["해외주식", "na"] / 1e12, 1), round(ov_s, 1), round(mk.loc["해외주식", "flow"] / 1e12, 1)))
check("② 요약 제목(KODEX 1위 유형 수)", "", "11개 유형 중 {n1}개에서 순자산 1위", ("앱",))
check("② 요약 %p는 화면 숫자와 맞을 때만", "", 'if all(f"{t:.1f}" == f"{d:.1f}" for t, d in zip(g_true, g_disp))', ("앱",))
# 해외주식 사례: 테마별 KODEX·TIGER 순자산 점유율 격차 (격차 = TIGER − KODEX). 앱 파일 = DB, 테마 합 = 해외주식 전체, 분해 합 = 전체 변화
import export_app_data as _ex  # noqa: E402  (테마 규칙 THEME, 유형 규칙 CAT를 내보내기와 같게)
results.append(("유형 비교 제외 규칙(통화선물) 검증 = 내보내기", NOC, _ex.NO_CAT, "-", "O" if NOC == _ex.NO_CAT else "X"))
_nc = query("SELECT isu_nm FROM dim_etf WHERE category = '통화' ORDER BY 1")["isu_nm"].tolist()
results.append(("유형 비교에서 뺀 통화선물 종목", f"{len(_nc)}종 {_nc}", "달러·엔선물 3종", "-", "O" if len(_nc) == 3 and all("선물" in n for n in _nc) else "X"))
tg = query(f"""SELECT d.bas_dd::text AS dd, e.isu_nm, {_ex.THEME} AS theme, COALESCE(b.manager, '-') AS mgr, d.net_asset::float8 AS na
               FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
               WHERE d.bas_dd IN ('2025-11-28', '{END}') AND ({_ex.CAT}) = '해외주식'""")
tg["k"], tg["t"] = tg["na"].where(tg["mgr"] == "삼성자산운용", 0), tg["na"].where(tg["mgr"] == "미래에셋자산운용", 0)
db_g = tg.groupby(["dd", "theme"]).agg(n=("na", "size"), total=("na", "sum"), kodex=("k", "sum"), tiger=("t", "sum"))
ap_g = pd.read_csv(ROOT / "app" / "data" / "appx_theme_gap.csv").assign(dd=lambda x: x["dd"].astype(str)).set_index(["dd", "theme"])
ok = db_g.index.equals(ap_g.sort_index().index) and (db_g["n"] == ap_g.sort_index()["n"]).all() and (db_g[["total", "kodex", "tiger"]] - ap_g.sort_index()[["total", "kodex", "tiger"]]).abs().max().max() < 1e4
results.append(("② 테마 격차 앱 집계 = DB (2개 날짜 × 테마별 상품 수·순자산·KODEX·TIGER)", f"{len(ap_g)}행", f"{len(db_g)}행", "-", "O" if ok else "X"))
dup = tg.groupby(["dd", "isu_nm"]).size().max()
results.append(("② 테마 분류: 상품마다 한 테마에만 들어감", f"최대 {dup}회", "1회", "-", "O" if dup == 1 else "X"))
sp_nm = tg.loc[(tg["theme"] == "S&P500") & (tg["dd"] == END), "isu_nm"]
bad = sp_nm[~sp_nm.str.fullmatch(r"\S+ 미국S&P500(\(H\)|선물\(H\)|액티브|ESG|엔화노출\((합성 )?H\))?")]
results.append(("② S&P500 테마 = 지수 추종 상품만(환헤지·선물·액티브·ESG·엔화노출)", f"{len(sp_nm)}종목, 예외 {list(bad)}", "예외 없음", "-", "O" if bad.empty else "X"))
q0, q1 = (db_g.loc[d] for d in ("2025-11-28", END))
g0_, g1_ = (q0["tiger"] - q0["kodex"]) / q0["total"] * 100, (q1["tiger"] - q1["kodex"]) / q1["total"] * 100
w0_, w1_ = q0["total"] / q0["total"].sum(), q1["total"] / q1["total"].sum()
G0_, G1_ = (q0["tiger"].sum() - q0["kodex"].sum()) / q0["total"].sum() * 100, (q1["tiger"].sum() - q1["kodex"].sum()) / q1["total"].sum() * 100
wi_, mx_ = (g1_ - g0_) * (w0_ + w1_) / 2, (w1_ - w0_) * (g0_ + g1_) / 2
# 해외주식 전체 격차는 ② 경쟁 현황(유형 분류 + 보완 매핑)과 같은 값이어야 함: 해외주식 TIGER·KODEX는 모두 dim_brand에 있음
ov = query(f"""SELECT d.bas_dd::text AS dd, SUM(d.net_asset)::float8 AS t,
                      SUM(d.net_asset) FILTER (WHERE b.manager = '삼성자산운용')::float8 AS k, SUM(d.net_asset) FILTER (WHERE b.manager = '미래에셋자산운용')::float8 AS r
               FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
               WHERE d.bas_dd IN ('2025-11-28', '{END}') AND e.category = '해외주식' GROUP BY 1 ORDER BY 1""").set_index("dd")
ovg = (ov["r"] - ov["k"]) / ov["t"] * 100
results.append(("② 테마 합 = 해외주식 전체 격차(24.0→22.0%p)", f"{G0_:.2f} → {G1_:.2f}", f"{ovg.iloc[0]:.2f} → {ovg.iloc[1]:.2f}", "-",
                "O" if abs(G0_ - ovg.iloc[0]) < 1e-9 and abs(G1_ - ovg.iloc[1]) < 1e-9 and f"{G0_:.1f} → {G1_:.1f}" == "24.0 → 22.0" else "X"))
results.append(("② 경쟁 효과 합 + 비중 효과 합 = 전체 격차 변화", f"{wi_.sum():+.2f} {mx_.sum():+.2f}", f"{G1_ - G0_:+.2f}", "-", "O" if abs(wi_.sum() + mx_.sum() - (G1_ - G0_)) < 1e-9 else "X"))
results.append(("② 가장 큰 테마 S&P500 격차 확대, 축소 1·2위는 나스닥100·테크", f"{q1['total'].idxmax()} {g0_['S&P500']:.1f}→{g1_['S&P500']:.1f}, {list(wi_.sort_values().index[:2])}",
                "S&P500 19.7→23.9, ['나스닥100', '테크·반도체·AI']", "-",
                "O" if q1["total"].idxmax() == "S&P500" and f"{g0_['S&P500']:.1f}→{g1_['S&P500']:.1f}" == "19.7→23.9" and list(wi_.sort_values().index[:2]) == ["나스닥100", "테크·반도체·AI"] else "X"))
# 화면 격차 = 반올림한 점유율끼리 뺀 값 (표의 KODEX·TIGER 칸, ② 추이 차트 숫자와 일치해야 함)
def _dg_(t, k):
    return round(round(t, 1) - round(k, 1), 1)
_ks = {d: q["kodex"] / q["total"] * 100 for d, q in (("0", q0), ("1", q1))}; _ts = {d: q["tiger"] / q["total"] * 100 for d, q in (("0", q0), ("1", q1))}
_D = [_dg_(q["tiger"].sum() / q["total"].sum() * 100, q["kodex"].sum() / q["total"].sum() * 100) for q in (q0, q1)]
_sp = [_dg_(_ts[d]["S&P500"], _ks[d]["S&P500"]) for d in ("0", "1")]
results.append(("② 사례 화면 격차(반올림 점유율끼리 뺀 값): 해외주식 전체·S&P500", f"{_D[0]:.1f}→{_D[1]:.1f}, {_sp[0]:.1f}→{_sp[1]:.1f}", "23.9→22.0 (② 추이 차트 47.6−23.7, 47.7−25.7), 19.8→23.9", "-",
                "O" if f"{_D[0]:.1f}→{_D[1]:.1f}" == "23.9→22.0" and f"{_sp[0]:.1f}→{_sp[1]:.1f}" == "19.8→23.9" else "X"))
_rows = [(t, _dg_(_ts["0"][t], _ks["0"][t]), _dg_(_ts["1"][t], _ks["1"][t])) for t in q1.index]
results.append(("② 사례 표: 격차 칸 = TIGER 칸 − KODEX 칸(모든 테마, 화면 숫자)", f"{len(_rows)}개 테마",
                "모두 일치", "-", "O" if all(abs(round(_ts[d][t], 1) - round(_ks[d][t], 1) - g) < 1e-9 for t, a, b in _rows for d, g in (("0", a), ("1", b))) else "X"))
check("② 사례 결론 문장은 화면 격차 사용", "", "TIGER와 KODEX의 격차는 <b>{D0:.1f}%p → {D1:.1f}%p</b>".replace("<b>", "").replace("</b>", ""), ("앱",))
spf = query(f"""SELECT b.manager, SUM(f.net_flow)::float8 AS v FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
                WHERE f.bas_dd >= '2025-12-01' AND f.bas_dd <= '{END}' AND e.category = '해외주식' AND ({_ex.THEME}) = 'S&P500' GROUP BY 1""").set_index("manager")["v"]
results.append(("② S&P500 지수 상품 추정 순유입(TIGER·KODEX)", f"{spf['미래에셋자산운용'] / 1e12:.1f} / {spf['삼성자산운용'] / 1e12:.1f}조", "9.9 / 4.8조", "-",
                "O" if f"{spf['미래에셋자산운용'] / 1e12:.1f} / {spf['삼성자산운용'] / 1e12:.1f}" == "9.9 / 4.8" else "X"))
check("② 해외주식 사례 결론 문장", "", "해외주식 전체에서 TIGER와 KODEX의 격차는 {D0:.1f}%p → {D1:.1f}%p로 좁혀졌지만, ", ("앱",))
check("② 순유입 문장의 단서", "", "순유입은 설정·환매 합계라 한 회사 고객이 다른 회사로 옮겨 갔다는 뜻은 아닙니다", ("앱",))


# ── 앱 ② 최근 1년 경쟁 현황: 11개 유형의 KODEX·최대 경쟁사(삼성 외 개별 운용사) 월말 점유율, 앱 파일 = DB 직접 계산 ──
sys.path.insert(0, str(ROOT / "src"))
from export_app_data import BRAND_EXTRA  # noqa: E402  (내보내기와 같은 보완 매핑)
y1 = query(f"""
    WITH c AS (SELECT e.isu_cd, COALESCE(b.manager, x.manager, '미확인') AS manager,
                      CASE WHEN e.sub_category IN {P} THEN '파킹형' WHEN e.category = '단기자금' THEN '단기채' ELSE e.category END AS cat
               FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand LEFT JOIN (VALUES {BRAND_EXTRA}) AS x(brand, manager) ON x.brand = e.brand WHERE {NOC})
    SELECT d.bas_dd::text AS dd, c.cat, c.manager, SUM(d.net_asset)::float8 AS na
    FROM fact_etf_daily d JOIN c USING (isu_cd) WHERE d.bas_dd IN ('2025-11-28', '{END}') GROUP BY 1, 2, 3""")
ysh = y1.pivot_table(index=["cat", "dd"], columns="manager", values="na", aggfunc="sum").fillna(0)
ysh = ysh.div(ysh.sum(axis=1), axis=0) * 100
mm_ = pd.read_csv(ROOT / "app" / "data" / "market_monthly_mgr.csv")
ash = mm_.pivot_table(index=["cat", "dd"], columns="manager", values="net_asset", aggfunc="sum").fillna(0)
ash = ash.div(ash.sum(axis=1), axis=0) * 100
results.append(("② 1년 전 기준일 = 2025년 11월 마지막 거래일", mm_["dd"].min(), "2025-11-28", "-",
                "O" if mm_["dd"].min() == str(query("SELECT MAX(bas_dd) FROM fact_etf_daily WHERE bas_dd < '2025-12-01'").iloc[0, 0]) == "2025-11-28" else "X"))
results.append(("② 운용사 미확인 비중(2026.11 말)", f"{(y1[(y1.manager == '미확인') & (y1.dd == END)].na.sum() / y1[y1.dd == END].na.sum() * 100):.3f}%", "< 0.1%", "-",
                "O" if y1[(y1.manager == "미확인") & (y1.dd == END)].na.sum() / y1[y1.dd == END].na.sum() < 0.001 else "X"))
for c_ in sorted(ysh.index.get_level_values(0).unique()):
    comp_db = ysh.loc[(c_, END)].drop("삼성자산운용").idxmax()
    comp_app = ash.loc[(c_, END)].drop("삼성자산운용").idxmax()
    vals_db = [float(round(ysh.loc[(c_, d), m], 2)) for d in ("2025-11-28", END) for m in ("삼성자산운용", comp_db)]
    vals_app = [float(round(ash.loc[(c_, d), m], 2)) for d in ("2025-11-28", END) for m in ("삼성자산운용", comp_app)]
    results.append((f"② {c_}: 최대 경쟁사·KODEX/경쟁사 점유율(1년 전, 현재) 앱 = DB", f"{comp_app} {vals_app}", f"{comp_db} {vals_db}", "-",
                    "O" if comp_db == comp_app and vals_db == vals_app else "X"))
# 선두가 바뀐 유형: 1년 전과 지금 앞선 쪽이 다른 유형, 지금 선두가 처음 이어지기 시작한 월말
ym = query(f"""
    WITH c AS (SELECT e.isu_cd, COALESCE(b.manager, x.manager, '미확인') AS manager,
                      CASE WHEN e.sub_category IN {P} THEN '파킹형' WHEN e.category = '단기자금' THEN '단기채' ELSE e.category END AS cat
               FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand LEFT JOIN (VALUES {BRAND_EXTRA}) AS x(brand, manager) ON x.brand = e.brand WHERE {NOC}),
         m AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily WHERE bas_dd BETWEEN '2025-11-01' AND '{END}' GROUP BY date_trunc('month', bas_dd))
    SELECT d.bas_dd::text AS dd, c.cat, c.manager, SUM(d.net_asset)::float8 AS na
    FROM fact_etf_daily d JOIN c USING (isu_cd) JOIN m ON m.dd = d.bas_dd GROUP BY 1, 2, 3""")
ymp = ym.pivot_table(index=["cat", "dd"], columns="manager", values="na", aggfunc="sum").fillna(0)
flips = []
for c_ in ymp.index.get_level_values(0).unique():
    t_ = ymp.loc[c_]; comp_ = t_.loc[END].drop("삼성자산운용").idxmax()
    lead = t_["삼성자산운용"] > t_[comp_]
    if lead.iloc[0] != lead.iloc[-1]:
        run = (lead == lead.iloc[-1])[::-1].cumprod()[::-1]
        flips.append(f"{c_}:{'KODEX→경쟁사' if lead.iloc[0] else '경쟁사→KODEX'}:{run[run.astype(bool)].index.min()[:7]}:{int(lead.sum())}/{len(lead)}")
# 리츠·인프라 선두 구간(월말, DB). 2026.12.10 분류 보완 전에는 AI·전력 인프라 주식 ETF가 섞여 "KODEX → 미래에셋 역전"으로 보였음.
# 보완 후에는 13개 월말 모두 미래에셋이 앞섬 → 요약 카드에 '순위가 뒤바뀐 시장'이 없어야 함
_t = ymp.loc["리츠·인프라"]; _ld = (_t["삼성자산운용"] > _t["미래에셋자산운용"]).map({True: "K", False: "T"})
_runs = [f"{g.index[0][:7]}~{g.index[-1][:7]}:{g.iloc[0]}" for _, g in _ld.groupby((_ld != _ld.shift()).cumsum())]
results.append(("② 리츠·인프라 선두 구간(월말)", " / ".join(_runs), "2025-11~2026-11:T", "-", "O" if _runs == ["2025-11~2026-11:T"] else "X"))
results.append(("② 1년 전과 지금 선두가 다른 유형", "; ".join(flips) or "없음", "없음", "-", "O" if not flips else "X"))
print("선두 전환:", flips)
# ② 시장 규모 차트: 2026.11 말 유형별 상위 3개사(앱 파일) = DB, 상위 3개사 + 그 외 = 유형 전체
for c_ in sorted(ysh.index.get_level_values(0).unique()):
    db_t = y1[(y1.cat == c_) & (y1.dd == END)].groupby("manager").na.sum().sort_values(ascending=False)
    ap_t = mm_[(mm_.cat == c_) & (mm_.dd == END)].groupby("manager").net_asset.sum().sort_values(ascending=False)
    ok = db_t.index[:3].tolist() == ap_t.index[:3].tolist() and abs(ap_t.iloc[:3].sum() + ap_t.iloc[3:].sum() - db_t.sum()) < 1e3
    results.append((f"② {c_}: 상위 3개사 앱 = DB, 3개사 + 그 외 = 유형 전체", f"{ap_t.index[:3].tolist()} {ap_t.sum() / 1e12:.3f}조", f"{db_t.index[:3].tolist()} {db_t.sum() / 1e12:.3f}조", "-", "O" if ok else "X"))
# ② 1년 추이 차트: 상위 3개사(2026.11 말 순위) + 그 외 4개 선의 양 끝값 앱 파일 = DB, 매달 4개 선 합 = 100%
ymsh = ymp.div(ymp.sum(axis=1), axis=0) * 100
for c_ in sorted(ymsh.index.get_level_values(0).unique()):
    t_db = ymsh.loc[c_]; t_ap = ash.loc[c_]
    m3_db = t_db.loc[END].sort_values(ascending=False).index[:3].tolist(); m3_ap = t_ap.loc[END].sort_values(ascending=False).index[:3].tolist()
    def ends(t, m3):
        ln = [t[m] for m in m3] + [100 - t[m3].sum(axis=1)]
        return [float(round(v.iloc[i], 1)) for v in ln for i in (0, -1)], max(abs(sum(v.iloc[k] for v in ln) - 100) for k in range(len(t)))
    e_db, s_db = ends(t_db, m3_db); e_ap, s_ap = ends(t_ap, m3_ap)
    results.append((f"② {c_}: 1년 추이 4개 선 양 끝값 앱 = DB, 매달 합 100%", f"{e_ap}", f"{e_db}", "-",
                    "O" if m3_db == m3_ap and e_db == e_ap and len(t_ap) == 13 and s_ap < 1e-9 else "X"))
# ② KODEX 순위(개별 운용사 전체 기준, 2026.11 말): DB = 앱 파일, 1위 유형 수, 1위가 아닌 유형 중 최대 시장
rk_db = {c_: int((ymsh.loc[(c_, END)] > ymsh.loc[(c_, END), "삼성자산운용"]).sum()) + 1 for c_ in ymsh.index.get_level_values(0).unique()}
rk_ap = {c_: int((ash.loc[(c_, END)] > ash.loc[(c_, END), "삼성자산운용"]).sum()) + 1 for c_ in ash.index.get_level_values(0).unique()}
na_end = y1[y1.dd == END].groupby("cat").na.sum()
big_ = max((c_ for c_ in rk_db if rk_db[c_] > 1), key=lambda c_: na_end[c_])
results.append(("② 유형별 KODEX 순위 앱 = DB", str(sorted(rk_ap.items())), str(sorted(rk_db.items())), "-", "O" if rk_ap == rk_db else "X"))
results.append(("② KODEX 1위 유형 수 / 1위가 아닌 유형", f"{sum(v == 1 for v in rk_db.values())}개 / {sorted(c_ for c_ in rk_db if rk_db[c_] > 1)}", "7개 / 해외주식·원자재·리츠·인프라·외화단기자금", "-",
                "O" if sum(v == 1 for v in rk_db.values()) == 7 and sorted(c_ for c_ in rk_db if rk_db[c_] > 1) == sorted(["해외주식", "원자재", "리츠·인프라", "외화단기자금"]) else "X"))
_k = ash.loc[("해외주식", END), "삼성자산운용"], ash.loc[("해외주식", "2025-11-28"), "삼성자산운용"]
_r = ash.loc[("해외주식", END), "미래에셋자산운용"], ash.loc[("해외주식", "2025-11-28"), "미래에셋자산운용"]
_gt = (f"{_r[1] - _k[1]:.1f}", f"{_r[0] - _k[0]:.1f}"); _gd = (f"{round(_r[1], 1) - round(_k[1], 1):.1f}", f"{round(_r[0], 1) - round(_k[0], 1):.1f}")
# 2026.12.10 분류 보완 후: 실제 격차 24.0 → 22.0, 화면 숫자끼리 뺀 값 23.9 → 22.0 → 요약 문장은 숫자 없이 "1년 전보다 좁혀졌습니다"
results.append(("② 요약 해외주식 격차(실제 ≠ 화면 숫자 차이면 요약에 숫자 생략)", f"{_gt[0]}%p → {_gt[1]}%p", f"{_gd[0]}%p → {_gd[1]}%p (실제 24.0 → 22.0, 화면 23.9 → 22.0)", "-", "O" if _gt == ("24.0", "22.0") and _gd == ("23.9", "22.0") else "X"))
results.append(("② 1위가 아닌 유형 중 가장 큰 시장(요약 첫 항목)", f"{big_} {na_end[big_] / 1e12:.1f}조", "해외주식 110.1조", "-", "O" if big_ == "해외주식" and f"{na_end[big_] / 1e12:.1f}" == "110.1" else "X"))
# ① 주요 경쟁사 표의 원천: 주간 개별 운용사 파일의 삼성·유형 합계 = 기존 주간 파일 (75주 전체)
wmm = pd.read_csv(ROOT / "app" / "data" / "market_weekly_mgr.csv"); wk_ = pd.read_csv(ROOT / "app" / "data" / "market_weekly.csv")
d_tot = (wmm.groupby(["week", "cat"])[["net_asset", "net_flow"]].sum() - wk_.groupby(["week", "cat"])[["net_asset", "net_flow"]].sum()).abs().max().max()
d_sam = (wmm[wmm.manager == "삼성자산운용"].groupby(["week", "cat"])[["net_asset", "net_flow"]].sum() - wk_[wk_.mgr == "삼성자산운용"].groupby(["week", "cat"])[["net_asset", "net_flow"]].sum()).abs().max().max()
results.append(("① 주간 개별 운용사 파일: 유형 합계·삼성 = 기존 주간 파일(전 주)", f"최대 차이 {d_tot:.0f}원 / {d_sam:.0f}원", "0 / 0", "-", "O" if d_tot < 1 and d_sam < 1 else "X"))
k_now = ysh.xs(END, level=1)["삼성자산운용"]
results.append(("② 현재 KODEX 점유율 = ① 1단계 (파킹형·국내주식·해외주식)", f"{k_now['파킹형']:.1f} / {k_now['국내주식']:.1f} / {k_now['해외주식']:.1f}", "52.2 / 44.3 / 25.7", "-",
                "O" if (round(k_now['파킹형'], 1), round(k_now['국내주식'], 1), round(k_now['해외주식'], 1)) == (52.2, 44.3, 25.7) else "X"))

# ── 제안 ①의 실제 사례: 2026년 11월 경보 (보고서 4쪽, 앱 ②) ──
MO, MN = "2026-10-30", END
tn = query(f"""SELECT d.bas_dd::text AS dd, e.sub_category AS sub, {MGR} AS mgr, SUM(d.net_asset)::float8 AS na
               FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
               WHERE d.bas_dd IN ('{MO}', '{MN}') AND e.sub_category IN {P} GROUP BY 1, 2, 3""")
g = tn.pivot_table(index=["dd", "sub"], columns="mgr", values="na", aggfunc="sum").fillna(0)
tot_ = g.sum(axis=1)
ks = g["삼성자산운용"] / tot_ * 100
check("11월 머니마켓 시장 규모", (round(tot_[(MO, "머니마켓")] / 1e12, 2), round(tot_[(MN, "머니마켓")] / 1e12, 2)),
      f"{tot_[(MO, '머니마켓')] / 1e12:.2f}조 → {tot_[(MN, '머니마켓')] / 1e12:.2f}조", ("보고서",))
check("11월 머니마켓 내 KODEX 점유율", (round(ks[(MO, "머니마켓")], 2), round(ks[(MN, "머니마켓")], 2)),
      f"{ks[(MO, '머니마켓')]:.1f}% → {ks[(MN, '머니마켓')]:.1f}%", ("보고서",))
w0 = tot_[MO] / tot_[MO].sum()
w1 = tot_[MN] / tot_[MN].sum()
within = (w0 + w1) / 2 * (ks[MN] - ks[MO])
for sub_, lab in [("머니마켓", "머니마켓형"), ("CD금리", "CD금리형")]:
    check(f"11월 하락 기여 {sub_}", round(within[sub_], 2), f"{lab} {abs(within[sub_]):.1f}%p", ("보고서",))
k_tot = g["삼성자산운용"].groupby(level=0).sum() / tot_.groupby(level=0).sum() * 100
check("11월 KODEX 전체 점유율", (round(k_tot[MO], 2), round(k_tot[MN], 2)),
      f"{k_tot[MO]:.1f}% → {k_tot[MN]:.1f}%(−{k_tot[MO] - k_tot[MN]:.1f}%p)", ("보고서",))
fd = query("""SELECT isu_cd, bas_dd::text AS dd, net_flow::float8 AS nf FROM v_etf_flow_daily
              WHERE isu_cd IN ('488770', '0043B0', '455890') AND bas_dd BETWEEN '2026-11-01' AND '2026-11-30'""")
mf = fd.groupby("isu_cd")["nf"].sum() / 1e8
ind_n = one("""SELECT SUM(net_val) FROM fact_etf_investor WHERE isu_cd = '488770' AND investor = '개인'
               AND bas_dd BETWEEN '2026-11-01' AND '2026-11-30'""") / 1e8
day = fd.set_index(["isu_cd", "dd"])["nf"] / 1e8
check("KODEX 머니마켓 11월 순유출", round(mf["488770"]), f"순유출 {abs(mf['488770']):,.0f}억", ("보고서",))
check("KODEX 머니마켓 11월 순유출(앱 사례·README)", round(mf["488770"]), f"{abs(mf['488770']):,.0f}억이 빠졌", ("앱", "README"))
check("KODEX 머니마켓 11월 개인 순매수", round(ind_n), f"{ind_n:,.0f}억 순매수", ("보고서", "앱"))
# 11월 사례: 순자산은 11/25, 상장좌수는 11/26에 줄어듦 (KRX 반영 시점 차이). 날짜별 거래대금·개인 순매수는 원래 날짜대로
mmd = query("""SELECT bas_dd::text AS dd, list_shrs::float8 AS s, nav::float8 AS nav, net_asset::float8 AS na, trd_val::float8 AS tv
               FROM fact_etf_daily WHERE isu_cd = '488770' AND bas_dd BETWEEN '2026-11-24' AND '2026-11-26'""").set_index("dd")
na_drop = (mmd.loc["2026-11-24", "na"] - mmd.loc["2026-11-25", "na"]) / 1e8
sh_drop = mmd.loc["2026-11-25", "s"] - mmd.loc["2026-11-26", "s"]
check("KODEX 머니마켓 11/25 순자산 감소", round(na_drop), f"순자산은 11/25에 {na_drop:,.0f}억 줄었", ("앱", "README"))
check("KODEX 머니마켓 11/25 순자산 감소(보고서)", round(na_drop), f"순자산은 11월 25일 {na_drop:,.0f}억 줄었", ("보고서",))
check("KODEX 머니마켓 11/26 상장좌수 감소", round(sh_drop), f"상장좌수가 {sh_drop / 1e4:,.0f}만 좌 줄었", ("앱", "보고서", "README"))
check("11/26 좌수 감소 × 26일 NAV = 상장좌수 기준 추정 순유출", round(day[("488770", "2026-11-26")]), f"NAV로 환산 {abs(day[('488770', '2026-11-26')]):,.0f}억", ("앱",))
check("11/26 좌수 감소 × 26일 NAV(보고서·README)", round(day[("488770", "2026-11-26")]), f"NAV 환산 {abs(day[('488770', '2026-11-26')]):,.0f}억", ("보고서", "README"))
check("좌수 감소 × NAV 직접 계산", round(sh_drop * mmd.loc["2026-11-26", "nav"] / 1e8), f"{abs(day[('488770', '2026-11-26')]):,.0f}억", ("앱",))
# 앱 사례에 표시하는 역사적 최댓값을 전체 거래일 DB와 앱용 300억 이상 집계에서 별도로 계산한다.
peak_sql = query("""SELECT bas_dd::text AS dd, net_flow::float8 AS nf FROM v_etf_flow_daily
                    WHERE isu_cd = '488770' AND bas_dd BETWEEN '2025-06-01' AND '2026-11-26'
                    ORDER BY net_flow ASC NULLS LAST, bas_dd LIMIT 1""").iloc[0]
big = pd.read_csv(ROOT / "app/data/etf_bigdays.csv", dtype={"isu_cd": str})
mm = big[(big["isu_cd"] == "488770") & big["bas_dd"].between("2025-06-01", "2026-11-26")]
peak_app = mm.loc[mm["net_flow"].idxmin()]
results.append(("11월 사례 비교 기간 최대 추정 순유출(날짜·원 단위)", (peak_sql.dd, round(peak_sql.nf)),
                (peak_app.bas_dd, round(peak_app.net_flow)), "앱",
                "O" if peak_sql.dd == peak_app.bas_dd and round(peak_sql.nf) == round(peak_app.net_flow) else "X"))
ind25, ind26 = [one(f"""SELECT SUM(net_val) FROM fact_etf_investor WHERE isu_cd = '488770' AND investor = '개인' AND bas_dd = '{d}'""") / 1e8 for d in ("2026-11-25", "2026-11-26")]
tv25, tv26 = mmd.loc["2026-11-25", "tv"] / 1e8, mmd.loc["2026-11-26", "tv"] / 1e8
check("11/25·26 장내 총거래대금", (round(tv25), round(tv26)), f"장내 총거래대금({tv25:,.0f}억·{tv26:,.0f}억)", ("앱", "보고서", "README"))
check("11/25·26 개인 순매수", (round(ind25), round(ind26)), f"(+{ind25:,.0f}억·+{ind26:,.0f}억", ("앱", "보고서", "README"))
# 반영 시점: 파킹형 상장좌수 변화일에 그날 순자산 = 다음 날 상장좌수 × NAV (오차 0.3% 이내)
tm = query("""SELECT f.isu_cd, f.bas_dd, f.list_shrs::float8 AS s, f.nav::float8 AS nav, f.net_asset::float8 AS na FROM fact_etf_daily f
              JOIN dim_etf d USING (isu_cd) WHERE d.sub_category IN ('머니마켓','CD금리','KOFR') AND f.bas_dd >= '2025-06-01' ORDER BY 1, 2""")
tm["sxn_next"] = tm.groupby("isu_cd")["s"].shift(-1) * tm.groupby("isu_cd")["nav"].shift(-1)
tm["ds"] = tm.groupby("isu_cd")["s"].diff().fillna(0)
tch = tm[(tm["ds"] != 0) & tm["sxn_next"].notna() & (tm["na"] > 1e10)]
n_ok = int(((tch["na"] - tch["sxn_next"]).abs() / tch["na"] < 0.003).sum())
check("반영 시점: 순자산 = 다음 날 좌수×NAV 일치 건수", (n_ok, len(tch)), f"상장좌수 변화일 {len(tch):,}건 중 {n_ok:,}건({n_ok / len(tch) * 100:.1f}%)", ("앱", "README"))
check("TIGER 머니마켓 11월 순유입", round(mf["0043B0"]), f"+{mf['0043B0']:,.0f}억", ("보고서",))
check("TIGER 머니마켓 11/19 추정 순유입(보고서)", round(day[("0043B0", "2026-11-19")]), f"11월 19일 추정 순유입 {day[('0043B0', '2026-11-19')]:,.0f}억", ("보고서",))
check("RISE 머니마켓 11월 순유입", round(mf["455890"]), f"+{mf['455890']:,.0f}억", ("보고서",))
# 머니마켓형: 시장 확대·KODEX 점유율 하락·개인 순매수가 겹친 달 (KODEX 머니마켓 상장 다음 달부터)
mm = query("SELECT month, manager, SUM(net_asset)::float8 AS na FROM v_monthly WHERE sub_category = '머니마켓' GROUP BY 1, 2")
mmp = mm.pivot_table(index="month", columns="manager", values="na", aggfunc="sum").fillna(0)
mi = query("""SELECT DATE_TRUNC('month', i.bas_dd)::date AS month, SUM(i.net_val) FILTER (WHERE i.investor = '개인')::float8 AS ind
              FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd) JOIN dim_brand b ON b.brand = e.brand
              WHERE e.sub_category = '머니마켓' AND b.manager = '삼성자산운용' GROUP BY 1""").set_index("month")["ind"]
mf_m = query("""SELECT month, SUM(net_flow)::float8 AS nf FROM v_monthly
                WHERE sub_category = '머니마켓' AND manager = '삼성자산운용' GROUP BY 1""").set_index("month")["nf"]
dd_ = pd.DataFrame({"mkt": mmp.sum(axis=1).diff(), "sh": (mmp["삼성자산운용"] / mmp.sum(axis=1)).diff(), "ind": mi, "nf": mf_m}).dropna()
dd_ = dd_[pd.to_datetime(dd_.index) >= "2024-09-01"]
down = dd_[dd_.sh < 0]
n_in = int((down.nf >= 0).sum())
shrink = down[(down.nf < 0) & (down.mkt < 0)]
grow_out = [str(x)[:7] for x in down[(down.nf < 0) & (down.mkt > 0)].index]
check("머니마켓 KODEX 점유율 하락 달", f"{len(down)}/{len(dd_)}", f"KODEX 점유율이 떨어진 달은 {len(dd_)}개월 중 {len(down)}번", REPORT_README)
check("하락 달 중 KODEX 순유입", n_in, f"{n_in}번은 KODEX에도 돈이 들어왔지만 경쟁사가 더 빨리 컸", REPORT_README)
check("하락 달 중 시장 축소·KODEX 유출", len(shrink), f"{len(shrink)}번은 분기말·반기말에 시장 전체가 줄며", REPORT_README)
results.append(("시장 축소 달이 분기말·반기말 월", ", ".join(str(x)[:7] for x in shrink.index), "3·6·9·12월", "-",
                "O" if all(pd.Timestamp(x).month in (3, 6, 9, 12) for x in shrink.index) else "X"))
results.append(("시장 확대인데 KODEX 순유출 달", ", ".join(grow_out), "2026-11 하나", "-", "O" if grow_out == ["2026-11"] else "X"))
check("하락 달 모두 개인 순매수", int((down.ind > 0).sum()), f"{len(down)}번 모두 개인은 KODEX 머니마켓을 순매수", REPORT_README)
check("하락 달 중 시장 확대·순유출(보고서 4쪽)", len(grow_out), f"하락한 {len(down)}개월 중 시장이 커졌는데 KODEX가 순유출된 달은 이번 한 번", ("보고서",))
oth = query("""SELECT e.isu_nm, SUM(v.net_flow) AS f FROM v_etf_flow_daily v JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category = '머니마켓' AND v.bas_dd BETWEEN '2026-11-01' AND '2026-11-30'
                 AND e.isu_nm IN ('ACE 머니마켓액티브', '1Q 머니마켓액티브') GROUP BY 1""")
results.append(("ACE·1Q 11월 순유출", ", ".join(f"{r.isu_nm} {float(r.f) / 1e8:,.0f}억" for r in oth.itertuples()), "둘 다 음수", "-",
                "O" if len(oth) == 2 and (oth.f.astype(float) < 0).all() else "X"))
check("ACE·1Q도 순유출 표기", "", "ACE·1Q도 순유출", REPORT_README)
# 조건을 줄이면 숫자가 달라짐(문장에 조건을 모두 적어야 하는 이유): 개인 순매수+점유율 하락만 / 시장 확대+순유출만
ref("개인 순매수 + 점유율 하락만", int(((dd_.ind > 0) & (dd_.sh < 0)).sum()))
ref("시장 확대 + KODEX 순유출만", ", ".join(str(x)[:7] for x in dd_[(dd_.mkt > 0) & (dd_.nf < 0)].index))
mk_g = (mmp.sum(axis=1).loc[pd.Timestamp(MN).replace(day=1).date()] - mmp.sum(axis=1).loc[pd.Timestamp(MO).replace(day=1).date()]) / 1e8
check("11월 머니마켓 시장 증가", round(mk_g), f"머니마켓형 시장은 {mk_g:,.0f}억 커졌", ("보고서", "앱"))
# KB 4주 점유율 경보 횟수 (앱 주간 데이터 기준)
wk = pd.read_csv(ROOT / "app" / "data" / "weekly.csv")
wsh = wk.groupby(["week", "mgr"])["net_asset"].sum().unstack()
kb4 = (wsh["KB자산운용"] / wsh.sum(axis=1) * 100).diff(4).dropna()
on = kb4 > 0.5
ref("KB 4주 +0.5%p 초과 주 (옛 경보 기준)", f"{on.sum()}/{len(kb4)}")
# 점검 알림: KODEX 4주 −1%p 이상 하락 (앱 ②는 같은 계산을 매번 실행)
k4 = (wsh["삼성자산운용"] / wsh.sum(axis=1) * 100).diff(4).dropna()
kon = k4 <= -1.0
kep = kon & ~kon.shift(1, fill_value=False)
eid = kep.cumsum()[kon]
miss = sum(not (on[g.index]).any() for _, g in eid.groupby(eid))
check("KODEX 알림 해당 주", f"{kon.sum()}/{len(k4)}", f"75주 중 {kon.sum()}주, 묶으면 {int(kep.sum())}건(그중 {miss}건은 'KB 4주 +0.5%p' 기준이면 놓침)", ("보고서",))
check("11/30 KODEX 4주 변화", round(k4.iloc[-1], 2), f"KODEX 점유율 4주간 {k4.iloc[-1]:.1f}%p로 알림".replace("-", "−"), ("보고서",))
check("11/30 KB 4주 변화", round(kb4.iloc[-1], 2), f"KB 4주간 +{kb4.iloc[-1]:.1f}%p", ("보고서",))
# 주식 급락 다음 달 유입 사례 (상관은 약함)
pf = query(f"SELECT month::text AS m, SUM(net_flow)::float8 / 1e12 AS f FROM v_monthly WHERE sub_category IN {P} GROUP BY 1").set_index("m")["f"]
check("주식 급락 다음 달 유입 사례", (round(pf["2026-08-01"], 2), round(pf["2026-11-01"], 2)),
      f"8월 {pf['2026-08-01']:+.1f}조, 26.10 급락 → 11월 {pf['2026-11-01']:+.1f}조".replace("-", "−"), ("보고서",))


# ── 연령대별 검색어 구성 (네이버 데이터랩 연령대별 엑셀, 보고서 2-4·4쪽, 앱 ①·④) ──
try:
    from analysis_06_age_search import load_all, summary
    ag = summary(load_all())
    for lab in ag.index:
        check(f"{lab} 파킹통장÷파킹형ETF", round(ag.loc[lab, "파킹통장÷파킹형ETF"], 1), f"{lab} {ag.loc[lab, '파킹통장÷파킹형ETF']:.0f}배", ("보고서",))
    check("CMA÷파킹통장 범위", (round(ag["CMA÷파킹통장"].min(), 2), round(ag["CMA÷파킹통장"].max(), 2)),
          f"파킹통장의 {ag['CMA÷파킹통장'].min():.2f}~{ag['CMA÷파킹통장'].max():.2f}배", ("보고서",))
except (IndexError, FileNotFoundError):
    results.append(("연령대별 검색", "-", "원본 엑셀 없음", "-", "건너뜀"))

# ── 유튜브 "파킹통장" 검색 상위 50건 중 파킹형 ETF 영상 수 (보고서 4쪽, 앱 요약 제안 ②) ──
try:
    from youtube_search_check import summarize
    _, yt = summarize()
    check("유튜브 '파킹통장' 설명란에만 파킹형 ETF", yt["파킹통장"]["desc_only"], f'설명란에서만 파킹형 ETF를 언급한 영상은 "파킹통장" {yt["파킹통장"]["desc_only"]}건', ("보고서",))
    for q_ in ["파킹통장", "파킹통장 비교", "파킹형 ETF"]:
        check(f"유튜브 '{q_}' 상위 50건 중 파킹형 ETF 제목", yt[q_]["etf"], f'"{q_}" {yt[q_]["etf"]}건', ("보고서", "README"))
except FileNotFoundError:
    results.append(("유튜브 검색", "-", "수집 결과 없음", "-", "건너뜀"))
check("보고서 작성자 이름", "이승태", "이승태 · 2026.12", ("보고서",))

# ── 국내 상장 ETF 전체 주간 점검 (앱 ② 1단계): 빠짐·중복 없이 집계됐는지, 분해 등식이 모든 주차에서 맞는지 ──
mkw = pd.read_csv(ROOT / "app" / "data" / "market_weekly.csv", parse_dates=["week", "dd"])
dima_ = pd.read_csv(ROOT / "app" / "data" / "etf_dim_all.csv", dtype={"isu_cd": str})
results.append(("전 종목 유형 매핑 중복 없음", int(dima_["isu_cd"].duplicated().sum()), "0", "-", "O" if not dima_["isu_cd"].duplicated().any() else "X"))
n_db = one(f"SELECT COUNT(DISTINCT isu_cd) FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) WHERE d.bas_dd >= '2025-06-02' AND {NOC}")
results.append(("전 종목 수(DB vs 앱 매핑)", f"{int(n_db)} / {len(dima_)}", "같음", "-", "O" if int(n_db) == len(dima_) else "X"))
db_tot = query(f"""SELECT d.bas_dd, SUM(d.net_asset)::float8 AS na FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd)
                  WHERE {NOC} AND d.bas_dd IN (SELECT MAX(bas_dd) FROM fact_etf_daily WHERE bas_dd >= '2025-06-02' GROUP BY DATE_TRUNC('week', bas_dd)) GROUP BY 1""")
db_tot["bas_dd"] = pd.to_datetime(db_tot["bas_dd"])
cmp_ = mkw.groupby("dd")["net_asset"].sum().to_frame("app").join(db_tot.set_index("bas_dd")["na"].rename("db"))
results.append(("주말 전체 순자산(앱 = DB, 전 주차)", f"{len(cmp_)}주, 최대 차이 {(cmp_['app'] - cmp_['db']).abs().max():,.0f}원", "차이 < 1만원", "-",
                "O" if (cmp_["app"] - cmp_["db"]).abs().max() < 1e4 else "X"))
pk_ = weekly_ = pd.read_csv(ROOT / "app" / "data" / "weekly.csv", parse_dates=["week"]).groupby("week")["net_asset"].sum()
pk_m = mkw[mkw["cat"] == "파킹형"].groupby("week")["net_asset"].sum()
results.append(("파킹형 주말 순자산(전체 점검 = 파킹형 점검)", f"최대 차이 {(pk_m - pk_).abs().max():,.0f}원", "차이 < 1만원", "-",
                "O" if (pk_m - pk_).abs().max() < 1e4 else "X"))
T_ = mkw.pivot_table(index="week", columns="cat", values="net_asset", aggfunc="sum").fillna(0)
K_ = mkw[mkw["mgr"] == "삼성자산운용"].pivot_table(index="week", columns="cat", values="net_asset", aggfunc="sum").reindex(index=T_.index, columns=T_.columns).fillna(0)
def dec_(t0, t1, k0, k1):
    w0, w1 = t0 / t0.sum(), t1 / t1.sum()
    s0, s1 = (k0 / t0).where(t0 > 0, 0.0), (k1 / t1).where(t1 > 0, 0.0)
    wi, mx = (w0 + w1) / 2 * (s1 - s0) * 100, (w1 - w0) * (s0 + s1) / 2 * 100
    return k0.sum() / t0.sum() * 100, k1.sum() / t1.sum() * 100, wi, mx
errs = []
for i_ in range(4, len(T_)):
    a_, b_ = T_.index[i_ - 4], T_.index[i_]
    S0, S1, wi, mx = dec_(T_.loc[a_], T_.loc[b_], K_.loc[a_], K_.loc[b_])
    errs.append(abs(S1 - S0 - wi.sum() - mx.sum()))
results.append(("분해 등식(유형 안 효과 + 시장 구성 효과 = 전체 변화), 선택 가능한 전 주차", f"{len(errs)}주, 최대 오차 {max(errs):.1e}%p", "< 1e-9", "-", "O" if max(errs) < 1e-9 else "X"))
# 자동 해석 규칙(앱 ① 운용사·상품 카드): 점유율 하락 + KODEX 추정 순유입액 ≥ 0 이면 순자산 증감으로 나눔 (예전에는 모두 '경쟁사가 더 빨리 큼')
F_ = mkw[mkw["mgr"] == "삼성자산운용"].pivot_table(index="week", columns="cat", values="net_flow", aggfunc="sum").reindex(index=T_.index, columns=T_.columns).fillna(0)
cls_ = []
for i_ in range(4, len(T_)):
    a_, b_ = T_.index[i_ - 4], T_.index[i_]
    kf_ = F_.loc[T_.index[i_ - 3]:b_].sum()
    for c_ in T_.columns:
        t0_, t1_, k0_, k1_ = T_.loc[a_, c_], T_.loc[b_, c_], K_.loc[a_, c_], K_.loc[b_, c_]
        if t0_ <= 0 or t1_ <= 0 or k1_ / t1_ >= k0_ / t0_ or kf_[c_] < 0:
            continue
        cls_.append("both" if (k1_ < k0_ and t1_ - k1_ < t0_ - k0_) else "k_fell" if k1_ < k0_ else "faster")
cn_ = pd.Series(cls_).value_counts()
results.append(("자동 해석: 순유입인데 점유율 하락한 유형·주", f"{len(cls_)}건 = 경쟁사가 더 빨리 큼 {cn_.get('faster', 0)} + 둘 다 감소 {cn_.get('both', 0)} + KODEX만 감소 {cn_.get('k_fell', 0)}",
                "둘 다 감소 32", "-", "O" if cn_.get("both", 0) == 32 else "X"))
check("자동 해석 문구: 둘 다 감소", "", "순유입됐지만 KODEX·경쟁사 순자산이 모두 줄었고 KODEX 감소율이 더 큼", ("앱",))
check("자동 해석 문구: KODEX만 감소", "", "순유입됐지만 KODEX 순자산은 줄고 경쟁사 순자산은 늘었음", ("앱",))
cc_ = (K_.loc[:, "커버드콜"], T_.loc[:, "커버드콜"])
w27 = T_.index[T_.index.get_loc(pd.Timestamp("2026-11-23"))]
w23 = T_.index[T_.index.get_loc(w27) - 4]
results.append(("11/27 커버드콜: KODEX·경쟁사 순자산 모두 감소", f"KODEX {K_.loc[w23, '커버드콜'] / 1e12:.2f}→{K_.loc[w27, '커버드콜'] / 1e12:.2f}조, 경쟁사 {(T_ - K_).loc[w23, '커버드콜'] / 1e12:.2f}→{(T_ - K_).loc[w27, '커버드콜'] / 1e12:.2f}조",
                "둘 다 감소", "-", "O" if K_.loc[w27, "커버드콜"] < K_.loc[w23, "커버드콜"] and (T_ - K_).loc[w27, "커버드콜"] < (T_ - K_).loc[w23, "커버드콜"] else "X"))
# 보고서 기준일(일별)로 다시 계산: 저금리 유지기·11월·최근 1년
def at_(dd):
    return query(f"""SELECT CASE WHEN e.sub_category IN {P} THEN '파킹형' WHEN e.category = '단기자금' THEN '단기채' ELSE e.category END AS cat,
                            SUM(d.net_asset)::float8 AS na, COALESCE(SUM(d.net_asset) FILTER (WHERE b.manager = '삼성자산운용'), 0)::float8 AS k
                     FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
                     WHERE d.bas_dd = '{dd}' AND {NOC} GROUP BY 1""").set_index("cat")
def mn_(v):
    return f"{v:.2f}".replace("-", "−")  # 보고서는 빼기 기호(−)를 씀


def dec_d(a_, b_):
    A, B = at_(a_), at_(b_)
    ix = A.index.union(B.index); A, B = A.reindex(ix).fillna(0), B.reindex(ix).fillna(0)
    return dec_(A["na"], B["na"], A["k"], B["k"])
for nm_, a_, b_, docs_ in [("저금리 유지기", "2025-06-30", "2026-07-15", ("보고서", "README")), ("11월", "2026-10-30", "2026-11-30", ("보고서",)), ("최근 1년", "2025-11-28", "2026-11-30", ("보고서",))]:
    S0, S1, wi, mx = dec_d(a_, b_)
    results.append((f"전체 시장 {nm_}: 하락 기여 1위", f"{wi.idxmin()} {wi.min():+.3f}%p (2위 {wi.sort_values().index[1]} {wi.sort_values().iloc[1]:+.3f})", "파킹형", "-", "O" if wi.idxmin() == "파킹형" else "X"))
    results.append((f"전체 시장 {nm_}: 분해 등식 오차", f"{abs(S1 - S0 - wi.sum() - mx.sum()):.1e}", "< 1e-9", "-", "O" if abs(S1 - S0 - wi.sum() - mx.sum()) < 1e-9 else "X"))
    if nm_ == "저금리 유지기":
        check("전체 시장 저금리 유지기 KODEX 점유율", (round(S0, 2), round(S1, 2)), f"{S0:.1f}% → {S1:.1f}%", docs_)
        check("전체 시장 저금리 유지기 파킹형 기여", round(wi["파킹형"], 2), f"파킹형 {mn_(wi['파킹형'])}%p", docs_)
        check("전체 시장 저금리 유지기 2위", round(wi.sort_values().iloc[1], 2), f"{wi.sort_values().index[1]} {mn_(wi.sort_values().iloc[1])}%p", docs_)
    if nm_ == "11월":
        check("전체 시장 11월 파킹형 기여", round(wi["파킹형"], 2), f"11월 {mn_(wi['파킹형'])}%p", ("보고서",))
        check("전체 시장 11월 KODEX 점유율(2쪽 0단계)", (round(S0, 2), round(S1, 2)), f"{S0:.1f}% → {S1:.1f}%로 올랐지만", ("보고서",))
        check("전체 시장 11월 2위(2쪽 0단계)", round(wi.sort_values().iloc[1], 2), f"2위 {wi.sort_values().index[1]} {mn_(wi.sort_values().iloc[1])}%p", ("보고서",))
        _, _, wi4, _ = dec_(T_.iloc[-5], T_.iloc[-1], K_.iloc[-5], K_.iloc[-1])
        check("앱 최근 4주(11/06→11/30) 파킹형 기여(2쪽 0단계)", round(wi4["파킹형"], 2), f"최근 4주(11/06 → 11/30)로는 파킹형 {mn_(wi4['파킹형'])}%p", ("보고서",))
    if nm_ == "최근 1년":
        check("전체 시장 최근 1년 파킹형 기여", round(wi["파킹형"], 2), f"최근 1년 {mn_(wi['파킹형'])}%p", ("보고서",))

# ── ① 거래일 점검: 큰 날의 순자산 대비 비율·그날까지의 유출 비율 순위(앱 파일) = DB 일별 자료로 다시 계산 ──
_dd = query("""SELECT f.bas_dd, f.isu_cd, f.net_flow::float8 AS fl, f.net_asset::float8 AS na
               FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN ('머니마켓','CD금리','KOFR') AND f.bas_dd >= '2025-05-01' ORDER BY 2, 1""")
_dd["bas_dd"] = pd.to_datetime(_dd["bas_dd"])
_dd["r"] = _dd["fl"] / _dd.groupby("isu_cd")["na"].shift(1)
_dd = _dd[_dd["bas_dd"] >= "2025-06-01"].copy()
_dd["rank"] = _dd.groupby("isu_cd")["r"].transform(lambda x: [int((x.iloc[:i + 1] <= v).sum()) for i, v in enumerate(x)])
_dd["n"] = _dd.groupby("isu_cd").cumcount() + 1
_bg = pd.read_csv(ROOT / "app" / "data" / "etf_bigdays.csv", dtype={"isu_cd": str}, parse_dates=["bas_dd"])
_m = _bg.merge(_dd, on=["bas_dd", "isu_cd"], how="left")
_ok = (len(_m) == int((_dd["fl"].abs() >= 3e10).sum()) and ((_m["pct_na"] - (_m["r"] * 100).round(2)).abs().fillna(0) < 0.011).all()
       and (_m["out_rank"] == _m["rank"]).all() and (_m["n_hist"] == _m["n"]).all())
_c = _m[(_m["isu_cd"] == "488770") & (_m["bas_dd"] == "2026-11-26")].iloc[0]
results.append(("① 큰 날 순자산 대비 비율·유출 비율 순위(앱 파일 = DB 재계산, 전 행)", f"{len(_m)}행 · 11/26 {_c['pct_na']}% {_c['out_rank']}/{_c['n_hist']}",
                f"11/26 {_c['r'] * 100:.2f}% {_c['rank']}/{_c['n']}", "-", "O" if _ok else "X"))

# ── ① 파킹형 '평소와 비교': 4주 추정 순유입 ÷ 시작 순자산, 같은 길이 구간 중 순위 (앱 파일 = DB SQL 창 함수로 재계산, 전 행) ──
_fu = pd.read_csv(ROOT / "app" / "data" / "flow_unusual.csv", dtype={"isu_cd": str}, parse_dates=["dd"])
_parts = []
for _L in sorted(_fu["n_days"].unique()):
    _parts.append(query(f"""
        WITH t AS (SELECT DISTINCT bas_dd FROM fact_etf_daily WHERE bas_dd >= '2025-04-01'),
             p AS (SELECT e.isu_cd, b.manager FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand WHERE e.sub_category IN ('머니마켓','CD금리','KOFR')),
             g AS (SELECT t.bas_dd, p.isu_cd, COALESCE(f.net_flow, 0)::float8 AS fl, COALESCE(f.net_asset, 0)::float8 AS na
                   FROM t CROSS JOIN p LEFT JOIN v_etf_flow_daily f ON f.bas_dd = t.bas_dd AND f.isu_cd = p.isu_cd
                   UNION ALL
                   SELECT t.bas_dd, 'KODEX_PARK', COALESCE(SUM(f.net_flow), 0)::float8, COALESCE(SUM(f.net_asset), 0)::float8
                   FROM t LEFT JOIN v_etf_flow_daily f ON f.bas_dd = t.bas_dd AND f.isu_cd IN (SELECT isu_cd FROM p WHERE manager = '삼성자산운용')
                   GROUP BY t.bas_dd),
             w AS (SELECT bas_dd, isu_cd, SUM(fl) OVER (PARTITION BY isu_cd ORDER BY bas_dd ROWS {_L - 1} PRECEDING) AS s,
                          LAG(na, {_L}) OVER (PARTITION BY isu_cd ORDER BY bas_dd) AS na0,
                          COUNT(*) OVER (PARTITION BY isu_cd ORDER BY bas_dd ROWS {_L - 1} PRECEDING) AS k
                   FROM g)
        SELECT bas_dd, isu_cd, {_L} AS n_days, s / na0 * 100 AS r FROM w WHERE k = {_L} AND na0 > 0 AND bas_dd >= '2025-06-02'"""))
_win = pd.concat(_parts)
_win["bas_dd"] = pd.to_datetime(_win["bas_dd"])
_bad = 0
for _, _r in _fu.iterrows():
    _h = _win[(_win["isu_cd"] == _r["isu_cd"]) & (_win["n_days"] == _r["n_days"]) & (_win["bas_dd"] <= _r["dd"])]
    _cur = _h.loc[_h["bas_dd"] == _r["dd"], "r"]
    if (_cur.empty or abs(round(float(_cur.iloc[0]), 2) - _r["pct"]) > 0.011 or len(_h) != _r["n_hist"]
            or int((_h["r"] <= _cur.iloc[0] + 1e-12).sum()) != _r["out_rank"] or int((_h["r"] >= _cur.iloc[0] - 1e-12).sum()) != _r["in_rank"]):
        _bad += 1
_k = _fu[(_fu["isu_cd"] == "KODEX_PARK") & (_fu["dd"] == "2026-11-30")].iloc[0]
_c = _fu[(_fu["isu_cd"] == "459580") & (_fu["dd"] == "2026-11-30")].iloc[0]
results.append(("① 파킹형 평소와 비교: 4주 비율·과거 순위(앱 파일 = DB 재계산, 전 행)",
                f"{len(_fu)}행 중 불일치 {_bad} · 11/30 KODEX 파킹형 {_k['pct']}% {_k['out_rank']}/{_k['n_hist']}, CD금리액티브 {_c['pct']}% {_c['out_rank']}/{_c['n_hist']}",
                "11/30 KODEX 파킹형 -2.9% 50/366, CD금리액티브 -10.0% 6/366 (앱 화면)", "-",
                "O" if _bad == 0 and (round(_k["pct"], 1), _k["out_rank"], _k["n_hist"], round(_c["pct"], 1), _c["out_rank"]) == (-2.9, 50, 366, -10.0, 6) else "X"))

# ── ③ 파킹형 알림 기준 사후 검증(1%p): DB 주말 순자산으로 다시 계산 ──
_w = query("""WITH d AS (SELECT f.bas_dd, DATE_TRUNC('week', f.bas_dd)::date AS wk, b.manager, f.net_asset::float8 AS na
                         FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
                         WHERE e.sub_category IN ('머니마켓','CD금리','KOFR') AND f.bas_dd >= '2025-06-01'),
                   l AS (SELECT wk, MAX(bas_dd) AS dd FROM d GROUP BY 1)
              SELECT d.wk, SUM(na) FILTER (WHERE manager = '삼성자산운용') / SUM(na) * 100 AS s FROM d JOIN l ON l.wk = d.wk AND l.dd = d.bas_dd GROUP BY 1 ORDER BY 1""")
_s = _w.set_index("wk")["s"].astype(float)
_c4, _f4 = _s.diff(4), _s.shift(-4) - _s
_on, _off = (_c4 <= -1) & _c4.notna(), (_c4 > -1) & _c4.notna()
_a, _b = _f4[_on].dropna(), _f4[_off].dropna()
_m3 = (int((_a < 0).sum()), len(_a), int((_b < 0).sum()), len(_b), round(_a.mean(), 2), round(_b.mean(), 2))
results.append(("③ 알림 기준 사후 검증(1%p): 더 하락·건수·평균, 알림 없던 주 (DB 재계산)", str(_m3), "8/18, 35/53, +0.21, -0.30 (앱 화면)", "-",
                "O" if _m3 == (8, 18, 35, 53, 0.21, -0.30) else "X"))

# ── 옛 결론 문구가 남아 있는지 ──
STALE = ["하루 순환매", "하루 순설정", "순환매일", "순설정일", "11월 26일은 왜", "그날도 개인은", "거의 같다", "최대 시장", "주간 점검에 안 걸", "개인 62%", "62%가 개인", "브랜드 경쟁이 승부처", "12월은 해외주식", "연금 계좌 적립 캠페인", "해외 대표 상품으로 앞세워", "선점사가 1위", "시장보다 덜 늘어남", "③ 자금 흐름과 금리", "④ 누가 넣나", "⑥ 부록", "KB 1%", "13~27%", "보수에 민감.", "법인 자금 방어에 가장 취약", "1위는 지키지만 격차는 정체",
         "최저 보수 경쟁사로 이동", "보수가 낮은 경쟁 상품으로 옮겨가며 점유율이 정체", "−0.38조", "-0.38조",
         "장외 설정 추정", "장외로 들어오는", "[성명]", "장외 자금에서는", "장외 몫", "장외 법인 자금",
         "가장 큰 수혜", "최대 수혜", "환매 건", "하루 환매 5,201", "하루 설정 5,635", "사람이 더 많은 쪽", "왜 줄었고 어떻게 되찾을지", "점유율을 움직이는 것은 개인 매수가 아니라", "격차는 줄지 않", "이후 줄지 않았", "아직 되찾지 못했다", "개인 매수로 설명되지 않는 돈", "ETF가 거의 없음", "반복되는 질문", "파킹형 ETF 영상 0건", "나은 쪽으로 확대", "기관·법인 자금 중심", "27개월 중 처음", "경쟁사 점유율 상승 알림", "상세 방문자 중", "개인이 순매수했는데도 점유율이 떨어진 달", "11월, 개인은 샀지만 KODEX 머니마켓에서는", "콘텐츠 비교 실험", "콘텐츠 실험", "하루 5,201억 환매 한 건", "점유율이 빠진 곳은 개인 고객이", "누구의 돈", "자금이 따라옴", "더 크게 작용", "점유율 차이의 원인", "모르는 사람을 데려오", "영업팀에 지정", "개인 외 자금 (기관·법인)", "1.62조 빠", "1.61조 들어", "개인 매수가 줄었는지", "개인 매수 밖의 큰 자금", "개인 외 자금이 움직인", "개인 돈인지 개인 외 자금인지", "기관·법인 자금 경쟁력", "개인 외 87%", "개인 외 84%", "새로 생긴 좌수", "그 밖의 돈", "27개월 중 6번", "11월뿐", "이번뿐", "개인 외 자금 확보", "개인 외 자금 (상품", "수백억뿐", "반기말 기관·법인 환매", "자사만", "단독 유출", "개인 외 몫", "나머지 돈에서는", "나머지 87%", "나머지 돈의"]
for d, t in DOCS.items():
    for s in STALE:
        if t is not None and s in t:
            results.append(("옛 문구 잔존", "", s, d, "X"))

df = pd.DataFrame(results, columns=["항목", "재계산 값", "문서에서 찾은 표현", "문서", "일치"])
pd.set_option("display.width", 220)
pd.set_option("display.max_rows", 200)
print(df.to_string(index=False))
bad = df[df["일치"] == "X"]
skip = int((df["일치"] == "건너뜀").sum())
print(f"\n검사 {len(df)}건, 불일치 {len(bad)}건" + (f", 문서가 없어 건너뜀 {skip}건" if skip else ""))
sys.exit(1 if len(bad) else 0)
