# NHL RC4 1차 전술 분석 — 12월 10일 KST

<row align="center">
  <badge color="warning">PARTIAL · 미완료</badge>
  <caption>60분 정규시간 3WAY 전용</caption>
</row>

오늘은 외부 일정 기준 3경기가 분석 대상이다. GitHub 초기화 문서, RC4 Master 및 공용 누적 색인에 대한 접근은 성공했다. 다만 공식 경기 ID 대조와 실제 경기별 원자료 분석, 원격 저장까지 완료하지 못했다.

## 1. 대상 경기 및 잠정 방향

| 순위 | 시작 KST | 경기 | 잠정 방향 | 확신 |
|---:|---|---|---|---|
| 1 | 09:00 | DET @ NJD | NJD 정규승 | 낮음 |
| 2 | 09:30 | TOR @ DAL | DAL 정규승 | 낮음 |
| 3 | 11:30 | SJS @ LAK | LAK 정규승 | 낮음 |

외부 일정에서 세 경기 모두 확인했다. 공식 NHL API 접근은 실패했으므로 공식 경기 ID까지 검증된 슬레이트는 아니다. <Cite refs={["turn185916search1","turn185916search8"]}/>

위 순위는 제한된 자료에 따른 잠정 방향이며, RC4 전체 검증을 통과한 메인픽은 아니다.

## 2. 경기별 확보 근거

### 1위. DET @ NJD

<grid columns={2} gap={2}>
  <grid-item>
    <card gap={1}>
      **DET 예상 선발**

      Daniil Tarasov

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.923</title>
    </card>
  </grid-item>
  <grid-item>
    <card gap={1}>
      **NJD 예상 선발**

      Connor Hellebuyck

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.938</title>
    </card>
  </grid-item>
</grid>

- NJD 승리 경로: Hughes–Meier 중심 공격과 Hischier가 포함된 PP1의 득점 생성.
- DET 승리 경로: Tarasov의 선방을 기반으로 Raymond·DeBrincat의 득점 기회 활용.
- 무승부 경로: 양 팀 골리의 최근 선방 흐름이 유지되는 저득점 접전.
- 반대 근거: NJD의 Bratt 결장 정보와 DET 골리의 양호한 최근 경기력.

Tarasov는 일부 제공처에서 확정으로 표시되지만 구단 원발표는 확인하지 못했다. <Cite refs={["turn185916search7","turn185916search8"]}/>

### 2위. TOR @ DAL

<grid columns={2} gap={2}>
  <grid-item>
    <card gap={1}>
      **TOR 예상 선발**

      Anthony Stolarz

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.911</title>
    </card>
  </grid-item>
  <grid-item>
    <card gap={1}>
      **DAL 예상 선발**

      Jake Oettinger

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.928</title>
    </card>
  </grid-item>
</grid>

- DAL 승리 경로: 상대 슈팅 억제와 수비 안정성을 통한 리드 유지.
- TOR 승리 경로: Stolarz가 실점을 억제하면서 공격진이 득점 효율을 높이는 경우.
- 무승부 경로: 양 팀 골리의 선방으로 득점 차이가 벌어지지 않는 경우.
- 반대 근거: TOR 골리도 최근 양호한 흐름이며 DAL의 실제 5대5 라인 우위는 아직 검증되지 않았다.

양 팀 모두 예상 선발 단계다. <Cite refs={["turn185916search8"]}/>

### 3위. SJS @ LAK

<grid columns={2} gap={2}>
  <grid-item>
    <card gap={1}>
      **SJS 예상 선발**

      Alex Nedeljkovic

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.833</title>
    </card>
  </grid-item>
  <grid-item>
    <card gap={1}>
      **LAK 예상 선발**

      Darcy Kuemper

      <caption>최근 5선발 SV%</caption>
      <title size="xl">.899</title>
    </card>
  </grid-item>
</grid>

