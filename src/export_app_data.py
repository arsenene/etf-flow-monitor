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
import pandas as pd  # noqa: E402

OUT = ROOT / "app" / "data"
OUT.mkdir(parents=True, exist_ok=True)
P = "('머니마켓','CD금리','KOFR')"
MGR = """CASE WHEN b.manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN b.manager ELSE '기타' END"""
# 유형 비교(②·① 1단계)에서 빼는 유형: 통화선물 3종(달러·엔, 11/30 약 0.13조). 0.1조 시장이 'KODEX 1위 유형 수'를 늘리지 않도록 11개 유형만 비교
NO_CAT = "e.category <> '통화'"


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

# 2-1) 주간 점검용: 종목별 주간 순유입·개인 장내 순매수, 그리고 하루 300억 이상 큰 설정·환매일 목록 (원본 일별 행은 내보내지 않음)
save("etf_weekly", f"""
    WITH f AS (SELECT DATE_TRUNC('week', f.bas_dd)::date AS week, f.isu_cd, SUM(f.net_flow) AS net_flow
               FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-06-01' GROUP BY 1, 2),
         i AS (SELECT DATE_TRUNC('week', i.bas_dd)::date AS week, i.isu_cd, SUM(i.net_val) AS ind
               FROM fact_etf_investor i JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN {P} AND i.bas_dd >= '2025-06-01' AND i.investor = '개인' GROUP BY 1, 2)
    SELECT f.week, f.isu_cd, f.net_flow, i.ind FROM f LEFT JOIN i USING (week, isu_cd) ORDER BY 1, 2""")
# 큰 날마다 그 상품의 평소 범위와 비교: 전 거래일 순자산 대비 비율, 2025.06.01부터 그날까지(그 시점에 알 수 있던 자료만) 하루 유출 비율 순위
save("etf_bigdays", f"""
    WITH d AS (SELECT f.bas_dd, f.isu_cd, f.net_flow,
                      LAG(f.net_asset) OVER (PARTITION BY f.isu_cd ORDER BY f.bas_dd) AS na_prev
               FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
               WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-05-01'),
         r AS (SELECT bas_dd, isu_cd, net_flow, net_flow / NULLIF(na_prev, 0) AS ratio FROM d WHERE bas_dd >= '2025-06-01')
    SELECT r.bas_dd, r.isu_cd, r.net_flow, ROUND((r.ratio * 100)::numeric, 2) AS pct_na,
           (SELECT COUNT(*) FROM r r2 WHERE r2.isu_cd = r.isu_cd AND r2.bas_dd <= r.bas_dd AND r2.ratio <= r.ratio) AS out_rank,
           (SELECT COUNT(*) FROM r r2 WHERE r2.isu_cd = r.isu_cd AND r2.bas_dd <= r.bas_dd) AS n_hist
    FROM r WHERE ABS(r.net_flow) >= 3e10 ORDER BY 1, 2""")

