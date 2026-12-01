"""금리 변경 이벤트 분석: 기준금리 변경일 전후 운용사별 파킹형 순유입.

포착률 = (이벤트 구간 순유입 중 해당 운용사 몫) / (변경 직전 순자산 점유율)
  1보다 크면 자기 점유율보다 더 많이 가져감, 작으면 덜 가져감.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q import query  # noqa: E402

PRE, POST = 10, 10
MGR = "CASE WHEN b.manager IN ('삼성자산운용','미래에셋자산운용','KB자산운용') THEN b.manager ELSE '기타' END"

daily = query(f"""
    SELECT f.bas_dd, {MGR} AS mgr, SUM(f.net_flow) AS flow, SUM(f.net_asset) AS na
    FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
    WHERE e.sub_category IN ('머니마켓','CD금리','KOFR') AND f.bas_dd >= '2022-01-01'
    GROUP BY 1, 2""")
daily["bas_dd"] = pd.to_datetime(daily["bas_dd"])
flow = daily.pivot(index="bas_dd", columns="mgr", values="flow").fillna(0).astype(float) / 1e8
na = daily.pivot(index="bas_dd", columns="mgr", values="na").fillna(0).astype(float)
days = flow.index

ev = query("""SELECT bas_dd, chg FROM (SELECT bas_dd, value - LAG(value) OVER (ORDER BY bas_dd) AS chg
              FROM fact_rate WHERE series = 'base_rate') t WHERE chg <> 0 AND bas_dd >= '2022-04-01'""")
ev["bas_dd"] = pd.to_datetime(ev["bas_dd"])

rows, paths = [], []
for d, chg in ev.itertuples(index=False):
    i0 = days.searchsorted(d)                      # 변경일(또는 다음 거래일)
    if i0 >= len(days) or i0 < 1:
        continue
    win = flow.iloc[i0:i0 + POST + 1]               # 변경일 ~ +10거래일
    pre_share = na.iloc[i0 - 1] / na.iloc[i0 - 1].sum()
    tot = win.sum().sum()
    r = {"date": d.date(), "chg": float(chg), "days": len(win), "flow_eok": round(tot)}
    for m in ["삼성자산운용", "미래에셋자산운용", "KB자산운용", "기타"]:
        r[f"{m}_pre"] = round(pre_share.get(m, 0) * 100, 1)
        r[f"{m}_win"] = round(win[m].sum() / tot * 100, 1) if tot > 0 else None
    rows.append(r)
    seg = flow.iloc[max(0, i0 - PRE):i0 + POST + 1].sum(axis=1).cumsum()
    seg.index = range(-min(PRE, i0), -min(PRE, i0) + len(seg))
    paths.append((d.date(), float(chg), seg))

res = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print("변경일~+10거래일 파킹형 순유입(억)과 운용사별 몫(%) vs 직전 점유율(%)")
cols = ["date", "chg", "days", "flow_eok"] + [f"{m}_{k}" for m in ["삼성자산운용", "KB자산운용", "미래에셋자산운용"] for k in ("pre", "win")]
print(res[cols].to_string(index=False))

hikes = res[(res["chg"] > 0) & (res["flow_eok"] > 0)]
print("\n인상기(유입 구간) 합산 포착률:")
for m in ["삼성자산운용", "미래에셋자산운용", "KB자산운용", "기타"]:
    w = (hikes[f"{m}_win"] * hikes["flow_eok"]).sum() / hikes["flow_eok"].sum()
    p = (hikes[f"{m}_pre"] * hikes["flow_eok"]).sum() / hikes["flow_eok"].sum()
    print(f"  {m}: 직전 점유율 {p:.1f}% → 구간 순유입 몫 {w:.1f}%  (포착률 {w / p:.2f})")

res.to_csv(Path(__file__).resolve().parents[1] / "report" / "events.csv", index=False, encoding="utf-8")

# ── 국면 단위 분석 (단기 이벤트 구간은 구간 길이에 따라 결과가 크게 흔들려 국면 단위로 판단) ──
REGIMES = [("2022 인상기", "2022-04-14", "2023-01-31"), ("고금리 유지", "2023-02-01", "2024-10-10"),
           ("인하기", "2024-10-11", "2025-06-30"), ("저금리 유지", "2025-07-01", "2026-07-15"),
           ("2026 재인상기", "2026-07-16", "2026-11-30")]
out = []
for name, s, e in REGIMES:
    w = flow.loc[s:e]
    i0 = days.searchsorted(pd.Timestamp(s))
    pre = na.iloc[max(i0 - 1, 0)] / na.iloc[max(i0 - 1, 0)].sum() * 100
    tot = w.sum().sum()
    r = {"국면": name, "기간": f"{s[:7]}~{e[:7]}", "순유입(조)": round(tot / 1e4, 1)}
    for m, lab in [("삼성자산운용", "삼성"), ("미래에셋자산운용", "미래"), ("KB자산운용", "KB"), ("기타", "기타")]:
        r[f"{lab} 점유율→유입몫"] = f"{pre.get(m, 0):.0f}% → {w[m].sum() / tot * 100:.0f}%" if tot > 0 else f"{pre.get(m, 0):.0f}% → (순유출)"
    out.append(r)
print("\n국면별: 시작 직전 순자산 점유율 → 국면 중 순유입 몫")
print(pd.DataFrame(out).to_string(index=False))
