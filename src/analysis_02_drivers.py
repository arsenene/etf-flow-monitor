"""파킹형 월간 순유입의 동인: 금리 수준·변화, 예금 대비 스프레드, 주식시장 수익률 (상관·시차)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q import query  # noqa: E402

PARKING = "('머니마켓','CD금리','KOFR')"

flow = query(f"""SELECT month, SUM(net_flow)/1e12 AS flow_jo, SUM(net_asset)/1e12 AS na_jo
                 FROM v_monthly WHERE sub_category IN {PARKING} GROUP BY 1""").set_index("month").astype(float)
rate = query("SELECT month, series, value FROM v_rate_monthly").pivot(index="month", columns="series", values="value").astype(float)
k200 = query("""SELECT DATE_TRUNC('month', bas_dd)::date AS month,
                       (ARRAY_AGG(close_prc ORDER BY bas_dd DESC))[1] AS close
                FROM fact_etf_daily WHERE isu_cd = '069500' GROUP BY 1 ORDER BY 1""").set_index("month").astype(float)

df = flow.join(rate).join(k200)
df["flow_pct"] = df["flow_jo"] / df["na_jo"].shift(1) * 100           # 전월 순자산 대비 유입률
df["d_base"] = df["base_rate"].diff()                                   # 기준금리 변화
df["sp_cd_dep"] = df["cd91"] - df["dep_lt6m"]                           # CD - 정기예금(6개월 미만)
df["sp_mmf_cma"] = df["mmf7"] - df["cma"]                               # MMF - CMA
df["k200_ret"] = df["close"].pct_change() * 100                         # 주식시장(코스피200) 월 수익률
df = df[df.index >= pd.Timestamp("2023-01-01").date()]                  # 시장 규모가 의미 있어진 이후

drivers = ["base_rate", "d_base", "sp_cd_dep", "sp_mmf_cma", "k200_ret"]
rows = []
for d in drivers:
    rows.append({"driver": d, **{f"lag{l}": round(df["flow_pct"].corr(df[d].shift(l)), 2) for l in range(4)}})
print("월간 유입률(전월 순자산 대비)과 동인의 상관계수, lagN = N개월 전 동인 (2023-01~)")
print(pd.DataFrame(rows).to_string(index=False))
print()
print(df[["flow_jo", "flow_pct", "base_rate", "sp_cd_dep", "k200_ret"]].round(2).tail(14).to_string())
