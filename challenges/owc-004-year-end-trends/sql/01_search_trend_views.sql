-- DBeaver에서 노트북과 같은 postgres DB에 연결한 뒤 스크립트 전체 실행.
-- 수집 순서와 무관하게 기본 요청의 endpoint와 JSONB 본문 전체로 유형을 구분한다.
-- 수집 노트북 2절의 기본 조회 조건이 바뀌면 아래 기준도 함께 갱신한다.
-- OWC-003은 최종보고서의 수집 18번으로 고정한다.
BEGIN;

CREATE OR REPLACE VIEW owc_004.v_trend_runs AS
WITH anchors(keyword_type, request_body) AS (
    VALUES
    ('일반', '{
        "startDate":"2021-01-04","endDate":"2026-01-25","timeUnit":"week",
        "keywordGroups":[
            {"groupName":"선물","keywords":["선물 추천","선물 세트"]},
            {"groupName":"홈파티","keywords":["홈파티 음식","홈파티 용품"]},
            {"groupName":"집밥/장보기","keywords":["집밥 메뉴","장보기","밀키트"]},
            {"groupName":"놀이","keywords":["보드게임","파티게임","실내 놀거리"]},
            {"groupName":"새해 준비","keywords":["다이어리","달력","플래너"]}
        ]
    }'::jsonb),
    ('연말', '{
        "startDate":"2021-01-04","endDate":"2026-01-25","timeUnit":"week",
        "keywordGroups":[
            {"groupName":"선물","keywords":["크리스마스 선물","연말 선물"]},
            {"groupName":"홈파티","keywords":["크리스마스 홈파티","연말 홈파티"]},
            {"groupName":"집밥/장보기","keywords":["연말 음식","크리스마스 장보기"]},
            {"groupName":"놀이","keywords":["크리스마스 게임","송년회 게임"]},
            {"groupName":"새해 준비","keywords":["새해 계획","새해 다이어리"]}
        ]
    }'::jsonb)
)
SELECT 'OWC-004'::text AS project, a.keyword_type, r.run_id, r.collected_at,
       r.request_body, r.response_body,
       row_number() OVER (PARTITION BY a.keyword_type ORDER BY r.run_id DESC) = 1 AS is_current
FROM anchors a
JOIN owc_004.search_trend_runs r
  ON r.endpoint = 'https://naverapihub.apigw.ntruss.com/search-trend/v1/search'
 AND r.request_body = a.request_body
UNION ALL
SELECT 'OWC-003', '보드게임', run_id, collected_at, request_body, response_body, true
FROM owc_003.search_trend_runs
WHERE run_id = 18;

-- 한 행은 프로젝트 × 검색어 유형 × 검색어 그룹 × 월요일이다.
-- 프로젝트와 run_id가 같은 지수끼리만 원래 척도를 공유한다.
CREATE OR REPLACE VIEW owc_004.v_trend_weekly AS
WITH groups AS (
    SELECT r.project, r.keyword_type, r.run_id, r.collected_at,
           g.item->>'title' AS keyword_group, g.item->'keywords' AS keywords,
           g.item->'data' AS points,
           CASE WHEN r.project = 'OWC-003' THEN DATE '2025-12-29'
                ELSE DATE '2026-01-19' END AS last_monday
    FROM owc_004.v_trend_runs r
    CROSS JOIN LATERAL jsonb_array_elements(r.response_body->'results') AS g(item)
    WHERE r.is_current
), calendar AS (
    SELECT DATE '2021-01-04' + 7 * i AS week_start
    FROM generate_series(0, (DATE '2026-01-19' - DATE '2021-01-04') / 7) AS days(i)
)
SELECT g.project, g.run_id, g.collected_at, g.keyword_type, g.keyword_group, g.keywords,
       c.week_start, c.week_start + 6 AS week_end,
       extract(year FROM c.week_start - INTERVAL '1 month')::int AS season_year,
       extract(month FROM c.week_start)::int AS month_no,
       (extract(day FROM c.week_start)::int - 1) / 7 + 1 AS week_of_month,
       p.ratio, p.period IS NULL AS is_missing
FROM groups g
JOIN calendar c ON c.week_start <= g.last_monday
LEFT JOIN LATERAL jsonb_to_recordset(g.points) AS p(period date, ratio numeric)
  ON p.period = c.week_start;

COMMENT ON COLUMN owc_004.v_trend_weekly.season_year IS
    '월요일 기준 2월~다음 해 1월을 같은 시즌으로 분류. 연말 분석은 11, 12, 1월을 선택.';

CREATE OR REPLACE VIEW owc_004.v_trend_coverage AS
SELECT project, run_id, keyword_type, keyword_group,
       min(week_start) FILTER (WHERE NOT is_missing) AS first_observed,
       max(week_start) FILTER (WHERE NOT is_missing) AS last_observed,
       count(*) AS expected_weeks,
       count(*) FILTER (WHERE NOT is_missing) AS observed_weeks,
       count(*) FILTER (WHERE is_missing) AS missing_weeks,
       count(*) FILTER (WHERE ratio = 0) AS zero_weeks,
       round(100.0 * count(*) FILTER (WHERE NOT is_missing) / count(*), 1) AS coverage_pct
FROM owc_004.v_trend_weekly
GROUP BY project, run_id, keyword_type, keyword_group;

COMMIT;

-- 현재 노트북 기준 총 14개 그룹. 연말 검색어 일부는 미반환 주가 있다.
SELECT * FROM owc_004.v_trend_coverage
ORDER BY project, keyword_type, keyword_group;

-- 예시: 놀이와 보드게임의 공통 기간. 각 지수는 해당 그룹 안에서 해석한다.
SELECT week_start, season_year, month_no, week_of_month, project, keyword_type,
       keyword_group, ratio, is_missing
FROM owc_004.v_trend_weekly
WHERE (keyword_group = '놀이' OR keyword_group = 'G1 코어 카테고리')
  AND season_year BETWEEN 2021 AND 2025
  AND month_no IN (10, 11, 12, 1)
  AND week_start <= DATE '2025-12-29'
ORDER BY week_start, project, keyword_type;
