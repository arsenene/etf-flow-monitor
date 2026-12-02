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

# 8) 부록: ETF 시장 전체 유형별 순자산(기준일)·2026 재인상기 순유입, 운용사별 (단기자금은 파킹형/단기채로 분리)
save("market_category", f"""
    WITH c AS (
        SELECT e.isu_cd, {MGR} AS mgr,
               CASE WHEN e.sub_category IN {P} THEN '파킹형(머니마켓·CD·KOFR)'
                    WHEN e.category = '단기자금' THEN '단기채'
                    ELSE e.category END AS cat
        FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand),
    na AS (SELECT c.cat, c.mgr, SUM(d.net_asset) AS net_asset, COUNT(*) AS n
           FROM fact_etf_daily d JOIN c USING (isu_cd)
           WHERE d.bas_dd = (SELECT MAX(bas_dd) FROM fact_etf_daily) GROUP BY 1, 2),
    fl AS (SELECT c.cat, c.mgr, SUM(f.net_flow) AS flow_rehike
           FROM v_etf_flow_daily f JOIN c USING (isu_cd)
           WHERE f.bas_dd BETWEEN '2026-07-16' AND '2026-11-30' GROUP BY 1, 2)
    SELECT COALESCE(na.cat, fl.cat) AS cat, COALESCE(na.mgr, fl.mgr) AS mgr,
           COALESCE(na.n, 0) AS n, COALESCE(na.net_asset, 0) AS net_asset, COALESCE(fl.flow_rehike, 0) AS flow_rehike
    FROM na FULL JOIN fl ON fl.cat = na.cat AND fl.mgr = na.mgr ORDER BY 1, 2""")

# 9) 부록: 해외주식 테마별 운용사 순자산·최근 12개월 순유입 (테마는 종목명 규칙)
THEME = """CASE
    WHEN e.isu_nm ~ 'S&P500' AND e.isu_nm !~ '배당|커버드|레버|채권|혼합|TR|동일|성장|가치|에너지|헬스|금융|산업' THEN 'S&P500'
    WHEN e.isu_nm ~ '나스닥100' AND e.isu_nm !~ '커버드|레버|채권|혼합' THEN '나스닥100'
    WHEN e.isu_nm ~ '배당' THEN '배당'
    WHEN e.isu_nm ~ '반도체|HBM|AI|인공지능|테크|TOP7|TOP10|매그니피센트' THEN '테크·반도체·AI'
    WHEN e.isu_nm ~ '중국|차이나|항셍|홍콩' THEN '중국'
    WHEN e.isu_nm ~ '인도' THEN '인도'
    WHEN e.isu_nm ~ '일본|닛케이|TOPIX' THEN '일본'
    ELSE '기타 해외' END"""
save("appx_theme", f"""
    WITH t AS (SELECT e.isu_cd, {THEME} AS theme, COALESCE(b.manager, '기타') AS mgr
               FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand WHERE e.category = '해외주식'),
         na AS (SELECT isu_cd, net_asset FROM fact_etf_daily WHERE bas_dd = (SELECT MAX(bas_dd) FROM fact_etf_daily)),
         fl AS (SELECT isu_cd, SUM(net_flow) AS f12 FROM v_etf_flow_daily WHERE bas_dd >= '2025-12-01' GROUP BY 1)
    SELECT t.theme, t.mgr, COUNT(na.isu_cd) AS n, COALESCE(SUM(na.net_asset), 0) AS net_asset, COALESCE(SUM(fl.f12), 0) AS flow_12m
    FROM t LEFT JOIN na USING (isu_cd) LEFT JOIN fl USING (isu_cd) GROUP BY 1, 2 ORDER BY 1, 2""")

# 10) 부록: 대표 상품 최근 1년 개인 장내 순매수 (해외주식 투자자 데이터는 fact_etf_investor_appx, 순자산 0.1조 이상 87종목)
save("appx_retail", """
    SELECT e.isu_cd, e.isu_nm, SUM(i.net_val) FILTER (WHERE i.investor = '개인') AS ind_1y
    FROM fact_etf_investor_appx i JOIN dim_etf e USING (isu_cd)
    WHERE i.bas_dd > DATE '2026-11-30' - 365 AND i.isu_cd IN ('379800','360750','379810','133690','489250','458730')
    GROUP BY 1, 2""")

# 11) 부록: 파킹형 vs 해외주식 월간 순유입률 (전월말 순자산 대비 %)
save("appx_cycle", f"""
    WITH me AS (SELECT DATE_TRUNC('month', bas_dd)::date AS m, MAX(bas_dd) AS dd FROM fact_etf_daily GROUP BY 1),
         c AS (SELECT isu_cd, CASE WHEN sub_category IN {P} THEN '파킹형' WHEN category = '해외주식' THEN '해외주식' END AS g FROM dim_etf),
         f AS (SELECT DATE_TRUNC('month', f.bas_dd)::date AS m, c.g, SUM(f.net_flow) AS flow
               FROM v_etf_flow_daily f JOIN c USING (isu_cd) WHERE c.g IS NOT NULL GROUP BY 1, 2),
         a AS (SELECT me.m, c.g, SUM(d.net_asset) AS na FROM me JOIN fact_etf_daily d ON d.bas_dd = me.dd
               JOIN c USING (isu_cd) WHERE c.g IS NOT NULL GROUP BY 1, 2)
    SELECT f.m AS month, f.g, f.flow / LAG(a.na) OVER (PARTITION BY f.g ORDER BY f.m) * 100 AS rate
    FROM f JOIN a USING (m, g) ORDER BY 1""")

# 11-2) 부록: 해외주식 운용사별 월말 순자산 (점유율 추이)
save("appx_share_trend", f"""
    WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily GROUP BY DATE_TRUNC('month', bas_dd))
    SELECT DATE_TRUNC('month', d.bas_dd)::date AS month,
           CASE WHEN b.manager IN ('삼성자산운용', '미래에셋자산운용', '한국투자신탁운용') THEN b.manager ELSE '기타' END AS mgr,
           SUM(d.net_asset) AS net_asset
    FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.category = '해외주식' GROUP BY 1, 2 ORDER BY 1""")

# 12) 부록: 해외주식(87종목) 월별 개인 순매수
save("appx_monthly_ind", """
    SELECT DATE_TRUNC('month', bas_dd)::date AS month, SUM(net_val) FILTER (WHERE investor = '개인') AS ind
    FROM fact_etf_investor_appx GROUP BY 1 ORDER BY 1""")

meta = query("SELECT MAX(bas_dd) AS asof, COUNT(*) AS rows FROM fact_etf_daily").iloc[0]
last_rate = query("""SELECT series, (ARRAY_AGG(value ORDER BY bas_dd DESC))[1] AS v
                     FROM fact_rate WHERE series IN ('base_rate','cd91','kofr') GROUP BY 1""")
json.dump({"asof": str(meta["asof"]), "daily_rows": int(meta["rows"]),
           **{r.series: float(r.v) for r in last_rate.itertuples()}},
          open(OUT / "meta.json", "w", encoding="utf-8"), ensure_ascii=False)
print("meta.json", meta.to_dict())