# 2-2) 거래일 점검 누적 흐름 차트: 세부 유형 × 운용사(4개 묶음) 일별 추정 순유입 합계 (종목별 일별 행은 내보내지 않음)
save("daily_sub_mgr", f"""
    SELECT f.bas_dd, e.sub_category, {MGR} AS mgr, SUM(f.net_flow) AS net_flow
    FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-06-01' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")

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

# 6-2) 금리 국면별 순자산 점유율: 국면 직전 거래일 → 국면 마지막 거래일 (순유입 몫은 대형 설정에 민감해 점유율로 판단)
save("regime_share", f"""
    WITH r(name, s, e, ord) AS (VALUES
        ('2022 인상기', DATE '2022-04-14', DATE '2023-01-31', 1), ('고금리 유지', DATE '2023-02-01', DATE '2024-10-10', 2),
        ('인하기', DATE '2024-10-11', DATE '2025-06-30', 3), ('저금리 유지', DATE '2025-07-01', DATE '2026-07-15', 4),
        ('2026 재인상기', DATE '2026-07-16', DATE '2026-11-30', 5)),
    d AS (SELECT f.bas_dd, {MGR} AS mgr, SUM(f.net_asset) AS na
          FROM fact_etf_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
          WHERE e.sub_category IN {P} GROUP BY 1, 2),
    pts AS (SELECT r.ord, r.name, 'start' AS pt, (SELECT MAX(bas_dd) FROM d WHERE bas_dd < r.s) AS dd FROM r
            UNION ALL SELECT r.ord, r.name, 'end', (SELECT MAX(bas_dd) FROM d WHERE bas_dd <= r.e) FROM r)
    SELECT pts.ord, pts.name, pts.pt, pts.dd, d.mgr, d.na / SUM(d.na) OVER (PARTITION BY pts.ord, pts.pt) * 100 AS share
    FROM pts JOIN d ON d.bas_dd = pts.dd ORDER BY 1, 3, 5""")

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
        FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand WHERE {NO_CAT}),
    na AS (SELECT c.cat, c.mgr, SUM(d.net_asset) AS net_asset, COUNT(*) AS n
           FROM fact_etf_daily d JOIN c USING (isu_cd)
           WHERE d.bas_dd = '2026-11-30' GROUP BY 1, 2),  -- 앱 ②는 2026.11.30 고정 사례 (주간 갱신과 무관)
    fl AS (SELECT c.cat, c.mgr, SUM(f.net_flow) AS flow_rehike
           FROM v_etf_flow_daily f JOIN c USING (isu_cd)
           WHERE f.bas_dd BETWEEN '2026-07-16' AND '2026-11-30' GROUP BY 1, 2)
    SELECT COALESCE(na.cat, fl.cat) AS cat, COALESCE(na.mgr, fl.mgr) AS mgr,
           COALESCE(na.n, 0) AS n, COALESCE(na.net_asset, 0) AS net_asset, COALESCE(fl.flow_rehike, 0) AS flow_rehike
    FROM na FULL JOIN fl ON fl.cat = na.cat AND fl.mgr = na.mgr ORDER BY 1, 2""")

# 8-2) 국내 상장 ETF 전체 주간 점검: 종목별 주말 순자산·주간 추정 순유입(상장좌수 변화 × NAV) → 유형·운용사 주간 집계
#      주말 = 그 주의 마지막 거래일(시장 전체 기준). 그날 행이 없는 종목(상장폐지 등)은 순자산 0으로 본다.
CAT = f"""CASE WHEN e.sub_category IN {P} THEN '파킹형' WHEN e.category = '단기자금' THEN '단기채' ELSE e.category END"""
ew_all = query(f"""
    WITH wk AS (SELECT DATE_TRUNC('week', bas_dd)::date AS week, MAX(bas_dd) AS dd
                FROM fact_etf_daily WHERE bas_dd >= '2025-06-02' GROUP BY 1),
         na AS (SELECT wk.week, d.isu_cd, d.net_asset FROM fact_etf_daily d JOIN wk ON d.bas_dd = wk.dd),
         fl AS (SELECT DATE_TRUNC('week', bas_dd)::date AS week, isu_cd, SUM(net_flow) AS net_flow
                FROM v_etf_flow_daily WHERE bas_dd >= '2025-06-02' GROUP BY 1, 2)
    SELECT COALESCE(na.week, fl.week) AS week, COALESCE(na.isu_cd, fl.isu_cd) AS isu_cd,
           COALESCE(na.net_asset, 0)::float8 AS net_asset, COALESCE(fl.net_flow, 0)::float8 AS net_flow
    FROM na FULL JOIN fl ON fl.week = na.week AND fl.isu_cd = na.isu_cd ORDER BY 1, 2""")
# dim_brand에 없는 브랜드의 운용사 (DB는 그대로 두고 ②의 개별 운용사 집계에서만 보완. 기존 분석은 이들을 '기타'로 묶으므로 영향 없음)
BRAND_EXTRA = ", ".join(f"('{b}', '{m}')" for b, m in [
    ("TIME", "타임폴리오자산운용"), ("MIDAS", "마이다스에셋자산운용"), ("IBK", "IBK자산운용"), ("HK", "흥국자산운용"),
    ("파워", "교보악사자산운용"), ("마이티", "DB자산운용"), ("에셋플러스", "에셋플러스자산운용"), ("UNICORN", "현대자산운용"),
    ("DAISHIN", "대신자산운용"), ("FOCUS", "브이아이자산운용"), ("DS", "DS자산운용"), ("아이엠에셋", "아이엠에셋자산운용"),
    ("TREX", "유리자산운용"), ("KCGI", "KCGI자산운용"), ("더제이", "더제이자산운용")])

