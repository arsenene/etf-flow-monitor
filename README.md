# 금리 인상기 파킹형 ETF 자금 흐름 분석

머니마켓·CD금리·KOFR형 ETF의 자금 흐름을 공개 데이터로 분석하고, KODEX의 점유율 확대 방안을 제안한 프로젝트입니다.

- **인터랙티브 화면**: [etf-flow-monitor.streamlit.app](https://etf-flow-monitor.streamlit.app)
  - 요약 · 점유율 모니터링 · 자금 흐름과 금리 · 누가 넣나 · 데이터와 방법(입사 후 측정 설계 포함) · 부록: 시장 전체(유형별 규모·삼성 점유율, 해외주식 테마·투자자 분석, 커버드콜·퇴직연금 채권혼합·금 현물 포인트)

## 핵심 질문

> 금리가 다시 오르며 파킹형 ETF로 자금이 돌아오는 지금, KODEX는 그 수요를 충분히 가져가고 있는가?

## 주요 발견

1. 파킹형 순자산 47.6조 중 삼성 52%. 2026 재인상기 순유입 6.9조의 55%를 KODEX가 확보했지만, 금리 정체기(2025.07~2026.07)에는 KODEX 순유출·KB가 순유입의 70%를 가져가며 점유율 10% → 13%
2. 순유입의 87%는 개인이 아닌 기관·법인 자금(주로 장외 설정). KODEX는 개인 자금의 64%를 가져가지만 기관·법인 자금에서는 52%. 기관·법인의 장내 매수분까지 빼는 엄격 기준으로도 84%, KODEX 52%로 결론 동일
3. KB는 기관·법인 자금 중심으로 성장. 최저 수준 보수로 출시한 유형에서 성장했지만 보수만으로는 설명되지 않음
4. 고객 관심(네이버 검색): 3사 파킹형 상품명 검색의 92%가 KODEX로 개인 매수 몫과 일치. "파킹통장" 검색은 "파킹형 ETF"의 약 59배로, 2024년 이후 격차가 줄지 않음

## 데이터

| 데이터 | 출처 | 규모 |
|---|---|---|
| ETF 일별 시세·NAV·상장좌수·순자산 (전 종목, 2020.01~2026.11) | KRX OPEN API | 126만 행 |
| 투자자별 순매수 (파킹형 상장 28종목) | KRX 정보데이터시스템 | 11.8만 행 |
| 기준금리·CD·KOFR·MMF·CMA·예금금리 | 한국은행 ECOS | 1.3만 행 |
| 검색어트렌드 (브랜드·상품군, 2023.01~2026.11) | 네이버 데이터랩 | 주간·일간 5종 |

KRX 원본 데이터는 저장소에 포함하지 않았습니다. `app/data/`에는 분석 결과 집계값만 들어 있습니다.

## 방법

- **순유입 = 상장좌수 변화 × NAV** (가격 효과 분리, 상장일 좌수 제외)
- 전체 ETF를 종목명·기초지수 규칙으로 10개 유형으로 분류 (`sql/20_classify.sql`)
- KRX API의 휴장일 행(107일, 82,768행) 제거, 거래일 수 교차검증
- SQL 최적화: 126만 행 쿼리를 재작성·복합 인덱스·사전 계산 마트로 6,076ms → 6.6ms, 결과값 일치 검증 (`src/sql_optimization.py`, `report/sql_opt/`)

## 구조

```
app/                Streamlit 앱 (app.py, 집계 데이터)
src/                수집·적재·분석 스크립트 (Python)
sql/                스키마, 분류 규칙, 집계 뷰 (PostgreSQL)
report/             분석 차트, SQL 실행계획
```

## 재현

```bash
pip install -r requirements.txt
cp .env.example .env            # KRX·ECOS API 키 입력
python setup_db.py
python src/krx_collect.py --start 20200102 --end 20261130 && python src/load_krx.py
python src/ecos_collect.py
psql -d kodex -f sql/20_classify.sql && psql -d kodex -f sql/30_views_monthly.sql
python src/analysis_01.py && python src/sql_optimization.py
python src/appx_investor_collect.py   # (부록) 해외주식 투자자 데이터
python src/export_app_data.py   # 앱용 집계 데이터
streamlit run app/app.py
```

## 한계

투자자별 데이터는 장내 매매 기준이라 개인 외 자금의 세부 주체(장외 설정 여부 등)는 추정입니다. 엄격 기준 검증은 기관 세부 데이터가 있는 5종목(순유입의 62%) 기준입니다. 상관분석은 약 46개월 표본으로 인과가 아닌 경향입니다.
