# Schepfung 결정 데이터베이스

[결정 및 변경 이력](source-review.md)은 설계 근거를 모아 둔 기록이다. 아래에서 관심 주제의
현재 규칙을 찾거나, 대화 목록에서 원문을 열어 제안과 승인 순서를 확인할 수 있다.

| 주제 | 현재 규칙 |
| --- | --- |
| 선언, 제어 흐름, 연산자 | [구문과 제어 흐름](syntax.md) |
| 수치, 리터럴, 타입 변환 | [자료형과 값](types.md) |
| 초기화, 가변성, 복사, 참조 | [가변성, 복사와 수명](memory.md) |
| 결점, 핸들러, 스코프 정리, 종료 | [실행과 실패](execution.md) |
| 컬렉션, 인덱싱, 순회 | [컬렉션과 인덱싱](collections-and-generics.md) |
| 객체, 인터페이스, 제네릭 | [객체, 인터페이스와 제네릭](objects.md), [기본 값 인터페이스](value-interfaces.md) |
| 파일, 모듈, 바이트 입출력 | [모듈과 이름공간](modules.md), [바이트 입출력](io.md) |
| 컴파일러, LLVM | [컴파일러와 LLVM의 책임](compiler.md) |

## 최근 설계 묶음의 정리

- **모듈과 가져오기** · 중간 `import`는 도달 시 독립 복사본을
  초기화한다. 모듈 값의 `let` 복사는 현재 상태를 옮기고, 공유
  상태는 진입 모듈이 소유한 저장 공간의 주소로 전달할 수 있다.
  [모듈 계약](modules.md#파일-실행과-가져오기)
- **결점 구성과 처리** · 중위 `!`로 값에 결점 객체를 붙인다.
  핸들러는 매치된 결점을 읽기 전용 목록으로 받을 수 있고,
  `keep;`은 처리된 묶음만 제거한다. `Fault`의 함수 내부
  처리 의무는 유지한다. [결점과 핸들러](execution.md#값에-결점을-붙이는-중위-연산자)
- **가드가변과 사전 검사** · 주소 튜플의 `isOkWith`는 여러 후보를
  함께 검사한다. 검사에 의존한 상태가 유지되면 대응하는 대입의
  검증 결점을 제외할 수 있다. [동시 검사](memory.md#주소-튜플의-동시-검사)
- **이름 있는 제어 이동과 정리** · `named` 및 `to`로 대상을
  지정하고, 벗어나는 스코프를 정리한다. 반복에서 처리되지 않는
  `ScopeExit`는 결과 타입에 남는다.
  [제어 이동](syntax.md#이름을-지정하는-제어-이동) ·
  [정리](execution.md#값을-가진-제어-이동의-자동-정리)

모듈 복사에서 종속 모듈과 자원을 복사하는 범위, 동시 검사에서 실패
원인을 조회하는 API, 가드된 주소의 상세 계약은 후속 검토 사항이다.
이번 묶음은 96번까지 검토하고 쉬어 가기로 했다.
[마지막 승인](source-review.md#반복-종료와-정리-결점-확정)

## 대화 목록

[Codex 대화 차례별 결정 단위](codex-turns.md)에서 사용자 발화와 후속 응답을
한 건씩 찾아볼 수 있다.

2026-12-23 기준으로 로컬 Codex에서 이 저장소를 작업 디렉터리로 기록한 대화
16개를 확인했다. 초기 문서화에 사용한 이전 작업 디렉터리 `sch`의 대화 2개도
확인해 함께 등록했다. 보관된 대화와 연결된 하위 대화도 포함했다. 날짜는 로컬 생성일이다.
Codex 링크는 해당 대화를 보유한 앱에서 열 수 있다. 결정 기록 칸의 빈 표시는
대화와 개별 결정의 연결을 확인하기 전이라는 뜻이다.

| 대화 | 위치 | 결정 기록 또는 확인 범위 |
| --- | --- | --- |
| 초기 설계 내보내기 | [§1–182 개별 발화 색인](initial-conversation.md) | 과거 열람 기록에서 확보한 발화별 식별 문구. [원문 검토 범위](source-review.md#검토-범위와-인용-방법)와 함께 참조한다. |
| 초기 설계 공유본 | [ChatGPT 공유 대화](https://chatgpt.com/share/6b2624ff-059c-83ec-b06d-5e8b9006bced) | [공유 대화 보조 근거](source-review.md#공유-대화-보조-근거). 기존 검토에서 일부 메시지만 읽을 수 있었다. |
| 초기 설계 문서화 | [2026-12-19 · Codex](codex://threads/01a28d01-0cde-74b2-bd18-4ceebf707114) · [261건](codex-turns.md#thread-01a28d01-0cde-74b2-bd18-4ceebf707114) | — |
| 초기 설계 문서화 | [2026-12-19 · Codex](codex://threads/01a28ebc-1a85-7473-a298-2f33c9441b6b) · [0건](codex-turns.md#thread-01a28ebc-1a85-7473-a298-2f33c9441b6b) | — |
| 셀프호스팅 빌드 방식 확인 | [2026-12-20 · Codex](codex://threads/01a29138-637e-7151-afb8-4f89845ec0b1) · [17건](codex-turns.md#thread-01a29138-637e-7151-afb8-4f89845ec0b1) | — |
| 부트스트랩 컴파일러 제작 | [2026-12-20 · Codex](codex://threads/01a29160-1d69-78a2-89d4-183d6e023a4e) · [44건](codex-turns.md#thread-01a29160-1d69-78a2-89d4-183d6e023a4e) | — |
| LLVM 최적화에 맞게 IR 설계 (보관됨) | [2026-12-20 · Codex](codex://threads/01a2920c-f019-71f0-8b03-013c90cdd3be) · [2건](codex-turns.md#thread-01a2920c-f019-71f0-8b03-013c90cdd3be) | [LLVM 최적화에 대한 후속 결정](source-review.md#llvm-최적화에-대한-후속-결정) |
| 변수 선언 키워드 규칙 반영 | [2026-12-20 · Codex](codex://threads/01a29217-d4d8-7f12-b7be-589e94d6305f) · [2건](codex-turns.md#thread-01a29217-d4d8-7f12-b7be-589e94d6305f) | [let과 hold의 선언 범위](source-review.md#let과-hold의-선언-범위) |
| 정의 Iterable 인터페이스 초안 | [2026-12-20 · Codex](codex://threads/01a292fb-aad4-76a2-aa48-5664c74ba3b3) · [26건](codex-turns.md#thread-01a292fb-aad4-76a2-aa48-5664c74ba3b3) | — |
| 언어 표준에 필요한 항목 정리 | [2026-12-20 · Codex](codex://threads/01a29343-8f3a-7f41-8300-2614b8f9321b) · [43건](codex-turns.md#thread-01a29343-8f3a-7f41-8300-2614b8f9321b) | — |
| 레포 분리 시점 검토 | [2026-12-21 · Codex](codex://threads/01a2941f-d721-7e60-8d5d-2432c4b98c3e) · [102건](codex-turns.md#thread-01a2941f-d721-7e60-8d5d-2432c4b98c3e) | — |
| Unify semicolon termination rules | [2026-12-21 · Codex](codex://threads/01a295c7-3326-7821-9319-0dbc7557340c) · [2건](codex-turns.md#thread-01a295c7-3326-7821-9319-0dbc7557340c) | [Core 0.25.2 문장 종결](source-review.md#core-0252-문장-종결) |
| 설계 Codex 자동 유지보수 실행기 | [2026-12-21 · Codex](codex://threads/01a296c2-7fab-7933-b18d-2fa623d98b8c) · [21건](codex-turns.md#thread-01a296c2-7fab-7933-b18d-2fa623d98b8c) | — |
| quit 자동 정리 실패 정책 검토 | [2026-12-21 · Codex](codex://threads/01a29747-bc68-7f42-b07e-9a84f3f17686) · [1건](codex-turns.md#thread-01a29747-bc68-7f42-b07e-9a84f3f17686) | 유지보수 제안 논의 |
| 정리 결점 목록 회수 제안 검토 | [2026-12-21 · Codex](codex://threads/01a2975c-642e-75a0-bfec-73072f4553ee) · [1건](codex-turns.md#thread-01a2975c-642e-75a0-bfec-73072f4553ee) | 유지보수 제안 논의 |
| schepfung-maintainer 잠금 해결 | [2026-12-21 · Codex](codex://threads/01a29830-57ea-7890-acaa-c61f51fb6b4c) · [4건](codex-turns.md#thread-01a29830-57ea-7890-acaa-c61f51fb6b4c) | — |
| quit 중 자동 정리 실패의 처리 정책 결정 제안 | [2026-12-21 · Codex](codex://threads/01a29883-f0a4-7002-ad1f-1373d356b4e7) · [28건](codex-turns.md#thread-01a29883-f0a4-7002-ad1f-1373d356b4e7) | 유지보수 제안 논의 |
| Schepfung 표준 구현 현황과 논의 주제 파악 | [2026-12-21 · Codex](codex://threads/01a298ae-5118-75f3-b263-5c9456709f73) · [225건](codex-turns.md#thread-01a298ae-5118-75f3-b263-5c9456709f73) · [숫자 리터럴 타입 문맥](types.md#숫자-리터럴의-바인딩과-타입-문맥) | [부동소수점 연산 표준](types.md#ieee-754-부동소수점-연산) · [혼합 덧셈의 명시적 변환](source-review.md#integer64와-float64-덧셈의-명시적-변환) |
| Schepfung 표준 구현 현황과 논의 주제 파악 | [2026-12-21 · Codex](codex://threads/01a298d8-3980-7283-936b-a32072b5ccef) · [0건](codex-turns.md#thread-01a298d8-3980-7283-936b-a32072b5ccef) | [상위 대화](codex://threads/01a298ae-5118-75f3-b263-5c9456709f73)에 연결된 하위 대화 |
| 대화 기록 데이터베이스 만들기 | [2026-12-23 · Codex](codex://threads/01a2a1a3-7f11-7072-9d93-ad49ecd1d522) · [4건](codex-turns.md#thread-01a2a1a3-7f11-7072-9d93-ad49ecd1d522) | [결정 데이터베이스 운영](#갱신-방법) |
| Core 1 출력·제어 흐름·연산자 | [Codex 원문](codex://threads/01a2b283-3cb6-7c01-94a3-88f5c807ec76) · [201건](codex-turns.md#thread-01a2b283-3cb6-7c01-94a3-88f5c807ec76) | [결정 및 변경 이력](source-review.md#core-1-출력과-제어-흐름-및-연산자) · [임의 정밀도 수](arbitrary-precision.md) |
| 표준 제안 일괄 검토 | [Codex 원문](codex://threads/01a2b315-0562-7fc1-928e-d85ad2d93013) · [8건](codex-turns.md#turn-bulk-standard-67-76) | [분수와 구간 67–76](source-review.md#bulk-standard-67-76) · [모듈과 이름공간 77–84](source-review.md#bulk-standard-77-84) · [검토 결과](source-review.md#module-standard-review-77-84) · [후속 결정](source-review.md#module-standard-followup-78-83) · [컬렉션 인덱싱 85–92](source-review.md#bulk-standard-85-92) · [인덱싱 검토](source-review.md#indexing-review-85-92) · [맵 쓰기 후속 결정](source-review.md#map-write-followup-89-92) · [일괄 갱신 철회](source-review.md#index-update-withdrawal-91-92) |
| Core 1 구현 이력과 후속 구현 | 2026-12-28 · BAZE 대화, `bac6522부터 origin/main까지` 발화 · [10건](codex-turns.md#turn-baze-core1-history-bac6522) | 테스트 환경 검증, [컴파일 시점 이름 있는 `while`](codex-turns.md#turn-baze-core1-32-compile-named-while), [널 가능 값 분기](codex-turns.md#turn-baze-core1-33-nullable-match), [스칼라 타입 분기](codex-turns.md#turn-baze-core1-34-scalar-type-match), [널 가능 스칼라 함수 계약](codex-turns.md#turn-baze-core1-35-nullable-scalar-contracts), [널 가능 스칼라의 컴파일 시점 평가](codex-turns.md#turn-baze-core1-36-compile-nullable-scalars) · [결정 및 변경 이력](source-review.md#core-1-출력과-제어-흐름-및-연산자) |
| 줄 읽기 결점 오류 번호 구현 | [Core 1 예약 회차](codex-turns.md#turn-line-read-error-code) | [줄 입력 규칙](io.md#줄-입력) |
| 바이트 읽기 결점 오류 번호 구현 | [Core 1 예약 회차](codex-turns.md#turn-byte-read-error-code) | [입출력 규칙](io.md#확정) |
| 쓰기 결점 오류 번호 구현 | [Core 1 예약 회차](codex-turns.md#turn-write-error-code) | [입출력 규칙](io.md#확정) |
| 읽기·쓰기 결점 가능 변수의 재대입 | [Core 1 예약 회차](codex-turns.md#turn-null-io-assignment) | [성공값 초기화](source-review.md#성공값을-결점-가능-타입에-담기) |
| 읽기·정리 결점이 있는 정수 변수 | [Core 1 예약 회차](codex-turns.md#turn-number-defect-bindings) | [성공값 초기화](source-review.md#성공값을-결점-가능-타입에-담기) |
| 읽기·쓰기 결점 계약의 함수 인수 | [Core 1 예약 회차](codex-turns.md#turn-null-io-contracts) | [복사 기준 프로그램](../core/1.0-programs.md) |
| 스코프 정리 결점의 타입 값 | [Core 1 예약 회차](codex-turns.md#turn-scope-exit-type-value) | [타입 검사](types.md#타입-단언과-명시적-축소) |
| 스코프 정리 결점 객체의 타입 분기 | [Core 1 예약 회차](codex-turns.md#turn-scope-exit-type-match) | [타입 분기 규칙](syntax.md#gettype으로-타입-분기) |
| 스코프 정리 결점 객체의 타입 검사 | [Core 1 예약 회차](codex-turns.md#turn-scope-exit-type-test) | [타입 검사](types.md#타입-단언과-명시적-축소) |
| 스코프 정리 결점 객체의 함수 계약 | [Core 1 예약 회차](codex-turns.md#turn-scope-exit-contracts) | [자동 닫기 결점](io.md#자동-닫기-결점) |
| 열기·닫기 결점 객체의 함수 계약 | [Core 1 예약 회차](codex-turns.md#turn-file-error-contracts) | [입출력 규칙](io.md#확정) |
| 읽기·쓰기 결점 객체의 함수 계약 | [Core 1 예약 회차](codex-turns.md#turn-io-error-contracts) | [입출력 규칙](io.md#확정) |
| 입출력 결점 객체의 타입 분기 | [Core 1 예약 회차](codex-turns.md#turn-io-defect-type-match) | [타입 분기 규칙](syntax.md#gettype으로-타입-분기) |
| 파일 결점 원인 타입 분기 | [Core 1 예약 회차](codex-turns.md#turn-file-reason-type-match) | [타입 분기 규칙](syntax.md#gettype으로-타입-분기) |
| 열기·닫기 결점 원인 타입 이름 | [Core 1 예약 회차](codex-turns.md#turn-file-reason-types) | [입출력 규칙](io.md#열기와-닫기-결점의-원인-타입) |
| 파일 열기·닫기 결점의 원인 구현 | [Core 1 예약 회차](codex-turns.md#turn-file-error-reasons) | [입출력 규칙](io.md#열기와-닫기-결점의-원인-타입) |
| 파일 열기 결과의 타입 검사 | [런타임 타입 검사](codex-turns.md#turn-open-result-type-test) | [검토 기록](source-review.md#core-1-출력과-제어-흐름-및-연산자) |
| 파일 열기 결과의 출력 스트림 진단 | [오류 위치 수정](codex-turns.md#turn-open-result-stream-diagnostic) · [줄·바이트 입출력 진단](codex-turns.md#turn-stream-use-diagnostics) | [파일 입출력 규칙](io.md#확정) |
| 컴파일러 타입 불일치 진단 | [기대 타입과 실제 타입 표시](codex-turns.md#turn-type-mismatch-diagnostics) · [정수 리터럴 접미사 진단](codex-turns.md#turn-literal-type-diagnostics) | [변경 이력](../../CHANGELOG.md#core-10-설계--미출시) |
| Core 1 바이트열 타입 분기 | [런타임과 컴파일 시점의 Bytes 분기](codex-turns.md#turn-bytes-type-match) | [검토 기록](source-review.md#core-1-출력과-제어-흐름-및-연산자) |
| 컴파일 시점 문자열 인덱스 대입 | [예약 회차](codex-turns.md#turn-compile-string-assignment) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-문자열-인덱스-대입) |
| 정적 경계 목록 슬라이스의 길이 추론 | [예약 회차](codex-turns.md#turn-static-slice-length) | [확정 규칙과 구현 범위](source-review.md#정적-경계-목록-슬라이스의-길이-추론) |
| 널 가능 목록의 비교와 병합 | [예약 회차](codex-turns.md#turn-nullable-list-checks) | [확정 규칙과 구현 범위](source-review.md#널-가능-목록의-비교와-병합) |
| 널 가능 목록의 타입 분기 | [예약 회차](codex-turns.md#turn-list-type-match) | [확정 규칙과 구현 범위](source-review.md#널-가능-목록의-타입-분기) |
| 목록 타입 값과 결점 계약 검사 | [예약 회차](codex-turns.md#turn-list-type-values) | [확정 규칙과 구현 범위](source-review.md#목록-타입-값과-결점-계약-검사) |
| 중첩 목록의 내부 목록 대입 | [예약 회차](codex-turns.md#turn-nested-list-assignment) | [확정 규칙과 구현 범위](source-review.md#중첩-목록의-내부-목록-대입) |
| 더 깊은 동종 목록 타입 | [예약 회차](codex-turns.md#turn-deep-list-context) | [확정 규칙과 구현 범위](source-review.md#더-깊은-동종-목록-타입) |
| 두 겹 중첩 목록과 타입 문맥 | [예약 회차](codex-turns.md#turn-nested-list-context) | [확정 규칙과 구현 범위](source-review.md#두-겹-중첩-목록과-타입-문맥) |
| Byte와 Boolean 목록 연산 | [예약 회차](codex-turns.md#turn-byte-boolean-list-operations) | [확정 규칙과 구현 범위](source-review.md#byte와-boolean-목록-연산) |
| 컴파일 시점 목록 연산의 결점 제외 | [예약 회차](codex-turns.md#turn-compile-list-pure-result) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-목록-연산의-결점-제외) |
| 비어 있지 않은 목록 리터럴의 타입 추론 | [예약 회차](codex-turns.md#turn-nonempty-list-literals) | [확정 규칙과 구현 범위](source-review.md#비어-있지-않은-목록-리터럴의-타입-추론) |
| 컴파일 시점 정수 목록 인덱스 대입 | [예약 회차](codex-turns.md#turn-compile-integer-list-update) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-정수-목록-인덱스-대입) |
| 가변 정수 목록의 인덱스 대입 | [예약 회차](codex-turns.md#turn-integer-list-assignment) | [확정 규칙과 구현 범위](source-review.md#가변-정수-목록의-인덱스-대입) |
| 컴파일 시점 문자열 슬라이스 | [예약 회차](codex-turns.md#turn-compile-string-slices) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-문자열-슬라이스) |
| 컴파일 시점 목록 슬라이스 | [예약 회차](codex-turns.md#turn-compile-list-slices) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-목록-슬라이스) |
| 컴파일 시점 동종 목록 연산 | [예약 회차](codex-turns.md#turn-compile-list-operations) | [확정 규칙과 구현 범위](source-review.md#컴파일-시점-동종-목록-연산) |
| Integer32 목록 연산 구현 | [예약 회차](codex-turns.md#turn-integer-list-operations) | [확정 규칙과 구현 범위](source-review.md#integer32-목록-연산-구현) |
| 문자열·바이트열 목록 리터럴 구현 | [예약 회차](codex-turns.md#turn-text-list-literals) | [확정 규칙과 구현 범위](source-review.md#문자열과-바이트열-목록-리터럴-구현) |
| 프로세스 인수 목록의 표기와 함수 계약 | [예약 회차](codex-turns.md#turn-process-list-contracts) | [확정 규칙과 구현 범위](source-review.md#프로세스-인수-목록의-표기와-함수-계약) |
| 프로세스 인수 목록 슬라이스 구현 | [예약 회차](codex-turns.md#turn-process-argument-slices) | [확정 규칙과 구현 범위](source-review.md#프로세스-인수-목록-슬라이스-구현) |
| 인수 목록 길이와 정수 상수 비교 | [예약 회차](codex-turns.md#turn-argument-length-constants) | [확정 규칙과 구현 범위](source-review.md#인수-목록-길이와-정수-상수-비교) |
| 프로세스 인수 목록의 양의 길이 추론 | [예약 회차](codex-turns.md#turn-nonempty-process-arguments) | [확정 규칙과 구현 범위](source-review.md#프로세스-인수-목록의-양의-길이-추론) |
| 빈 목록 결점의 명시적 계약 구현 | [예약 회차](codex-turns.md#turn-empty-list-contract) | [확정 규칙과 구현 범위](source-review.md#빈-목록-결점의-명시적-계약-구현) |
| 프로세스 인수 목록 인덱싱 구현 | [예약 회차](codex-turns.md#turn-process-argument-indexing) | [확정 규칙과 구현 범위](source-review.md#프로세스-인수-목록-인덱싱-구현) |
| 실행기 프로세스 인수 전달 구현 | [예약 회차](codex-turns.md#turn-runner-process-arguments) | [확정 규칙과 구현 범위](source-review.md#실행기-프로세스-인수-전달-구현) |
| 문자열 프로세스 인수 조회 구현 | [예약 회차](codex-turns.md#turn-process-string-arguments) | [확정 규칙과 구현 범위](source-review.md#문자열-프로세스-인수-조회-구현) |
| 원시 프로세스 인수 조회 구현 | [예약 회차](codex-turns.md#turn-process-raw-arguments) | [확정 규칙과 구현 범위](source-review.md#원시-프로세스-인수-조회-구현) |
| 런타임 문자열 슬라이스 구현 | [예약 회차](codex-turns.md#turn-runtime-string-slice) | [확정 규칙과 구현 범위](source-review.md#런타임-문자열-슬라이스-구현) |
| 부트스트랩의 읽기 전용 값 순회 | [예약 회차](codex-turns.md#turn-readonly-enumeration) · [문자열 코드 포인트 순회](codex-turns.md#turn-string-enumeration) · [컴파일 시점 문자열 순회](codex-turns.md#turn-compile-string-enumeration) · [문자열 인덱싱](codex-turns.md#turn-string-indexing) · [문자열 인덱스 대입](codex-turns.md#turn-string-index-assignment) · [컴파일 시점 인덱싱](codex-turns.md#turn-compile-string-index) | [순회 계약](collections-and-generics.md#반복자의-순회-종료) |
| 범위 순회 초안 검증 | [예약 회차](codex-turns.md#turn-range-draft-validation) · [지연 범위와 재순회](codex-turns.md#turn-lazy-range-iteration) · [원소 타입과 반복자 가변성](codex-turns.md#turn-range-binding-rules) | [범위 반복자](collections-and-generics.md#범위-반복자) |
| Core 1 예약 구현 회차 | [후행 쉼표 구현](codex-turns.md#turn-core1-45-trailing-commas) · [이름 있는 scope 구현](codex-turns.md#turn-core1-46-named-scope) · [컴파일 시점 지정 yield](codex-turns.md#turn-core1-47-compile-named-scope) · [이름 있는 match](codex-turns.md#turn-core1-48-named-match) · [컴파일 시점의 이름 있는 match](codex-turns.md#turn-core1-49-compile-named-match) · [괄호 없는 읽기 결과](codex-turns.md#turn-core1-50-ungrouped-read-result) · [바이트 읽기 계약](codex-turns.md#turn-core1-51-byte-read-contract) · [널 가능 성공값의 읽기 계약 변환](codex-turns.md#turn-core1-52-read-result-widening) · [ReadError 타입 검사](codex-turns.md#turn-core1-53-read-error-type) · [InvalidUTF8Error 타입 검사](codex-turns.md#turn-core1-54-invalid-utf8-type) · [WriteError 타입 검사](codex-turns.md#turn-core1-55-write-error-type) · [열기와 닫기 결점 타입 검사](codex-turns.md#turn-core1-56-file-error-types) · [스코프 정리 결점 계약 검사](codex-turns.md#turn-core1-57-scope-result-type) · [성공 타입과 결점 계약의 관계](codex-turns.md#turn-core1-58-success-type-relation) | [검토 기록](source-review.md#core-1-출력과-제어-흐름-및-연산자) |
| Core 1 즉시 구현 회차 | [블록 주석 구현 요청](codex-turns.md#turn-core1-44-block-comments) | [일반 주석 구현 기록](source-review.md#core-1-출력과-제어-흐름-및-연산자) |
| 저장소 현황 확인과 후속 구현 | 2026-12-29 · OpenCode 대화, `폴더 내용이랑 최근 몇 개 커밋` 발화 · [11건](codex-turns.md#turn-baze-core1-37-compile-nullable-byte) | [`Byte \| Null`의 컴파일 시점 평가](source-review.md#core-1-출력과-제어-흐름-및-연산자) · [널 가능 상수의 값 분기](codex-turns.md#turn-opencode-core1-38-reachable-nullable-match) · [널 가능 상수의 타입 분기](codex-turns.md#turn-opencode-core1-39-reachable-nullable-type-match) · [정수 리터럴과 Core 1 진행률](codex-turns.md#turn-opencode-core1-40-integer-literal-radices) · [수치 리터럴 접미사와 양의 부호](codex-turns.md#turn-opencode-core1-41-numeric-literal-suffixes) · [고정 폭 정수 연산](codex-turns.md#turn-opencode-core1-42-fixed-width-integer-operations) · [비트 연산과 시프트](codex-turns.md#turn-core1-fixed-width-bitwise-docs) |

| 이름 있는 인수와 매개변수 기본값 구현 | [이름 있는 인수와 매개변수 기본값](codex-turns.md#turn-named-arguments-defaults) | [이름 있는 인수와 기본값](objects.md#이름-있는-인수) · [앞쪽 기본값과 뒤쪽 명시 인수의 평가](source-review.md#앞쪽-기본값과-뒤쪽-명시-인수의-평가) |

다른 작업 디렉터리의 대화와 로컬에 없는 대화는 이 목록의 확인 범위 밖이다.
다른 위치에서 이루어진 설계·제안 논의를 확인하면 같은 목록에 추가한다.

- [괄호로 묶은 널 가능 목록 계약](codex-turns.md#turn-grouped-nullable-list-contracts)
- [목록 복구식의 빈 리터럴](codex-turns.md#turn-list-recovery-context)
- [널과 빈 목록을 반환하는 복구 분기](codex-turns.md#turn-nullable-list-recovery-context)
- [컴파일 시점 목록 복구식의 타입 문맥](codex-turns.md#turn-compile-list-recovery-context)
- [컴파일 시점 목록 복구식과 바깥 결점 계약](codex-turns.md#turn-compile-list-recovery-contract)
- [결점 계약을 문맥으로 쓰는 빈 목록 리터럴](codex-turns.md#turn-empty-list-literal-contract)
- [널 병합식의 빈 목록 문맥](codex-turns.md#turn-list-coalesce-context)
- [빈 목록 인수와 기본값 검증](codex-turns.md#turn-empty-list-argument-context)
- [컴파일 시점 반복식의 break 값 문맥](codex-turns.md#turn-compile-break-context)
- [런타임 반복식의 break 값 문맥과 정상 종료](codex-turns.md#turn-runtime-break-context)
- [인라인 파일 열기 결과의 스트림 진단](codex-turns.md#turn-inline-open-stream-diagnostics)
- [파일 열기 경로 타입 진단 위치](codex-turns.md#turn-file-path-type-diagnostics)
- [출력 내용의 타입 불일치 진단](codex-turns.md#turn-print-content-type-diagnostics)
- [파일 열기 결과의 바이트 메서드 진단](codex-turns.md#turn-inline-byte-stream-diagnostics)
- [컴파일 시점 조건식 타입 진단](codex-turns.md#turn-compile-condition-diagnostics)
- [컴파일 시점 논리 피연산자 타입 진단](codex-turns.md#turn-compile-logical-diagnostics)
- [컴파일 시점 조회 인덱스 타입 진단](codex-turns.md#turn-compile-index-diagnostics)
- [컴파일 시점 범위 함수 인수 진단](codex-turns.md#turn-compile-range-diagnostics)
- [컴파일 시점 단항 연산 타입 진단](codex-turns.md#turn-compile-prefix-diagnostics)
- [비트 반전 피연산자 타입 진단](codex-turns.md#turn-bitwise-not-diagnostics)
- [시프트 피연산자 타입 진단](codex-turns.md#turn-shift-diagnostics)
- [이항 비트 연산 타입 진단](codex-turns.md#turn-binary-bitwise-diagnostics)
- [이항 비트 연산의 서로 다른 정수 타입 진단](codex-turns.md#turn-mixed-bitwise-diagnostics)
- [컴파일 시점 대입 값 타입 진단](codex-turns.md#turn-compile-assignment-diagnostics)
- [문자열·바이트열 목록의 원소 대입](codex-turns.md#turn-text-list-assignment)
- [가변 목록의 길이 검사와 인덱싱 결점 제외](codex-turns.md#turn-mutable-list-guards)
- [복합 조건의 가변 목록 길이 보장](codex-turns.md#turn-compound-list-guards)
- [조기 종료 뒤 가변 목록 길이 보장](codex-turns.md#turn-early-exit-list-guards)
- [가변 목록 초기화의 길이 보장](codex-turns.md#turn-mutable-list-initializers)
- [가변 목록의 정적 부분 슬라이스](codex-turns.md#turn-mutable-slice-lengths)
- [목록 전체 대입 이후의 길이 보장](codex-turns.md#turn-list-rebind-lengths)
- [조건식 결과의 목록 길이 보장](codex-turns.md#turn-conditional-list-lengths)
- [값 match 결과의 목록 길이 보장](codex-turns.md#turn-match-list-lengths)
- [yield 결과의 목록 길이 보장](codex-turns.md#turn-yield-list-lengths)
- [중첩 목록의 정적 인덱스와 길이 보장](codex-turns.md#turn-indexed-nested-list-lengths)
- [중첩 목록의 런타임 인덱스와 공통 길이](codex-turns.md#turn-dynamic-inner-list-lengths)
- [Core 1 제어문 본문 구분자 검증](codex-turns.md#turn-core1-body-markers)
- [타입 매치 분기의 가변 변수 재대입](codex-turns.md#turn-type-match-reassignment)
- [빈 순회 대상과 반복식 결과 타입](codex-turns.md#turn-static-empty-for)
- [런타임 경계와 0 스텝의 빈 순회](codex-turns.md#turn-zero-step-for)
- [첫 순회에서 탈출하는 for의 결과 타입](codex-turns.md#turn-for-break-reachability)
- [경계 0을 명시한 전체 슬라이스](codex-turns.md#turn-full-slice-zero-bound)
- [불변 상수 스텝을 사용한 전체 슬라이스](codex-turns.md#turn-full-slice-constant-step)
- [전체 슬라이스의 양의 길이 보장](codex-turns.md#turn-full-slice-length)

## 테스트 기록

- [Core 0과 Core 1 테스트 소스 분리](codex-turns.md#turn-separate-test-sources)

## 갱신 방법

1. 이 저장소에서 진행한 대화는 목록에 날짜, 제목, 원문 링크 또는 원문 식별자를 남긴다.
   같은 대화에 결정이 추가되면 기존 행의 링크를 갱신한다. 구현이나 확인만 한 대화도
   목록에서 찾을 수 있게 기록한다. 사용자 발화 한 개와 그 뒤의 최종 응답을
   [차례별 결정 단위](codex-turns.md)에 한 건으로 등록한다. 중간 진행 안내는
   생략하고 사용자 발화 식별자로 링크를 유지한다. 원문이나 적용 조건과 예외를
   보존한 요지를 함께 남긴다.
2. 설계 논의의 결정, 제안, 남은 질문을 [결정 및 변경 이력](source-review.md)에
   기록한다. 출처는 대화 링크나 파일명·제안 ID와 함께 발화 순서, 문단 또는 짧은 인용으로
   특정한다. 직접 제시, 명시적 승인, 수정, 철회를 구별한다.
3. 채택 여부를 확인한 결정에 **확정**, 승인 근거를 확인하지 못한 안에
   **미확정 제안**, 남아 있는 질문에 **미해결 문제**를 표시한다. 후속 결정으로
   대체하거나 철회하면 이전 기록을 보존하고 양쪽 기록을 연결한다.
4. 적용되는 규칙은 주제별 문서의 해당 절에 반영하고 결정 기록에서 링크한다.
   대화 원문은 기존 위치에 두고 결정에 필요한 인용만 남긴다.

새 기록은 다음 형식을 사용한다.

```markdown
### <결정 제목>

- 상태 — <확정 / 미확정 제안 / 미해결 문제>
- 근거 — <대화 링크와 발화 위치 또는 짧은 인용>
- 내용 — <결정과 적용 범위 또는 남은 질문>
- 문서 — <관련 주제 문서의 절>
- 이력 — <대체하거나 철회한 결정의 링크가 있을 때 기록>
```