# 8-3) ② 최근 1년 경쟁 현황: 월말(그 달 마지막 거래일) 유형 × 실제 운용사 순자산, 2025.11 ~ 2026.11 (13개 시점)
#      '기타'로 묶지 않은 개별 운용사 단위 → 유형별 최대 경쟁사를 고르고 같은 회사를 과거까지 추적
save("market_monthly_mgr", f"""
    WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily
                WHERE bas_dd BETWEEN '2025-11-01' AND '2026-11-30' GROUP BY DATE_TRUNC('month', bas_dd))
    SELECT d.bas_dd AS dd, {CAT} AS cat, COALESCE(b.manager, x.manager, '미확인') AS manager, SUM(d.net_asset)::float8 AS net_asset
    FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    LEFT JOIN (VALUES {BRAND_EXTRA}) AS x(brand, manager) ON x.brand = e.brand
    WHERE {NO_CAT}
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")

dim_all = query(f"""SELECT e.isu_cd, e.isu_nm, {CAT} AS cat, {MGR} AS mgr
                    FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand WHERE {NO_CAT} ORDER BY 1""")
ew_all = ew_all[ew_all["isu_cd"].isin(dim_all["isu_cd"])]  # 통화 3종 제외
dim_all = dim_all[dim_all["isu_cd"].isin(ew_all["isu_cd"])]
dim_all.to_csv(OUT / "etf_dim_all.csv", index=False, encoding="utf-8")
print(f"etf_dim_all.csv  {len(dim_all):,}행")
mw = ew_all.merge(dim_all[["isu_cd", "cat", "mgr"]], on="isu_cd", how="left", validate="many_to_one")
assert mw["cat"].notna().all(), "유형이 없는 종목이 있음"
mw = mw.groupby(["week", "cat", "mgr"], as_index=False)[["net_asset", "net_flow"]].sum()
wkd = query("SELECT DATE_TRUNC('week', bas_dd)::date AS week, MAX(bas_dd) AS dd FROM fact_etf_daily WHERE bas_dd >= '2025-06-02' GROUP BY 1")
mw = mw.merge(wkd, on="week", how="left", validate="many_to_one")[["week", "dd", "cat", "mgr", "net_asset", "net_flow"]]
mw.to_csv(OUT / "market_weekly.csv", index=False, encoding="utf-8", float_format="%.0f")
print(f"market_weekly.csv  {len(mw):,}행")
# 8-4) ① 2단계 "KODEX와 주요 경쟁사": 같은 주간 종목 데이터를 '기타'로 묶지 않은 실제 운용사로 집계 (원 단위, 삼성 합계는 market_weekly와 같음)
mgr_full = query(f"""SELECT e.isu_cd, COALESCE(b.manager, x.manager, '미확인') AS manager
                     FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand LEFT JOIN (VALUES {BRAND_EXTRA}) AS x(brand, manager) ON x.brand = e.brand""")
mwm = ew_all.merge(dim_all[["isu_cd", "cat"]], on="isu_cd", how="left", validate="many_to_one").merge(mgr_full, on="isu_cd", how="left", validate="many_to_one")
mwm = mwm.groupby(["week", "cat", "manager"], as_index=False)[["net_asset", "net_flow"]].sum()
mwm = mwm[(mwm["net_asset"] != 0) | (mwm["net_flow"] != 0)]
chk = mwm.groupby(["week", "cat"])[["net_asset", "net_flow"]].sum().sub(mw.groupby(["week", "cat"])[["net_asset", "net_flow"]].sum()).abs().max().max()
assert chk < 1, f"운용사 전체 집계와 market_weekly 합계가 다름: {chk}"
mwm.to_csv(OUT / "market_weekly_mgr.csv", index=False, encoding="utf-8", float_format="%.0f")
print(f"market_weekly_mgr.csv  {len(mwm):,}행 (미확인 비중 {mwm.loc[mwm.manager == '미확인', 'net_asset'].sum() / mwm['net_asset'].sum() * 100:.3f}%)")
# 종목별 파일은 크기를 줄이려고 백만 원 단위로 반올림해 저장 (점유율 분해는 위 market_weekly의 원 단위 값으로 계산)
ew_out = ew_all[(ew_all["net_asset"] != 0) | (ew_all["net_flow"] != 0)].copy()
ew_out[["net_asset", "net_flow"]] = (ew_out[["net_asset", "net_flow"]] / 1e6).round().astype("int64")
ew_out.rename(columns={"net_asset": "na_m", "net_flow": "flow_m"}).to_csv(OUT / "etf_weekly_all.csv", index=False, encoding="utf-8")
print(f"etf_weekly_all.csv  {len(ew_out):,}행 (백만 원)")

# 8-5) ① 파킹형 '평소 대비': 고른 주의 4주 추정 순유입액을 그 상품의 과거 같은 길이 구간과 비교
#      구간 = 앱의 4주(기준 주 4주 전의 다음 주 ~ 기준 주)에 들어간 거래일 L일. 비율 = 순유입 합 ÷ 구간 시작 전날 순자산.
#      과거 비교 = 2025.06.02 ~ 기준 주 마지막 거래일 사이에 끝나는 모든 L거래일 구간(하루씩 밀려 겹침, 그 시점에 알 수 있던 자료만).
#      out_rank 1 = 가장 큰 유출 비율, in_rank 1 = 가장 큰 유입 비율. 'KODEX_PARK' = KODEX 파킹형 상품 합계
pk = query(f"""SELECT f.bas_dd, f.isu_cd, COALESCE(f.net_flow, 0)::float8 AS net_flow, f.net_asset::float8 AS net_asset, b.manager
               FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
               WHERE e.sub_category IN {P} AND f.bas_dd >= '2025-04-01'""")
pk["bas_dd"] = pd.to_datetime(pk["bas_dd"])
days = pd.DatetimeIndex(sorted(query("SELECT DISTINCT bas_dd FROM fact_etf_daily WHERE bas_dd >= '2025-04-01'")["bas_dd"].pipe(pd.to_datetime)))
F = pk.pivot_table(index="bas_dd", columns="isu_cd", values="net_flow", aggfunc="sum").reindex(days).fillna(0.0)
NA = pk.pivot_table(index="bas_dd", columns="isu_cd", values="net_asset", aggfunc="sum").reindex(days).fillna(0.0)
kx = pk.loc[pk["manager"] == "삼성자산운용", "isu_cd"].unique()
F["KODEX_PARK"], NA["KODEX_PARK"] = F[kx].sum(axis=1), NA[kx].sum(axis=1)
wk_days = pd.Series(days, index=days).groupby(days.to_period("W-SUN")).max()  # 주 → 그 주 마지막 거래일
wk_days = wk_days[wk_days >= pd.Timestamp("2025-06-02")]
rows, h0 = [], pd.Timestamp("2025-06-02")
for i in range(4, len(wk_days)):
    end, prev_end = wk_days.iloc[i], wk_days.iloc[i - 4]
    L = int(((days > prev_end) & (days <= end)).sum())
    roll = F.rolling(L).sum()
    start = NA.shift(L)
    pct = (roll / start.where(start > 0)) * 100
    hist = pct[(pct.index >= h0) & (pct.index <= end)]
    cur = pct.loc[end]
    for cd in F.columns:
        if pd.isna(cur[cd]) or abs(roll.at[end, cd]) < 1e8:  # 1억 원 미만 흐름은 비교하지 않음
            continue
        hcd = hist[cd].dropna()
        rows.append(dict(week=end.to_period("W-SUN").start_time.date(), dd=end.date(), isu_cd=cd, n_days=L,
                         flow=roll.at[end, cd], na_start=start.at[end, cd], pct=round(cur[cd], 2),
                         out_rank=int((hcd <= cur[cd]).sum()), in_rank=int((hcd >= cur[cd]).sum()), n_hist=len(hcd)))
fu = pd.DataFrame(rows)
fu[["flow", "na_start"]] = fu[["flow", "na_start"]].round().astype("int64")
fu.to_csv(OUT / "flow_unusual.csv", index=False, encoding="utf-8")
print(f"flow_unusual.csv  {len(fu):,}행")

# 9) 부록: 해외주식 테마별 운용사 순자산·최근 12개월 순유입 (테마는 종목명 규칙)
#    S&P500 = 지수 추종 상품(환헤지·선물·액티브·ESG·엔화노출 포함). 배당·동일가중·섹터·스타일·모멘텀·버퍼 등 전략 상품은 제외
THEME = """CASE
    WHEN e.isu_nm ~ 'S&P500' AND e.isu_nm !~ '배당|커버드|레버|채권|혼합|TR|동일|성장|가치|에너지|헬스|금융|산업|테크놀로지|소비재|유틸리티|커뮤니케이션|모멘텀|GOLD|TOP10|버퍼' THEN 'S&P500'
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

# 9-2) ② 해외주식 사례: 테마별 KODEX·TIGER 순자산 (1년 전 월말·최근 월말, ② 경쟁 현황 표와 같은 두 날짜·같은 유형 분류)
save("appx_theme_gap", f"""
    WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily
                WHERE bas_dd BETWEEN '2025-11-01' AND '2026-11-30' GROUP BY DATE_TRUNC('month', bas_dd)),
         two AS (SELECT MIN(dd) AS dd FROM me UNION SELECT MAX(dd) FROM me)
    SELECT d.bas_dd AS dd, {THEME} AS theme, COUNT(*) AS n,
           SUM(d.net_asset)::float8 AS total,
           COALESCE(SUM(d.net_asset) FILTER (WHERE b.manager = '삼성자산운용'), 0)::float8 AS kodex,
           COALESCE(SUM(d.net_asset) FILTER (WHERE b.manager = '미래에셋자산운용'), 0)::float8 AS tiger
    FROM fact_etf_daily d JOIN two ON d.bas_dd = two.dd JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE ({CAT}) = '해외주식'
    GROUP BY 1, 2 ORDER BY 1, 2""")

# 10) 부록: 대표 상품 최근 1년 개인 장내 순매수 (해외주식 투자자 데이터는 fact_etf_investor_appx, 순자산 0.1조 이상 87종목)
save("appx_retail", """
    SELECT e.isu_cd, e.isu_nm, SUM(i.net_val) FILTER (WHERE i.investor = '개인') AS ind_1y
    FROM fact_etf_investor_appx i JOIN dim_etf e USING (isu_cd)
    WHERE i.bas_dd > DATE '2026-11-30' - 365 AND i.isu_cd IN ('379800','360750','379810','133690','489250','458730')
    GROUP BY 1, 2""")

# 11-2) 부록: 해외주식 운용사별 월말 순자산 (점유율 추이)
save("appx_share_trend", f"""
    WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily GROUP BY DATE_TRUNC('month', bas_dd))
    SELECT DATE_TRUNC('month', d.bas_dd)::date AS month,
           CASE WHEN b.manager IN ('삼성자산운용', '미래에셋자산운용', '한국투자신탁운용') THEN b.manager ELSE '기타' END AS mgr,
           SUM(d.net_asset) AS net_asset
    FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.category = '해외주식' GROUP BY 1, 2 ORDER BY 1""")

# 12) 연령대별 검색어 구성 (네이버 데이터랩 연령대별 엑셀 4개, 최근 12개월). 원본 엑셀이 없으면 기존 CSV 유지
try:
    from analysis_06_age_search import load_all, summary
    age = summary(load_all()).reset_index()
    age.to_csv(OUT / "age_search.csv", index=False, encoding="utf-8")
    print(f"age_search.csv  {len(age)}행")
except (IndexError, FileNotFoundError):
    print("age_search.csv  원본 엑셀 없음 → 건너뜀")

meta = query("SELECT MAX(bas_dd) AS asof, COUNT(*) AS rows FROM fact_etf_daily").iloc[0]
last_rate = query("""SELECT series, (ARRAY_AGG(value ORDER BY bas_dd DESC))[1] AS v
                     FROM fact_rate WHERE series IN ('base_rate','cd91','kofr') GROUP BY 1""")
json.dump({"asof": str(meta["asof"]), "daily_rows": int(meta["rows"]),
           **{r.series: float(r.v) for r in last_rate.itertuples()}},
          open(OUT / "meta.json", "w", encoding="utf-8"), ensure_ascii=False)
print("meta.json", meta.to_dict())
