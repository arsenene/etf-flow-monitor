| 버전 | 실행시간(ms, 중앙값) | 개선 배수 | 결과 일치 | 주요 실행계획 |
|---|---|---|---|---|
| V0_원래_뷰조회 | 6,075.8 | 1.0x | O | Seq Scan, Sort, WindowAgg |
| V1_쿼리재작성 | 84.0 | 72.3x | O | Seq Scan, Index Scan, Bitmap Heap Scan, Sort, WindowAgg |
| V2_재작성+인덱스 | 22.3 | 272.7x | O | Seq Scan, Index Only Scan, Sort, WindowAgg |
| V3_마트조회 | 6.6 | 917.7x | O | Seq Scan, Index Only Scan |
