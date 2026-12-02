"""부록(해외주식) 투자자별 순매수 수집 → data/raw/krx_csv_appx/{코드}.csv → fact_etf_investor_appx

본 분석(파킹형) 테이블 fact_etf_investor 와 섞이지 않도록 별도 폴더·테이블에 저장한다.
대상: 기준일 순자산 0.1조 이상 해외주식 ETF. 4구분(기관·기타법인·개인·외국인), pykrx 자동 수집.

  python src/appx_investor_collect.py            # 수집 + 적재 (이미 받은 종목은 건너뜀)
  python src/appx_investor_collect.py --load     # 적재만
"""
import argparse
import datetime as dt
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT, connect  # noqa: E402  (.env 로드가 pykrx import 보다 먼저)
from pykrx import stock  # noqa: E402

OUT = ROOT / "data" / "raw" / "krx_csv_appx"
END = "20261130"
CHUNK_DAYS = 365 * 2 - 5   # KRX 조회 최대 2년
COMMON = ["기관", "기타법인", "개인", "외국인"]


def targets():
    with connect() as conn:
        rows = conn.execute("""
            SELECT e.isu_cd, e.first_seen FROM fact_etf_daily d JOIN dim_etf e USING (isu_cd)
            WHERE d.bas_dd = '2026-11-30' AND e.category = '해외주식' AND d.net_asset >= 1e11
            ORDER BY d.net_asset DESC""").fetchall()
    return [(r[0], r[1].strftime("%Y%m%d")) for r in rows]


def fetch(isu_cd, start, end=END):
    parts = []
    s = dt.datetime.strptime(start, "%Y%m%d").date()
    e = dt.datetime.strptime(end, "%Y%m%d").date()
    while s <= e:
        t = min(s + dt.timedelta(days=CHUNK_DAYS), e)
        parts.append(stock.get_etf_trading_volume_and_value(s.strftime("%Y%m%d"), t.strftime("%Y%m%d"), isu_cd, "거래대금", "순매수"))
        time.sleep(1)
        s = t + dt.timedelta(days=1)
    df = pd.concat(parts)
    df = df[~df.index.duplicated()][COMMON]
    df.index = pd.to_datetime(df.index).date
    df.index.name = "bas_dd"
    return df


def load():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS fact_etf_investor_appx (
                         bas_dd DATE, isu_cd TEXT, investor TEXT, net_val NUMERIC,
                         PRIMARY KEY (bas_dd, isu_cd, investor))""")
        n = 0
        for p in sorted(OUT.glob("*.csv")):
            df = pd.read_csv(p, parse_dates=["bas_dd"]).melt(id_vars="bas_dd", var_name="investor", value_name="net_val")
            df["isu_cd"] = p.stem.split("_")[0]  # {코드}.csv 또는 증분 {코드}_inc.csv
            cur.executemany("""INSERT INTO fact_etf_investor_appx (bas_dd, isu_cd, investor, net_val) VALUES (%s, %s, %s, %s)
                               ON CONFLICT (bas_dd, isu_cd, investor) DO UPDATE SET net_val = EXCLUDED.net_val""",
                            [(r.bas_dd.date(), r.isu_cd, r.investor, float(r.net_val)) for r in df.itertuples()])
            n += len(df)
        conn.commit()
    print(f"적재 {n:,}행 (파일 {len(list(OUT.glob('*.csv')))}개)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--since", metavar="YYYYMMDD", help="증분 수집: 이 날짜부터 --end 까지만 받아 {코드}_inc.csv 로 저장")
    ap.add_argument("--end", default=END, metavar="YYYYMMDD")
    a = ap.parse_args()
    if a.since:  # 주간 갱신(update_weekly.py)용 증분 수집
        OUT.mkdir(parents=True, exist_ok=True)
        for cd, _ in targets():
            try:
                fetch(cd, a.since, a.end).to_csv(OUT / f"{cd}_inc.csv", encoding="utf-8")
                print(f"{cd} 증분 {a.since}~{a.end}", flush=True)
            except Exception as ex:
                print(f"{cd} 증분 실패: {ex}", flush=True)
    elif not a.load:
        OUT.mkdir(parents=True, exist_ok=True)
        tg = targets()
        print(f"대상 {len(tg)}종목", flush=True)
        for i, (cd, start) in enumerate(tg, 1):
            path = OUT / f"{cd}.csv"
            if path.exists():
                continue
            try:
                df = fetch(cd, start)
                df.to_csv(path, encoding="utf-8")
                print(f"[{i}/{len(tg)}] {cd} {len(df)}일", flush=True)
            except Exception as ex:  # 한 종목 실패가 전체를 멈추지 않게
                print(f"[{i}/{len(tg)}] {cd} 실패: {ex}", flush=True)
    load()


if __name__ == "__main__":
    main()
