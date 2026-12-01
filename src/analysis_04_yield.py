"""파킹형 ETF 기대수익률(기초 금리 − 총보수) vs MMF·CMA·예금 금리 비교. 개인 대상 콘텐츠와 법인 보수 논의의 근거.

NAV 기반 실현수익률은 분배금(NAV 하루 1~2% 하락일)이 섞여 있어 분배금 데이터 없이 계산할 수 없으므로 사용하지 않음.
CD금리형·KOFR형은 각각 CD 91일물·KOFR을 추종하도록 설계되어 '기초 금리 − 총보수'를 기대수익률로 본다.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q import query  # noqa: E402

pd.set_option("display.width", 200)
END = "2026-11-30"

r = query(f"""
    SELECT series, AVG(value) AS v FROM fact_rate
    WHERE (series IN ('cd91','kofr','mmf7','cma') AND bas_dd > DATE '{END}' - 91)
       OR (series IN ('dep_lt6m','dep_1y') AND bas_dd >= DATE '{END}' - 120)
    GROUP BY 1""").set_index("series")["v"].astype(float)

fee = query("SELECT isu_nm, total_fee_bp/100.0 AS fee FROM dim_etf WHERE total_fee_bp IS NOT NULL").set_index("isu_nm")["fee"].astype(float)
rows = []
for nm, base in [("KODEX CD금리액티브(합성)", "cd91"), ("TIGER CD금리투자KIS(합성)", "cd91"), ("RISE CD금리액티브(합성)", "cd91"),
                 ("KODEX KOFR금리액티브(합성)", "kofr"), ("TIGER KOFR금리액티브(합성)", "kofr"), ("RISE KOFR금리액티브(합성)", "kofr")]:
    rows.append({"상품": nm, "기초 금리": f"{base.upper()} {r[base]:.2f}%", "총보수": fee[nm],
                 "기대수익률": round(r[base] - fee[nm], 2), "입출금": "매일(장중 매매)"})
for nm, s, liq in [("MMF (7일 수익률)", "mmf7", "매일(환매 익일)"), ("CMA 수시형", "cma", "매일"),
                   ("정기예금 6개월 미만(신규)", "dep_lt6m", "만기까지 묶임"), ("정기예금 1년(신규)", "dep_1y", "만기까지 묶임")]:
    rows.append({"상품": nm, "기초 금리": "", "총보수": None, "기대수익률": round(r[s], 2), "입출금": liq})
t = pd.DataFrame(rows)
print(f"최근 3개월 평균 기준 (예금은 최근 확보 4개월), 세전, 기준일 {END}")
print(t.to_string(index=False))

kofr = t[t["상품"].str.contains("KOFR")].set_index("상품")["기대수익률"]
gap = kofr.max() - kofr["KODEX KOFR금리액티브(합성)"]
print(f"\nKOFR형 내 KODEX와 최저 보수 상품의 기대수익률 차이: {gap:.2f}%p")
for amt in [1e7, 1e9, 1e11]:   # 1천만 원, 10억, 1천억
    print(f"  {amt / 1e8:>8,.1f}억 원 1년 보유 시 차이: {amt * gap / 100:,.0f}원")
t.to_csv(Path(__file__).resolve().parents[1] / "report" / "yield_compare.csv", index=False, encoding="utf-8")