- LAK 승리 경로: SJS의 백투백 일정과 수비 부담을 공격 유닛이 활용하는 경우.
- SJS 승리 경로: Celebrini 중심 상위 공격 라인의 득점 생성.
- 무승부 경로: LAK가 상대의 일정상 약점을 실제 득점으로 연결하지 못하는 경우.
- 반대 근거: Kuemper 역시 최근 선방률이 높지 않으며 SJS 상위 공격진의 위협이 존재한다.

SJS 선발 골리는 제공처 간 정보가 충돌한다. Nedeljkovic과 Askarov 모두 재확인이 필요하다. <Cite refs={["turn185916search7","turn185916search8"]}/>

## 3. GitHub 접근 및 누적 데이터 확인

| 항목 | 상태 |
|---|---|
| RC4 초기화 문서 | 접근 성공 |
| RC4 Master | 접근 성공 |
| 공용 누적 색인 | 접근 성공 |
| 연결 통합 지침 전체 | 미완료 |
| 공식 대상 경기 ID | 미검증 |
| 팀별 최근 10경기 ID 대조 | 미완료 |
| 기존·신규 원자료 병합 | 미완료 |
| 실제 라인 공동 TOI/xG | 미검증 |
| 골리 개인 최근 3선발·슛 질 | 미완료 |
| PP/PK 실제 역할·TOI | 미완료 |
| 피리어드별 경기 상태 분석 | 미완료 |

확인한 GitHub 파일:

- [RC4_WORK_START_HERE.md](https://github.com/YCCAGE/NHL-Tactical-Analysis/blob/rc4-source-probe/docs/RC4_WORK_START_HERE.md)
- [RC4_MASTER_ORIGINAL.md](https://github.com/YCCAGE/NHL-Tactical-Analysis/blob/rc4-source-probe/docs/RC4_MASTER_ORIGINAL.md)
- [공용 누적 색인 index.json](https://github.com/YCCAGE/NHL-Tactical-Analysis/blob/rc4-data-test/data/shadow/daily-archive/index.json)

누적 색인에는 12월 8일 미국 현지 날짜 경기까지 반영된 팀들의 기록이 실제로 존재한다. 따라서 GitHub 데이터가 전혀 갱신되지 않았다는 상황은 아니다. 다만 오늘 대상 6개 팀의 전체 원자료까지 확인한 것은 아니다.

## 4. 저장 및 오전 8시 인계 상태

<card gap={2}>
  <caption>외부 일정 기준 실질 분석 완료율</caption>
  <title size="2xl" color="warning" tabularNums={true}>0 / 3</title>
  <box height={2} radius="full" background="surface-tertiary"/>
  <row justify="between">
    <caption>잠정 방향 작성</caption>
    **3 / 3**
  </row>
  <row justify="between">
    <caption>원격 저장 검증</caption>
    **0 / 3**
  </row>
  <divider/>
  | 파일 | 상태 |
  |---|---|
  | manifest.json | 미저장 |
  | input-snapshot.json | 미저장 |
  | first-report.md | 미저장 |
  | 경기별 체크포인트 | 미저장 |
  | 검증된 커밋 SHA | 없음 |
</card>

예정 저장 경로:

`data/shadow/work-runs/2026-12-10/morning-0200KST/`

기존 기록 삭제 및 생산 브랜치 병합은 하지 않았다.

## 최종 QC

**오늘 1차 분석은 정상 완료로 인정할 수 없다.**

GitHub 접근 자체는 성공했지만 실제 원자료 수집·병합·전술 분석·저장까지 이어가지 못했다. 특히 위 잠정 순위는 골리와 제한된 라인업 정보에 지나치게 의존하고 있어 우리가 정한 RC4 판단 기준에 미달한다.

오전 8시 최종 분석에서는 위 방향을 확정된 사전픽으로 계승해서는 안 된다. 공식 경기 ID와 양 팀 원자료부터 독립적으로 확인하고 전체 전술 비교를 진행해야 한다.