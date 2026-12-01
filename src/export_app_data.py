"""Streamlit 앱용 집계 데이터 내보내기 → app/data/*.csv

KRX 원본은 내보내지 않고, 분석 결과(월별·주별 집계, 종목별 요약)만 내보낸다.
  python src/export_app_data.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT  # noqa: E402
from q import query  # noqa: E402

OUT = ROOT / "app" / "data"
OUT.mkdir(parents=True, exist_ok=True)
P = "('머니마켓','CD금리','KOFR')"
MGR = """CASE WHEN b.manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN b.manager ELSE '기타' END"""


def save(name, sql):
    df = query(sql)
    df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8")
    print(f"{name}.csv  {len(df):,}행")
    return df


# 1) 월별 운용사·세부유형 순유입·월말 순자산 (파킹형)
save("monthly", f"""
    SELECT m.month, {MGR.replace('b.manager', 'm.manager')} AS mgr, m.sub_category,
           SUM(m.net_flow) AS net_flow, SUM(m.net_asset) AS net_asset
    FROM v_monthly m WHERE m.sub_category IN {P} AND m.month >= '2022-01-01'
    GROUP BY 1, 2, 3 ORDER BY 1""")

# 2) 주별 운용사·세부유형 순자산(주말 기준)과 순유입 → 최근 4주 모니터링
save("weekly", f"""
    WITH d AS (
        SELECT f.bas_dd, DATE_TRUNC('week', f.bas_dd)::date AS wk, {MGR} AS mgr, e.sub_category,
               f.net_flow, f.net_asset
        FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
        WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-06-01'),
    last AS (SELECT wk, MAX(bas_dd) AS dd FROM d GROUP BY 1)
    SELECT d.wk AS week, d.mgr, d.sub_category,
           SUM(d.net_flow) AS net_flow,
           SUM(d.net_asset) FILTER (WHERE d.bas_dd = last.dd) AS net_asset
    FROM d JOIN last USING (wk) GROUP BY 1, 2, 3 ORDER BY 1""")

# 3) 금리 월평균 + 코스피200(KODEX 200) 월말 종가
save("rates", """
    SELECT month, series, value FROM v_rate_monthly
    WHERE month >= '2022-01-01' AND series IN ('base_rate','cd91','kofr','mmf7','cma','dep_lt6m')
    UNION ALL
    SELECT DATE_TRUNC('month', bas_dd)::date, 'k200', (ARRAY_AGG(close_prc ORDER BY bas_dd DESC))[1]
    FROM fact_etf_daily WHERE isu_cd = '069500' AND bas_dd >= '2021-12-01' GROUP BY 1
    ORDER BY 1""")

# 4) 종목별 요약 (상장 중인 파킹형 전체)
save("etf_summary", f"""
    WITH f AS (SELECT isu_cd, SUM(net_flow) AS flow FROM v_etf_flow_daily GROUP BY 1),
         i AS (SELECT isu_cd, SUM(net_val) FILTER (WHERE investor = '개인') AS ind,
                      SUM(net_val) FILTER (WHERE investor = '기타법인') AS corp FROM fact_etf_investor GROUP BY 1),
         liq AS (SELECT isu_cd, AVG(trd_val) AS trd_val, AVG(ABS(close_prc - nav) / nav) * 1e4 AS prem_bp
                 FROM fact_etf_daily WHERE bas_dd >= '2025-12-01' GROUP BY 1),
         na AS (SELECT isu_cd, net_asset FROM fact_etf_daily WHERE bas_dd = (SELECT MAX(bas_dd) FROM fact_etf_daily))
    SELECT e.isu_cd, e.isu_nm, {MGR} AS mgr, e.sub_category, e.first_seen AS listed,
           e.total_fee_bp / 100.0 AS fee_pct, na.net_asset, f.flow, i.ind, i.corp,
           liq.trd_val, liq.prem_bp
    FROM dim_etf e JOIN na USING (isu_cd) JOIN f USING (isu_cd)
    LEFT JOIN i USING (isu_cd) LEFT JOIN liq USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {P} ORDER BY na.net_asset DESC""")

# 5) 종목별 월간 순유입과 투자자별 순매수
save("etf_monthly", f"""
    WITH fl AS (SELECT DATE_TRUNC('month', bas_dd)::date AS month, isu_cd, SUM(net_flow) AS net_flow
                FROM v_etf_flow_daily GROUP BY 1, 2),
         iv AS (SELECT DATE_TRUNC('month', bas_dd)::date AS month, isu_cd,
                       SUM(net_val) FILTER (WHERE investor = '개인') AS ind,
                       SUM(net_val) FILTER (WHERE investor = '기타법인') AS corp,
                       SUM(net_val) FILTER (WHERE investor = '외국인') AS frgn
                FROM fact_etf_investor GROUP BY 1, 2)
    SELECT fl.month, fl.isu_cd, fl.net_flow, iv.ind, iv.corp, iv.frgn
    FROM fl JOIN dim_etf e USING (isu_cd) LEFT JOIN iv USING (month, isu_cd)
    WHERE e.sub_category IN {P} AND fl.month >= '2022-01-01' ORDER BY 1""")

# 6) 금리 국면별 운용사 순유입 (일 단위, 보고서 2-3과 동일 기준)
save("regimes", f"""
    WITH r(name, s, e, ord) AS (VALUES
        ('2022 인상기', DATE '2022-04-14', DATE '2023-01-31', 1), ('고금리 유지', DATE '2023-02-01', DATE '2024-10-10', 2),
        ('인하기', DATE '2024-10-11', DATE '2025-06-30', 3), ('저금리 유지', DATE '2025-07-01', DATE '2026-07-15', 4),
        ('2026 재인상기', DATE '2026-07-16', DATE '2026-11-30', 5))
    SELECT r.ord, r.name, r.s, r.e, {MGR} AS mgr, SUM(f.net_flow) AS net_flow
    FROM r JOIN v_etf_flow_daily f ON f.bas_dd BETWEEN r.s AND r.e
    JOIN dim_etf e ON e.isu_cd = f.isu_cd LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {P} GROUP BY 1, 2, 3, 4, 5 ORDER BY 1""")

# 7) 검색 관심 지수 (네이버 데이터랩, 주간, 마지막 불완전 주 제외)
save("search_weekly", """
    SELECT query, term, dt, value FROM fact_search
    WHERE freq = 'W' AND dt <= '2026-11-23' AND query IN ('brand', 'category') ORDER BY dt""")

meta = query("SELECT MAX(bas_dd) AS asof, COUNT(*) AS rows FROM fact_etf_daily").iloc[0]
last_rate = query("""SELECT series, (ARRAY_AGG(value ORDER BY bas_dd DESC))[1] AS v
                     FROM fact_rate WHERE series IN ('base_rate','cd91','kofr') GROUP BY 1""")
json.dump({"asof": str(meta["asof"]), "daily_rows": int(meta["rows"]),
           **{r.series: float(r.v) for r in last_rate.itertuples()}},
          open(OUT / "meta.json", "w", encoding="utf-8"), ensure_ascii=False)
print("meta.json", meta.to_dict())
