"""연령대별 검색어 구성 (네이버 데이터랩, 연령대마다 따로 조회한 파일 4개).

파일: data/manual/datalab_age_park_{20s,30s,40s,50s}.xlsx  (일간, 2024-01-01~)
주제어: 파킹통장 · CMA · MMF · 파킹형 ETF · 금리형 ETF 상품(KODEX/TIGER 머니마켓·CD금리 등)

값은 조회(연령대)마다 최댓값을 100으로 맞춘 상대 지수다. 그래서 **같은 연령대 안에서 검색어끼리의 비중**만
비교하고, 연령대끼리 지수 크기("어느 연령대가 더 많이 검색하나")는 비교하지 않는다.
비교 기간: 최근 12개월(2025-12-01 ~ 2026-11-30)과 2024년.

  python src/analysis_06_age_search.py          # 결과 출력
"""
import glob
import sys
import warnings
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)  # 데이터랩 엑셀의 스타일 경고
AGES = {"20s": "20대", "30s": "30대", "40s": "40대", "50s": "50대 이상"}
TERMS = ["파킹통장", "CMA", "MMF", "파킹형 ETF", "금리형 ETF 상품"]


def load_age(path):
    raw = pd.read_excel(path, header=None)
    head = raw.index[raw[0].astype(str).str.strip() == "날짜"][0]  # 조건 행 아래 표 머리글
    out = {}
    for j in range(0, raw.shape[1], 2):  # (날짜, 값) 쌍이 주제어마다 반복
        name = str(raw.iat[head, j + 1]).strip()
        s = raw.iloc[head + 1:, [j, j + 1]].dropna()
        out[name] = pd.Series(s.iloc[:, 1].astype(float).values, index=pd.to_datetime(s.iloc[:, 0]))
    return pd.DataFrame(out)


def load_all():
    frames = {}
    for key, lab in AGES.items():
        f = glob.glob(str(ROOT / "data" / "manual" / f"datalab_age_park_{key}.xlsx*"))[0]
        frames[lab] = load_age(f)[TERMS]
    return frames


def summary(frames, start="2025-12-01", end="2026-11-30"):
    rows = []
    for lab, df in frames.items():
        d = df.loc[start:end].sum()
        y24 = df.loc["2024-01-01":"2024-12-31"].sum()
        rows.append({"연령대": lab, **{t: d[t] / d.sum() * 100 for t in TERMS},
                     "파킹통장÷파킹형ETF": d["파킹통장"] / d["파킹형 ETF"],
                     "CMA÷파킹통장": d["CMA"] / d["파킹통장"],
                     "ETF계열÷파킹통장(%)": (d["파킹형 ETF"] + d["금리형 ETF 상품"]) / d["파킹통장"] * 100,
                     "ETF계열÷파킹통장 2024(%)": (y24["파킹형 ETF"] + y24["금리형 ETF 상품"]) / y24["파킹통장"] * 100})
    return pd.DataFrame(rows).set_index("연령대")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fr = load_all()
    for lab, df in fr.items():
        print(lab, df.index.min().date(), "~", df.index.max().date(), len(df), "일")
    pd.set_option("display.width", 200)
    print("\n최근 12개월 검색어 비중(%, 같은 연령대 안 5개 주제어 합 = 100)")
    print(summary(fr).round(2).to_string())
