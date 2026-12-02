# 금리 인상기 파킹형 ETF 자금 흐름 분석

머니마켓·CD금리·KOFR형 ETF의 자금 흐름을 공개 데이터로 분석하고, KODEX의 점유율 확대 방안을 제안한 프로젝트입니다.

- **인터랙티브 화면**: [etf-flow-monitor.streamlit.app](https://etf-flow-monitor.streamlit.app)
  - 요약 · 점유율 모니터링 · 자금 흐름과 금리 · 누가 넣나 · 데이터와 방법(입사 후 측정 설계 포함) · 부록: 시장 전체(유형별 규모·삼성 점유율, 해외주식 테마·투자자 분석)
- **숫자 검증**: 보고서·앱·README의 숫자를 DB에서 다시 계산해 대조하는 스크립트 (`src/verify_report_numbers.py`). 작업 폴더 기준 151건 일치. 이 저장소에는 보고서가 없어 앱·README 항목만 대조하며, 불일치가 있으면 실패로 끝남
- **주간 갱신**: `python src/update_weekly.py` 한 줄로 수집 → 적재 → 분류 → 마트 갱신 → 앱 데이터까지 갱신. 데이터 종류별 마지막 날짜부터 이어 받아 중간 실패에도 누락 없음 (현재 데이터 기준일 2026-11-30)

## 핵심 질문

> 금리가 다시 오르며 파킹형 ETF로 돈이 돌아오는 지금, KODEX는 그 돈을 충분히 가져가고 있고, 점유율이 떨어질 때 어디부터 점검해야 하는가?

## 주요 발견

1. **이번 저금리 유지기 1년 동안 KODEX 점유율이 5%p 떨어졌고, 아직 되찾지 못했다.** 파킹형 순자산 47.6조 중 삼성 52%. 2025.07~2026.07에 삼성 순자산 점유율 56.5% → 51.5%(−5.0%p), KB 9.6% → 13.1%. 2026 재인상기(순유입 6.9조)에는 10월 54.2%까지 올랐다가 11월 52.2%로 되돌아옴. 이전 고금리 유지기에는 37.6% → 52.0%로 올랐으므로 금리가 멈추면 늘 잃는다는 뜻은 아님
2. **점유율을 움직이는 것은 개인 매수가 아니라 덩어리로 오가는 큰 자금이다.** 순유입의 87%는 개인 장내 매수로 설명되지 않는 돈(주로 기관·법인 설정으로 추정, 실제 주체는 공개 데이터로 알 수 없음). KODEX는 개인 순매수의 64%를 가져가지만 나머지 돈에서는 52%. 머니마켓형에서 개인이 KODEX를 순매수했는데도 점유율이 떨어진 달이 27개월 중 6번
3. **개인은 "파킹형 ETF"보다 "파킹통장"으로 찾는다.** "파킹통장" 검색이 "파킹형 ETF"의 약 59배이고, "파킹통장" 검색 자체는 줄었지만 두 검색어의 격차는 2024년 이후 줄지 않음. 3사 파킹형 상품명 검색의 92%가 KODEX. 연령대별로는 20대 220배 → 50대 이상 23배로 젊을수록 "ETF"라는 말로 찾지 않고, CMA가 모든 연령대에서 파킹통장만큼 검색됨
4. 기간별 순유입 몫(예: 재인상기 KODEX 55%)은 덩어리로 들어오는 설정 몇 건에 좌우되어, 판단은 순자산 점유율 변화로 했음

**제안**
- ① **경쟁사 점유율 상승 알림**: KB 점유율이 4주 +0.5%p를 처음 넘으면 경보 → 하락이 어느 유형에서 났는지, 그 유형 KODEX 상품의 큰 설정·환매일, 같은 때 경쟁사의 큰 설정을 표시해 영업팀이 확인할 곳을 좁힘. 2026년 11월 실제 사례: 머니마켓형에서 KODEX 하루 환매 5,201억(11/26), TIGER 하루 설정 5,635억(11/19), 같은 달 개인은 KODEX를 순매수
- ② **"파킹통장" 검색자 대상 콘텐츠 비교 실험**: 유튜브 "파킹통장" 검색 상위 50건 중 파킹형 ETF 영상 0건, 네이버 검색광고도 은행·증권금융·보험 상품뿐(2026-12-03 확인). "파킹통장 비교"·"파킹통장 대신"·"CMA" 검색광고로 들어온 방문자를 무작위로 나눠 설명형("파킹통장과 파킹형 ETF, 무엇이 다를까?")과 상품형 본문을 4주 비교. 광고·본문 모두 "예금이 아닌 투자상품"임을 먼저 밝힘. 1차 지표: 판매사 이동 버튼을 누른 고유 방문자 ÷ 배정된 고유 방문자, 연령대별로 나눠 봄

## 데이터

| 데이터 | 출처 | 규모 |
|---|---|---|
| ETF 일별 시세·NAV·상장좌수·순자산 (전 종목, 2020.01~2026.11) | KRX OPEN API | 126만 행 |
| 투자자별 순매수 (파킹형 상장 28종목) | KRX 정보데이터시스템 | 11.8만 행 |
| 기준금리·CD·KOFR·MMF·CMA·예금금리 | 한국은행 ECOS | 1.3만 행 |
| 검색어트렌드 (브랜드·상품군·연령대별, 2023.01~2026.11) | 네이버 데이터랩 | 5종 + 연령대별 4종 |

KRX 원본 데이터는 저장소에 포함하지 않았습니다. `app/data/`에는 분석 결과 집계값만 들어 있습니다.

## 방법

- **순유입 = 상장좌수 변화 × NAV** (가격 효과 분리, 상장일 좌수 제외)
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류 (`sql/20_classify.sql`)
- KRX API의 휴장일 행(107일, 82,768행) 제거, 거래일 수 교차검증
- SQL 최적화: 126만 행 쿼리를 재작성·복합 인덱스·사전 계산 마트로 6,076ms → 84ms(재작성) → 22ms(인덱스) → 6.6ms(마트 조회, 갱신 시간 제외), 결과값 일치 검증 (`src/sql_optimization.py`, `report/sql_opt/`)

## 구조

```
app/                Streamlit 앱 (app.py, 집계 데이터)
src/                수집·적재·분석 스크립트 (Python)
sql/                스키마, 분류 규칙, 집계 뷰 (PostgreSQL)
report/             분석 차트, SQL 실행계획
```

## 재현

**앱만 띄우기** (DB 없이, 동봉된 집계 CSV 사용)

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

**전체 DB 재구축** (PostgreSQL 필요, KRX·ECOS API 키)

```bash
pip install -r requirements.txt
cp .env.example .env            # KRX·ECOS API 키, DB 접속 정보 입력
python setup_db.py
python src/krx_collect.py --start 20200102 --end 20261130 && python src/load_krx.py
python src/ecos_collect.py
psql -d kodex -f sql/20_classify.sql && psql -d kodex -f sql/30_views_monthly.sql
python src/krx_investor_collect.py --all-parking && python src/load_investor.py   # 투자자별 순매수 (pykrx)
python src/load_datalab.py      # 네이버 데이터랩 엑셀(직접 내려받아 data/raw/datalab/에 저장) → fact_search
python src/load_fee.py          # 총보수 (data/manual/etf_fee.csv)
python src/youtube_search_check.py --collect   # 유튜브 검색 결과 (YouTube Data API 키, 검색 24회)
python src/appx_investor_collect.py   # (부록) 해외주식 투자자 데이터
python src/analysis_01.py && python src/sql_optimization.py
python src/export_app_data.py   # 앱용 집계 데이터
python src/verify_report_numbers.py   # 숫자 대조 (불일치 시 종료 코드 1)
python src/update_weekly.py     # 이후 주간 갱신 (증분 수집)
```

투자자별 상세(15구분) 데이터는 KRX 정보데이터시스템 [13107]에서 CSV로 직접 내려받아 `data/raw/krx_csv/`에 두면 `load_investor.py`가 우선 적용합니다.

## 한계

투자자별 데이터는 장내 매매 기준이라 설정·환매의 실제 주체(어느 법인인지)는 알 수 없습니다. "개인 외 87%"는 법인 고객 점유율이 아닙니다. 검색지수는 조회 안의 상대값이라 검색자 수·인지도를 직접 재지 않습니다. 엄격 기준 검증은 기관 세부 데이터가 있는 5종목(순유입의 62%) 기준입니다. 기간별 순유입 몫은 대형 설정에 민감해 순자산 점유율로 판단했습니다. 상관분석은 약 46개월 표본으로 인과가 아닌 경향입니다. 유튜브 검색 결과는 API 목록(한국·한국어·관련도순)이라 개인별 화면·실제 노출과 다를 수 있습니다.
