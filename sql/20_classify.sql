-- ETF 유형 분류 (종목명 + 기초지수 규칙 기반). 위에서부터 먼저 걸리는 규칙이 우선.
-- 데이터 적재 후 실행: psql -f sql/20_classify.sql  (setup_db.py 도 순서대로 적용)
UPDATE dim_etf e SET (category, sub_category) = (
    SELECT c.category, c.sub_category FROM (
        SELECT
            CASE
                WHEN n ~ '레버리지|인버스|2X|합성 2X' THEN '레버리지·인버스'
                WHEN n ~ '커버드콜|콜매도|BuyWrite|위클리고정|데일리고정|프리미엄'
                  OR i ~ '커버드콜|Covered Call|BuyWrite|Premium' THEN '커버드콜'
                WHEN n ~ 'SOFR|미국달러단기|미국머니마켓|미국초단기|엔화초단기|달러단기' THEN '외화단기자금'
                WHEN n ~ '머니마켓|MMF|단기자금|CD금리|CD1년|KOFR|콜금리|초단기|단기채|단기통안|통안채|단기금융채|단기특수은행채|단기국공채|단기변동금리|국공채머니마켓|전단채'
                  THEN '단기자금'
                WHEN n ~ '채권혼합|혼합|TDF|TRF|자산배분|밸런스' THEN '혼합·자산배분'
                WHEN n ~ '채|국고|크레딧|회사채|금리|TIPS|국채|물가채|MBS|WGBI' THEN '채권'
                WHEN n ~ '골드|금현물|국제금|금선물|은선물|원유|WTI|구리|원자재|농산물|천연가스|금은|팔라듐'
                  THEN '원자재'
                WHEN n ~ '리츠|REITs|부동산|인프라' THEN '리츠·인프라'
                -- 'MSCI'·'다우존스'·'S&P' 같은 해외 지수 회사 이름이 붙어도 한국 주식 지수면 국내주식
                WHEN n ~* 'MSCI Korea|코리아|S&P코리아' THEN '국내주식'
                WHEN n ~ '미국|나스닥|S&P|중국|차이나|항셍|일본|인도|베트남|유럽|글로벌|선진|신흥|대만|독일|MSCI|필라델피아|다우존스|테슬라|엔비디아|애플|마이크로소프트|아마존|구글|알파벳|팔란티어|월드|선진국|라틴|브라질|멕시코|인도네시아|호주|캐나다|영국|프랑스|사우디'
                  THEN '해외주식'
                ELSE '국내주식'
            END AS category,
            CASE
                WHEN n ~ 'SOFR|미국달러단기|미국머니마켓|미국초단기|엔화초단기|달러단기' THEN NULL
                WHEN n ~ '머니마켓|MMF|단기자금' THEN '머니마켓'
                WHEN n ~ 'CD금리|CD1년' THEN 'CD금리'
                WHEN n ~ 'KOFR|콜금리' THEN 'KOFR'
                WHEN n ~ '초단기|단기채|단기통안|통안채|단기금융채|단기특수은행채|단기국공채|단기변동금리|전단채' THEN '단기채'
            END AS sub_category
        FROM (SELECT e.isu_nm AS n, COALESCE(e.underlying_idx, '') AS i) x
    ) c
);

-- 단기자금이 아닌 종목의 세부유형은 비운다
UPDATE dim_etf SET sub_category = NULL WHERE category <> '단기자금';
