"""네이버 데이터랩 검색어트렌드 엑셀 → 긴 형식 DataFrame / DB 테이블 fact_search.

파일: data/raw/datalab/{brand,brand_all,category}_{weekly,daily}.xlsx(.xlsx)
값은 조회(파일)마다 기간 내 최댓값을 100으로 맞춘 상대 지수라, 같은 파일 안에서만 서로 비교 가능.
"""
import glob
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT, connect  # noqa: E402

DIR = ROOT / "data" / "raw" / "datalab"


def read(path):
    raw = pd.read_excel(path, header=None)
    hdr = raw.index[raw[0] == "날짜"][0]
    out = []
    for c in range(0, raw.shape[1], 2):  # (날짜, 값) 쌍
        name = raw.iat[hdr, c + 1]
        s = raw.iloc[hdr + 1:, [c, c + 1]].dropna()
        s.columns = ["dt", "value"]
        s["term"] = name
        out.append(s)
    df = pd.concat(out)
    df["dt"] = pd.to_datetime(df["dt"])
    df["value"] = df["value"].astype(float)
    df["query"] = re.match(r"(.+?)_(weekly|daily)", Path(path).name).group(1)
    df["freq"] = "W" if "weekly" in Path(path).name else "D"
    return df


def load_all():
    return pd.concat(read(p) for p in sorted(glob.glob(str(DIR / "*.xlsx"))))


if __name__ == "__main__":
    df = load_all()
    df = df[df["dt"] <= "2026-11-30"]
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS fact_search (
                          query TEXT, freq CHAR(1), term TEXT, dt DATE, value NUMERIC,
                          PRIMARY KEY (query, freq, term, dt))""")
        conn.execute("TRUNCATE fact_search")
        with conn.cursor().copy("COPY fact_search (query, freq, term, dt, value) FROM STDIN") as cp:
            for r in df[["query", "freq", "term", "dt", "value"]].itertuples(index=False):
                cp.write_row((r.query, r.freq, r.term, r.dt.date(), r.value))
        conn.commit()
    s = df.groupby(["query", "freq", "term"]).agg(rows=("value", "size"), nonzero=("value", lambda v: (v > 0).mean() * 100),
                                                    mean=("value", "mean"), last=("value", "last"))
    pd.set_option("display.width", 200)
    print(s.round(1).to_string())
