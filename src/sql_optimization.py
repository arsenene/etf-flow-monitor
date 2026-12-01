"""SQL 최적화 전후 비교 (fact_etf_daily 126만 행).

과제: "파킹형 ETF의 2026년 운용사별 월간 순유입" (실제 분석에서 반복 사용하는 쿼리)
  V0  원래 방식: 순유입 뷰(v_etf_flow_daily)를 그대로 조회
  V1  쿼리 재작성: 대상 종목·기간을 먼저 줄인 뒤 LAG 계산
  V2  V1 + 복합 인덱스 (isu_cd, bas_dd) INCLUDE (nav, list_shrs) → 정렬 생략, 인덱스만 읽기
  V3  일별 순유입을 미리 계산한 마트(materialized view) 조회

각 버전을 5회 실행해 EXPLAIN ANALYZE 실행시간 중앙값을 비교하고, 결과값이 모두 같은지 검증한다.
실행계획은 report/sql_opt/ 에 저장.
"""
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT, connect  # noqa: E402

OUT = ROOT / "report" / "sql_opt"
OUT.mkdir(parents=True, exist_ok=True)
RUNS = 5
PARKING = "('머니마켓','CD금리','KOFR')"

V0 = f"""
SELECT DATE_TRUNC('month', f.bas_dd) AS month, b.manager, SUM(f.net_flow) AS net_flow
FROM v_etf_flow_daily f
JOIN dim_etf e        ON e.isu_cd = f.isu_cd
LEFT JOIN dim_brand b ON b.brand  = e.brand
WHERE e.sub_category IN {PARKING}
  AND f.bas_dd >= DATE '2026-01-01'
GROUP BY 1, 2"""

# 2026-01-01 첫 거래일의 '전일' 좌수가 필요하므로 10일 앞부터 읽고 마지막에 잘라낸다
V1 = f"""
WITH target AS (
    SELECT e.isu_cd, b.manager
    FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN {PARKING}
),
d AS (
    SELECT d.bas_dd, d.isu_cd,
           (d.list_shrs - LAG(d.list_shrs) OVER (PARTITION BY d.isu_cd ORDER BY d.bas_dd)) * d.nav AS net_flow
    FROM fact_etf_daily d
    WHERE d.isu_cd IN (SELECT isu_cd FROM target)
      AND d.bas_dd >= DATE '2026-01-01' - 10
)
SELECT DATE_TRUNC('month', d.bas_dd) AS month, t.manager, SUM(d.net_flow) AS net_flow
FROM d JOIN target t ON t.isu_cd = d.isu_cd
WHERE d.bas_dd >= DATE '2026-01-01'
GROUP BY 1, 2"""

V3 = f"""
SELECT DATE_TRUNC('month', m.bas_dd) AS month, b.manager, SUM(m.net_flow) AS net_flow
FROM mart_flow_daily m
JOIN dim_etf e        ON e.isu_cd = m.isu_cd
LEFT JOIN dim_brand b ON b.brand  = e.brand
WHERE e.sub_category IN {PARKING}
  AND m.bas_dd >= DATE '2026-01-01'
GROUP BY 1, 2"""

INDEX = "CREATE INDEX IF NOT EXISTS ix_daily_isu_dd ON fact_etf_daily (isu_cd, bas_dd) INCLUDE (nav, list_shrs)"
MART = """
DROP MATERIALIZED VIEW IF EXISTS mart_flow_daily;
CREATE MATERIALIZED VIEW mart_flow_daily AS
    SELECT bas_dd, isu_cd, net_flow FROM v_etf_flow_daily;
CREATE INDEX ix_mart_isu_dd ON mart_flow_daily (isu_cd, bas_dd) INCLUDE (net_flow);
ANALYZE mart_flow_daily;"""


def run(conn, name, sql):
    times, plan = [], ""
    for _ in range(RUNS + 1):  # 첫 1회는 캐시 워밍업으로 버림
        rows = conn.execute(f"EXPLAIN (ANALYZE, BUFFERS) {sql}").fetchall()
        plan = "\n".join(r[0] for r in rows)
        times.append(float(re.search(r"Execution Time: ([\d.]+) ms", plan).group(1)))
    (OUT / f"{name}.txt").write_text(sql.strip() + "\n\n" + plan, encoding="utf-8")
    result = sorted((str(m), str(mg), round(float(v or 0))) for m, mg, v in conn.execute(sql).fetchall())
    return statistics.median(times[1:]), result, plan


def main():
    with connect(autocommit=True) as conn:
        conn.execute("DROP INDEX IF EXISTS ix_daily_isu_dd")
        conn.execute("DROP MATERIALIZED VIEW IF EXISTS mart_flow_daily")
        conn.execute("VACUUM ANALYZE fact_etf_daily")

        res = {}
        res["V0_원래_뷰조회"] = run(conn, "V0_view", V0)
        res["V1_쿼리재작성"] = run(conn, "V1_rewrite", V1)

        conn.execute(INDEX)
        conn.execute("VACUUM ANALYZE fact_etf_daily")  # 인덱스만 읽기(Index Only Scan)에 필요
        res["V2_재작성+인덱스"] = run(conn, "V2_rewrite_index", V1)

        conn.execute(MART)
        res["V3_마트조회"] = run(conn, "V3_mart", V3)

    base_t, base_r, _ = res["V0_원래_뷰조회"]
    lines = ["| 버전 | 실행시간(ms, 중앙값) | 개선 배수 | 결과 일치 | 주요 실행계획 |", "|---|---|---|---|---|"]
    for name, (t, r, plan) in res.items():
        nodes = [n for n in ["Seq Scan", "Index Only Scan", "Index Scan", "Bitmap Heap Scan", "Sort", "WindowAgg"] if n in plan]
        lines.append(f"| {name} | {t:,.1f} | {base_t / t:,.1f}x | {'O' if r == base_r else 'X'} | {', '.join(nodes)} |")
    table = "\n".join(lines)
    (OUT / "summary.md").write_text(table + "\n", encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
