# NHL 12/27 KST 전술 상성 실전 검증 — 준비 프로토콜 V1
작성: 2026-12-26 KST. 연구 자료 검증과 실제 적중률 검증은 구분한다. v1.3 기존 분석의 입력·판단 방식만 보강하는 실험; RC4 복귀도, 새 Work 실행도 아니다.

## 실제 분석에서 바뀌는 것
1. 기존 공식 경기 일정·현재 예상/확정 F12/D6·부상/복귀, 5v5 최근 5/10, 합동 TOI/라인·페어, 양팀 PP/PK, 골리, 일정·이동 자료를 유지. 예상 명단을 최근 실제 출전/감독 기용으로 검증하고 미확정으로만 중단하지 않는다.
2. 12/27 KST에는 [11경기 compact V4](https://github.com/YCCAGE/NHL-Tactical-Analysis/blob/4d9c1c2291364fd535113a00b4d82414e01365d0/data/shadow/tactical-evidence/2026-12-26/COMPACT_MATCHUP_HANDOFF_V4_RESEARCH.json)를 한 번 읽고 경기 ID별 카드만 사용. 직접 D·다른 상대 A·과거/보도/추론 구분. 이후 날짜는 해당 상대/선수/날짜가 맞는 증거 또는 새 자료를 같은 템플릿으로 조회; 이 파일을 현행 전술/라인업으로 반복 사용하지 않는다. 결측/접근 실패에도 당일 공개 출처로 정상 분석. 과거 자료는 픽 판단 근거가 되지 않는 경우 생략.
3. 경기별 비교를 한 카드에 완료: 홈/원정 각각의 5v5 구체 득점 루트와 상대 실제 수비 대응(선수/라인/페어/감독), 양방향 PP↔PK, 골리의 해당 찬스 유형 대응, 상대가 봤던 성공·막힌 사례. 동일 대결이라도 현재 인원과 상대 전술 조건이 다르면 옮겨 적용하지 않는다. 1-3-1/1-2-2 등 이름, 골리 최근 실점, xG만으로 승패를 결정하지 않는다. 실제 시프트 형상이 검증되지 않았으면 UNKNOWN; 해당 유형 시도 분모 없으면 수치화 금지. 실제 노출과 개인의 명시 역할 분리.
4. 홈승/무/원정 각각 득점→리드 유지/상대 추격, 동점 복원 경로 비교. 동점 시나리오를 별도 평가하되 최근 OT/SO 빈도만으로 무승부를 자동 적용하지 않는다. EN 및 특수 수적 상황 분리. 상대 반증에서 현재 적용되는 사실이 최초 방향과 순위를 실제로 바꿀 수 있는지 전체 경기 반론 재검토. 반증에도 방향 유지 시 이유를 한 문장. 결론 바뀌면 어떤 사실 때문인지 남긴다. 표에 전 경기 방향·순위·실제 전술 근거와 반론을 먼저; 시스템 QC 1–2줄.
5. 원래 08:00 예약, 60분 3WAY 홈/무/원정, 가격 블라인드, 메인 분류 없음, 기존 동결·저장 방식을 유지. 12/27 TBL–FLA 08:00 경계는 실제 시작 전 동결 가능할 때만 포함, 아니면 분석 제외 사유. 나머지 유효 전 경기. 발표 시각/경기 ID/실제 최종 방향 기록; 라인업/공개정보는 경기 전 시점만. 파일 접근 실패나 검증 문구를 결과로 포장하지 않는다.

## 적용 가능성 및 평가
- [조회 검증](https://github.com/YCCAGE/NHL-Tactical-Analysis/blob/f96cd27be3038daaafeab2b7b7eac5c26f4b7ac1/data/shadow/tactical-evidence/2026-12-25/COMPACT_RETRIEVAL_ACCEPTANCE_V1.json). 389 raw records(317 base + 72 supplements), 401 reference occurrences, 11 fixture cards, 8 current-season direct pairs + 3 first meetings. All exact reference IDs/source manifests checked, target-game outcomes excluded, no exact duplicates. V4 selected refs/pinned B/S paths equal V2. All 11 cards targeted semantic spot checks, not every article independently verified.
- 기존 직접 61건 중 58건은 득점 위주; 보강 사례도 편향 표본이다. 독립 실제 형상과 형상별 분모는 0. 따라서 전술 가설/검증용 입력이며 검증된 예상 정확도 모델이 아니다. 예: 416 TBL-FLA 3P PP 전부 8시도/5유효/3미스/0골, 별도 FLA SH 2유효; 무실점 PK가 완벽한 찬스 차단이라는 의미는 아니다.
- 12/27 사전픽은 v1.3+tactical V4 실험으로 버전·시각 기록. 12/28 기존 비교에서 12/21–26 v1.3과 섞지 말 것. 모든 유효 전 경기의 60분 적중률, 동일 경기 홈 기준·최근5/10 5v5 xG차와 비교, 상위 1–3 순위와 전체의 정확성, 무승부 적중 포함. 모두 실제 동일 사전 보고서가 있는 경우만; 없으면 결측으로 표시. 과거 결과를 본 뒤 이 자료로 새 픽을 만들어 성능을 소급 주장은 금지. 새로운 적중률이 확인될 때까지 개선을 단정하지 않는다.
