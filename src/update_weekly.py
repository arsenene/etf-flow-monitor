"""주간 갱신: 수집 → 적재 → 분류 → 마트 갱신 → 앱 데이터 내보내기를 한 번에 실행한다.

  python src/update_weekly.py                  # DB 마지막 날짜 다음 날 ~ 오늘
  python src/update_weekly.py --end 20261204   # 기준일 지정
  python src/update_weekly.py --dry-run        # 실행할 단계만 출력

데이터 종류(시세·파킹형 투자자·해외주식 투자자)마다 DB의 마지막 날짜를 따로 보고 그다음 날부터 받는다.
중간 단계가 실패해도 다음 실행 때 빠진 구간부터 다시 받으므로 누락이 생기지 않는다.

보고서 숫자는 2026-11-30 기준으로 고정되어 있으므로, 갱신 후 verify_report_numbers.py 의
일부 항목(행 수 등)이 달라지는 것은 정상이다. 앱(app/data)은 새 기준일로 바뀐다.
"""
import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT, connect  # noqa: E402

PY = sys.executable


SOURCES = {"시세": "fact_etf_daily", "파킹형 투자자": "fact_etf_investor", "해외주식 투자자": "fact_etf_investor_appx"}


def last_loaded(table):
    with connect() as conn:
        return conn.execute(f"SELECT MAX(bas_dd) FROM {table}").fetchone()[0]


def next_day(table):
    return (last_loaded(table) + dt.timedelta(days=1)).strftime("%Y%m%d")


def run_sql_file(path):
    with connect() as conn:
        conn.execute(Path(path).read_text(encoding="utf-8"))
        conn.commit()


def refresh_mart():
    with connect() as conn:
        exists = conn.execute("SELECT 1 FROM pg_matviews WHERE matviewname = 'mart_flow_daily'").fetchone()
        if exists:
            conn.execute("REFRESH MATERIALIZED VIEW mart_flow_daily")
            conn.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=dt.date.today().strftime("%Y%m%d"), metavar="YYYYMMDD")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    end = a.end
    since = {k: next_day(t) for k, t in SOURCES.items()}
    for k in SOURCES:
        print(f"{k}: {since[k]} ~ {end}" + ("  (새로 받을 날짜 없음)" if since[k] > end else ""))

    steps = []
    if since["시세"] <= end:
        steps += [
            ("ETF 일별 시세 수집 (KRX OPEN API)", [PY, "src/krx_collect.py", "--start", since["시세"], "--end", end]),
            ("ETF 일별 시세 적재", [PY, "src/load_krx.py"]),
            ("ETF 유형 분류 (신규 상장 반영)", lambda: run_sql_file(ROOT / "sql" / "20_classify.sql")),
            ("금리 수집·적재 (한국은행 ECOS)", [PY, "src/ecos_collect.py", "--end", end]),
        ]
    if since["파킹형 투자자"] <= end:
        steps += [
            ("파킹형 투자자별 순매수 증분 수집", [PY, "src/krx_investor_collect.py", "--all-parking", "--since", since["파킹형 투자자"], "--end", end]),
            ("파킹형 투자자별 순매수 적재", [PY, "src/load_investor.py"]),
        ]
    if since["해외주식 투자자"] <= end:
        steps += [("해외주식(부록) 투자자별 순매수 증분 수집·적재",
                   [PY, "src/appx_investor_collect.py", "--since", since["해외주식 투자자"], "--end", end])]
    if not steps:
        print("새로 받을 날짜가 없습니다. 앱 데이터만 다시 내보냅니다.")
    steps += [
        ("순유입 마트 갱신", refresh_mart),
        ("앱 데이터 내보내기", [PY, "src/export_app_data.py"]),
    ]

    for i, (name, cmd) in enumerate(steps, 1):
        label = " ".join(Path(c).name if c == PY else c for c in cmd) if isinstance(cmd, list) else "(함수)"
        print(f"[{i}/{len(steps)}] {name}  ← {label}", flush=True)
        if a.dry_run:
            continue
        t0 = time.time()
        if callable(cmd):
            cmd()
        else:
            r = subprocess.run(cmd, cwd=ROOT)
            if r.returncode != 0:
                sys.exit(f"  실패(종료 코드 {r.returncode}): {name}. 이후 단계를 멈춥니다.")
        print(f"  완료 {time.time() - t0:.1f}초", flush=True)
    if not a.dry_run:
        print("갱신 끝. 앱은 새 기준일 데이터로 바뀝니다. 공개 저장소 반영 시 app/data 를 커밋하세요.")


if __name__ == "__main__":
    main()
