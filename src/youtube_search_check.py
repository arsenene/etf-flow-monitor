"""유튜브 검색 결과 점검: "파킹통장" 계열 검색에 파킹형 ETF 콘텐츠가 얼마나 나오나 (제안 ② 근거).

YouTube Data API v3 search.list(관련도순, 한국·한국어, 2024.01~2026.11 게시)로 검색어당 상위 100건을 받아
data/raw/youtube/results.json 에 저장하고, 검색어별 상위 50건 중 원화 파킹형 ETF를 제목에서 다룬 영상 수를 센다.
API 결과 목록이며 개인별 유튜브 화면·실제 노출을 재현하지 않는다. 조회수로 형식 우열을 판단하지 않는다.

  python src/youtube_search_check.py --collect   # 수집 (검색 24회, .env 의 YOUTUBE_API_KEY 필요)
  python src/youtube_search_check.py             # 저장된 결과로 집계만
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT  # noqa: E402  (.env 로드)

OUT = ROOT / "data" / "raw" / "youtube" / "results.json"
API = "https://www.googleapis.com/youtube/v3/"
QUERIES = {
    "통장": ["파킹통장", "파킹통장 비교", "파킹통장 추천", "CMA 파킹통장", "CMA 통장 비교"],
    "ETF": ["파킹형 ETF", "머니마켓 ETF", "CD금리 ETF", "KOFR ETF", "파킹 ETF 추천"],
    "연결": ["파킹통장 ETF", "파킹통장 대신 ETF"],
}
COND = dict(part="snippet", type="video", maxResults=50, order="relevance", regionCode="KR",
            relevanceLanguage="ko", publishedAfter="2024-01-01T00:00:00Z", publishedBefore="2026-12-01T00:00:00Z")
ETF_RE = re.compile(r"ETF|이티에프|파킹형|머니마켓|CD금리|KOFR|코퍼|KODEX|코덱스|TIGER|타이거|RISE|ACE|SOL\s|PLUS|1Q|MMF형", re.I)
# 제목 규칙에 걸렸지만 원화 파킹형 ETF가 아닌 영상(직접 확인): 배당 ETF, 달러 ETF 2건, 'MMF형 CMA'
NOT_PARKING = {"EmdwTA8p_tU", "w-K34V2DDGA", "mirRm6TXp4g", "bAmK_TtLsEE"}
# 설명란 점검은 원화 파킹형 ETF를 직접 가리키는 말만 센다(설명란의 광고 링크 "ETF투자", 달러 ETF, "MMF형 CMA"는 제외)
DESC_RE = re.compile(r"파킹형?\s?ETF|머니마켓\s?(ETF|액티브)|CD금리\s?(ETF|액티브)|KOFR|KODEX|코덱스|TIGER\s|RISE\s", re.I)


def get(endpoint, params):
    import requests
    r = requests.get(API + endpoint, params={**params, "key": os.environ["YOUTUBE_API_KEY"]}, timeout=30)
    if r.status_code != 200:  # 요청 URL(키 포함)은 출력하지 않음
        raise RuntimeError(f"{endpoint} HTTP {r.status_code}")
    return r.json()


def collect(pages=2):
    hits, calls = {}, 0
    for grp, qs in QUERIES.items():
        for q in qs:
            token, n = None, 0
            for _ in range(pages):
                d = get("search", {**COND, "q": q, **({"pageToken": token} if token else {})})
                calls += 1
                for it in d.get("items", []):
                    n += 1
                    hits.setdefault(it["id"]["videoId"], {"queries": []})["queries"].append({"group": grp, "q": q, "rank": n})
                token = d.get("nextPageToken")
                if not token:
                    break
                time.sleep(0.3)
    ids = list(hits)
    for i in range(0, len(ids), 50):
        for it in get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}).get("items", []):
            sn, stt = it["snippet"], it.get("statistics", {})
            hits[it["id"]].update(title=sn["title"], desc=sn.get("description", "")[:600], channel=sn["channelTitle"],
                                  published=sn["publishedAt"][:10], duration=it["contentDetails"]["duration"],
                                  views=int(stt.get("viewCount", 0)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    meta = {"collected": str(date.today()), "cond": {k: v for k, v in COND.items() if k != "part"}, "search_calls": calls}
    OUT.write_text(json.dumps({"meta": meta, "videos": hits}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(meta, len(hits), "videos")


def summarize(top=50):
    """검색어별 상위 top건 중 원화 파킹형 ETF를 제목에서 다룬 영상 수."""
    R = json.loads(OUT.read_text(encoding="utf-8"))
    V = R["videos"]
    out = {}
    for grp, qs in QUERIES.items():
        for q in qs:
            ids = [v for v, x in V.items() if any(h["q"] == q and h["rank"] <= top for h in x["queries"])]
            etf = [v for v in ids if v not in NOT_PARKING and ETF_RE.search(V[v].get("title", ""))]
            desc_only = [v for v in ids if v not in NOT_PARKING and not ETF_RE.search(V[v].get("title", ""))
                         and DESC_RE.search(V[v].get("desc", ""))]
            out[q] = {"group": grp, "n": len(ids), "etf": len(etf), "desc_only": len(desc_only)}
    return R["meta"], out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--collect", action="store_true")
    if ap.parse_args().collect:
        collect()
    if not OUT.exists():
        sys.exit(f"수집 결과가 없습니다({OUT.relative_to(ROOT)}). 원본은 공개하지 않으므로 --collect 로 직접 수집하세요.")
    meta, res = summarize()
    print("수집일", meta["collected"], "| 조건", meta["cond"])
    for q, r in res.items():
        print(f"[{r['group']}] {q}: 상위 {r['n']}건 중 원화 파킹형 ETF 제목 {r['etf']}건 (제목엔 없고 설명란에만 파킹형 ETF 언급 {r['desc_only']}건)")
